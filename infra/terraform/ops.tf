# Delivery identity, guardrails and alerting. Not yet applied anywhere.

variable "github_repository" {
  type        = string
  description = "owner/name of the GitHub repository allowed to deploy"
}
variable "alert_email" { type = string }

# --- CI deploys with workload identity federation: no stored keys ----------

resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = "github"
  depends_on                = [google_project_service.apis]
}

resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github-actions"
  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.repository" = "assertion.repository"
    "attribute.ref"        = "assertion.ref"
  }
  # Only this repository's main branch can deploy.
  attribute_condition = "assertion.repository == \"${var.github_repository}\" && assertion.ref == \"refs/heads/main\""
  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account" "deployer" {
  account_id   = "relay-deployer"
  display_name = "Relay CI deployer"
}

resource "google_service_account_iam_member" "github_impersonates_deployer" {
  service_account_id = google_service_account.deployer.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.repository/${var.github_repository}"
}

resource "google_project_iam_member" "deployer" {
  # aiplatform.user lets the deploy workflow run the agent evaluation gate.
  for_each = toset(["roles/run.developer", "roles/artifactregistry.writer", "roles/aiplatform.user"])
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.deployer.email}"
}

# The deployer may run services as the runtime identities, and nothing else.
resource "google_service_account_iam_member" "deployer_acts_as" {
  for_each = {
    backend  = google_service_account.backend.name
    frontend = google_service_account.frontend.name
  }
  service_account_id = each.value
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${google_service_account.deployer.email}"
}

# --- Model Armor: screening template used by the chat endpoint -------------

resource "google_model_armor_template" "chat" {
  location    = var.region
  template_id = "relay-chat"

  filter_config {
    pi_and_jailbreak_filter_settings {
      filter_enforcement = "ENABLED"
      confidence_level   = "MEDIUM_AND_ABOVE"
    }
    malicious_uri_filter_settings {
      filter_enforcement = "ENABLED"
    }
    rai_settings {
      rai_filters {
        filter_type      = "DANGEROUS"
        confidence_level = "MEDIUM_AND_ABOVE"
      }
      rai_filters {
        filter_type      = "HARASSMENT"
        confidence_level = "MEDIUM_AND_ABOVE"
      }
    }
  }
  depends_on = [google_project_service.apis]
}

resource "google_project_iam_member" "backend_model_armor" {
  project = var.project_id
  role    = "roles/modelarmor.user"
  member  = "serviceAccount:${google_service_account.backend.email}"
}

# --- alerting ---------------------------------------------------------------

resource "google_monitoring_notification_channel" "email" {
  display_name = "Relay on-call"
  type         = "email"
  labels       = { email_address = var.alert_email }
}

resource "google_monitoring_alert_policy" "dead_letters" {
  display_name = "Relay: workflow events dead-lettered"
  combiner     = "OR"
  conditions {
    display_name = "Messages waiting in the dead-letter hold"
    condition_threshold {
      filter          = "resource.type = \"pubsub_subscription\" AND resource.labels.subscription_id = \"${google_pubsub_subscription.dead_letter_hold.name}\" AND metric.type = \"pubsub.googleapis.com/subscription/num_undelivered_messages\""
      comparison      = "COMPARISON_GT"
      threshold_value = 0
      duration        = "60s"
      aggregations {
        alignment_period   = "60s"
        per_series_aligner = "ALIGN_MAX"
      }
    }
  }
  notification_channels = [google_monitoring_notification_channel.email.id]
}

resource "google_monitoring_alert_policy" "backend_errors" {
  display_name = "Relay: backend 5xx responses"
  combiner     = "OR"
  conditions {
    display_name = "More than 5 server errors in 5 minutes"
    condition_threshold {
      filter          = "resource.type = \"cloud_run_revision\" AND resource.labels.service_name = \"${google_cloud_run_v2_service.backend.name}\" AND metric.type = \"run.googleapis.com/request_count\" AND metric.labels.response_code_class = \"5xx\""
      comparison      = "COMPARISON_GT"
      threshold_value = 5
      duration        = "0s"
      aggregations {
        alignment_period     = "300s"
        per_series_aligner   = "ALIGN_SUM"
        cross_series_reducer = "REDUCE_SUM"
      }
    }
  }
  notification_channels = [google_monitoring_notification_channel.email.id]
}

# Reviews stuck past their deadline are paged from inside the app (see
# recovery.remind_overdue_reviews); this catches the scheduler itself failing.
resource "google_monitoring_alert_policy" "tick_failing" {
  count        = var.enable_workers ? 1 : 0
  display_name = "Relay: scheduler tick failing"
  combiner     = "OR"
  conditions {
    display_name = "Tick job attempts are erroring"
    condition_matched_log {
      filter = "resource.type = \"cloud_scheduler_job\" AND resource.labels.job_id = \"${google_cloud_scheduler_job.tick[0].name}\" AND severity >= ERROR"
    }
  }
  alert_strategy {
    notification_rate_limit {
      period = "1800s"
    }
  }
  notification_channels = [google_monitoring_notification_channel.email.id]
}

output "workload_identity_provider" { value = google_iam_workload_identity_pool_provider.github.name }
output "deployer_service_account" { value = google_service_account.deployer.email }

# --- spend guard ------------------------------------------------------------
# A budget does not stop spending; it emails you. With free_tier = true any
# charge at all means something has left the free allowances.

variable "billing_account" {
  type        = string
  default     = ""
  description = "Billing account ID (XXXXXX-XXXXXX-XXXXXX). Empty = no budget alert."
}

resource "google_billing_budget" "guard" {
  count           = var.billing_account == "" ? 0 : 1
  billing_account = var.billing_account
  display_name    = "Relay spend guard"

  budget_filter {
    projects = ["projects/${data.google_project.this.number}"]
  }
  amount {
    specified_amount {
      currency_code = "USD"
      units         = var.free_tier ? "1" : "100"
    }
  }
  threshold_rules {
    threshold_percent = 0.5
  }
  threshold_rules {
    threshold_percent = 1.0
  }
  all_updates_rule {
    monitoring_notification_channels = [google_monitoring_notification_channel.email.id]
  }
}

# --- audit export -------------------------------------------------------------
# Copies every audit line the backend logs into a bucket that objects cannot be
# deleted from before the retention period ends. Storage is inside the 5 GB free
# allowance in us-central1/us-east1/us-west1.

variable "audit_retention_days" {
  type    = number
  default = 365
}
variable "lock_audit_retention" {
  type        = bool
  default     = false
  description = "Permanently lock the retention policy. IRREVERSIBLE: the bucket then cannot be deleted until every object has aged out. Turn on only for real data."
}

resource "google_storage_bucket" "audit" {
  name                        = "${var.project_id}-relay-audit"
  location                    = var.region
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false

  retention_policy {
    retention_period = var.audit_retention_days * 86400
    is_locked        = var.lock_audit_retention
  }
}

resource "google_logging_project_sink" "audit" {
  name                   = "relay-audit-export"
  destination            = "storage.googleapis.com/${google_storage_bucket.audit.name}"
  filter                 = "resource.type=\"cloud_run_revision\" AND resource.labels.service_name=\"${google_cloud_run_v2_service.backend.name}\" AND jsonPayload.logger=\"audit\""
  unique_writer_identity = true
}

resource "google_storage_bucket_iam_member" "audit_sink_writer" {
  bucket = google_storage_bucket.audit.name
  role   = "roles/storage.objectCreator"
  member = google_logging_project_sink.audit.writer_identity
}

output "audit_bucket" { value = google_storage_bucket.audit.name }
