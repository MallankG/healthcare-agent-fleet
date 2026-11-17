# Runtime: identities, the two Cloud Run services, and the eventing that drives
# long-running workflows. Not yet applied anywhere.

variable "backend_image" { type = string }
variable "frontend_image" { type = string }
variable "oidc_issuer" { type = string }
variable "oidc_audience" { type = string }
variable "oidc_jwks_url" { type = string }
variable "frontend_origin" {
  type        = string
  description = "Public origin of the frontend, for CORS (e.g. https://portal.example)"
}
variable "agent_model" {
  type    = string
  default = "gemini-3.8-flash"
}
variable "enable_workers" {
  type        = bool
  default     = false
  description = "Create the scheduler job that drives background work. Off = no scheduled runs at all."
}
variable "tick_schedule" {
  type        = string
  default     = "*/15 * * * *"
  description = "How often background work runs. Each tick costs a few dozen Firestore reads."
}
variable "agent_engine_id" {
  type        = string
  default     = ""
  description = "Vertex AI Agent Engine ID for managed sessions and Memory Bank. Empty = in-process sessions."
}

locals {
  internal_audience = "hygieia-internal"
  fhir_base_url     = "https://healthcare.googleapis.com/v1/${google_healthcare_fhir_store.scheduling.id}/fhir"
}

data "google_project" "this" {}

resource "google_service_account" "frontend" {
  account_id   = "hygieia-frontend"
  display_name = "Hygieia frontend (Cloud Run)"
}

# Pub/Sub push and Cloud Scheduler call the backend as this identity. The
# backend maps its Google-signed token to the `system` role.
resource "google_service_account" "invoker" {
  account_id   = "hygieia-invoker"
  display_name = "Hygieia internal invoker (Pub/Sub push, Scheduler)"
}

resource "google_cloud_run_v2_service" "backend" {
  name                = "hygieia-backend"
  location            = var.region
  deletion_protection = true
  # With the load balancer on, refuse traffic that tries to go around it.
  ingress = var.enable_load_balancer ? "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER" : "INGRESS_TRAFFIC_ALL"

  template {
    service_account = google_service_account.backend.email
    # Cloud Run spreads requests across instances by itself. This is how many
    # one instance takes at once before another is started (or, at the
    # instance cap, before requests queue and then fail with 429).
    max_instance_request_concurrency = 40
    scaling {
      # Free tier: scale to zero (the first request after idle is slow) and cap
      # instances so a traffic spike cannot run up a bill.
      min_instance_count = var.free_tier ? 0 : 1
      max_instance_count = var.free_tier ? 2 : 10
    }
    containers {
      image = var.backend_image
      resources {
        limits   = { cpu = "1", memory = var.free_tier ? "512Mi" : "1Gi" }
        cpu_idle = true # bill only while handling requests
      }
      startup_probe {
        http_get { path = "/healthz" }
      }
      liveness_probe {
        http_get { path = "/healthz" }
      }
      dynamic "env" {
        for_each = {
          AUTH_MODE           = "oidc"
          OIDC_ISSUER         = var.oidc_issuer
          OIDC_AUDIENCE       = var.oidc_audience
          OIDC_JWKS_URL       = var.oidc_jwks_url
          INTERNAL_INVOKER_SA = google_service_account.invoker.email
          INTERNAL_AUDIENCE   = local.internal_audience
          WORKERS_ENABLED     = var.enable_workers ? "true" : "false"
          DB_BACKEND          = "firestore"
          EVENT_BUS           = "pubsub"
          PUBSUB_TOPIC        = google_pubsub_topic.workflow_events.id
          FHIR_BASE_URL       = local.fhir_base_url
          FHIR_AUTH           = "google"
          CORS_ORIGINS        = var.frontend_origin
          # Cloud Run appends the client address; the load balancer adds one more hop.
          TRUSTED_PROXY_HOPS    = var.enable_load_balancer ? "2" : "1"
          AGENT_MODEL           = var.agent_model
          AGENT_ENGINE_ID       = var.agent_engine_id
          MODEL_ARMOR_TEMPLATE  = google_model_armor_template.chat.id
          GOOGLE_CLOUD_PROJECT  = var.project_id
          GOOGLE_CLOUD_LOCATION = var.region
          # Vertex AI has no free allowance; the Gemini API (API key) does.
          GOOGLE_GENAI_USE_VERTEXAI = var.free_tier ? "false" : "true"
        }
        content {
          name  = env.key
          value = env.value
        }
      }
      dynamic "env" {
        for_each = var.free_tier ? [1] : []
        content {
          name = "GOOGLE_API_KEY"
          value_source {
            secret_key_ref {
              secret  = google_secret_manager_secret.gemini_api_key.secret_id
              version = "latest"
            }
          }
        }
      }
    }
  }
  depends_on = [google_project_service.apis]
}

# Holds the Gemini API key in free-tier mode. Terraform creates the empty
# secret; add the key yourself so it never passes through Terraform state:
#   printf '%s' "$KEY" | gcloud secrets versions add gemini-api-key --data-file=-
resource "google_secret_manager_secret" "gemini_api_key" {
  secret_id = "gemini-api-key"
  replication {
    auto {}
  }
  depends_on = [google_project_service.apis]
}

resource "google_secret_manager_secret_iam_member" "backend_reads_gemini_key" {
  secret_id = google_secret_manager_secret.gemini_api_key.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.backend.email}"
}

resource "google_cloud_run_v2_service" "frontend" {
  name                = "hygieia-frontend"
  location            = var.region
  deletion_protection = true
  ingress             = var.enable_load_balancer ? "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER" : "INGRESS_TRAFFIC_ALL"

  template {
    service_account = google_service_account.frontend.email
    scaling {
      max_instance_count = var.free_tier ? 2 : 5
    }
    containers {
      image = var.frontend_image
    }
  }
  depends_on = [google_project_service.apis]
}

# Both services are reachable without Google IAM: the backend authenticates
# every request itself. (With IAM auth on, Cloud Run would consume the
# Authorization header and the app would never see the user's token.)
resource "google_cloud_run_v2_service_iam_member" "public" {
  for_each = {
    backend  = google_cloud_run_v2_service.backend.name
    frontend = google_cloud_run_v2_service.frontend.name
  }
  name     = each.value
  location = var.region
  role     = "roles/run.invoker"
  member   = "allUsers"
}

# --- eventing ---------------------------------------------------------------

resource "google_pubsub_subscription" "workflow_push" {
  name                       = "workflow-events-push"
  topic                      = google_pubsub_topic.workflow_events.id
  ack_deadline_seconds       = 60
  message_retention_duration = "604800s"

  push_config {
    push_endpoint = "${google_cloud_run_v2_service.backend.uri}/internal/events"
    oidc_token {
      service_account_email = google_service_account.invoker.email
      audience              = local.internal_audience
    }
  }
  retry_policy {
    minimum_backoff = "10s"
    maximum_backoff = "600s"
  }
  dead_letter_policy {
    dead_letter_topic     = google_pubsub_topic.workflow_dead_letter.id
    max_delivery_attempts = 10
  }
}

# Keeps dead-lettered events until someone looks at them.
resource "google_pubsub_subscription" "dead_letter_hold" {
  name                       = "workflow-events-dead-letter-hold"
  topic                      = google_pubsub_topic.workflow_dead_letter.id
  message_retention_duration = "604800s"
}

locals {
  pubsub_agent = "serviceAccount:service-${data.google_project.this.number}@gcp-sa-pubsub.iam.gserviceaccount.com"
}

resource "google_pubsub_topic_iam_member" "dead_letter_publisher" {
  topic  = google_pubsub_topic.workflow_dead_letter.id
  role   = "roles/pubsub.publisher"
  member = local.pubsub_agent
}

resource "google_pubsub_subscription_iam_member" "dead_letter_subscriber" {
  subscription = google_pubsub_subscription.workflow_push.id
  role         = "roles/pubsub.subscriber"
  member       = local.pubsub_agent
}

resource "google_service_account_iam_member" "pubsub_mints_invoker_tokens" {
  service_account_id = google_service_account.invoker.name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = local.pubsub_agent
}

resource "google_cloud_scheduler_job" "tick" {
  count            = var.enable_workers ? 1 : 0
  name             = "hygieia-tick"
  region           = var.region
  schedule         = var.tick_schedule
  attempt_deadline = "120s"

  http_target {
    http_method = "POST"
    uri         = "${google_cloud_run_v2_service.backend.uri}/internal/tick"
    oidc_token {
      service_account_email = google_service_account.invoker.email
      audience              = local.internal_audience
    }
  }
  depends_on = [google_project_service.apis]
}

output "backend_url" { value = google_cloud_run_v2_service.backend.uri }
output "frontend_url" { value = google_cloud_run_v2_service.frontend.uri }
