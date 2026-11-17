# Baseline GCP resources. Not yet applied anywhere: review before first use.
# State is local until a GCS backend is added (do that before a second person applies).
terraform {
  required_version = ">= 1.9"
  required_providers {
    google = { source = "hashicorp/google", version = "~> 6.0" }
  }
}

variable "project_id" { type = string }
variable "region" {
  type    = string
  default = "us-central1"
}

provider "google" {
  project = var.project_id
  region  = var.region
}

resource "google_project_service" "apis" {
  for_each = toset([
    "run.googleapis.com",
    "artifactregistry.googleapis.com",
    "firestore.googleapis.com",
    "pubsub.googleapis.com",
    "cloudscheduler.googleapis.com",
    "healthcare.googleapis.com",
    "aiplatform.googleapis.com",
    "modelarmor.googleapis.com",
    "secretmanager.googleapis.com",
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
    "sts.googleapis.com",
    "monitoring.googleapis.com",
    "logging.googleapis.com",
  ])
  service            = each.value
  disable_on_destroy = false
}

resource "google_artifact_registry_repository" "images" {
  repository_id = "hygieia"
  location      = var.region
  format        = "DOCKER"
  depends_on    = [google_project_service.apis]
}

resource "google_firestore_database" "default" {
  name                              = "(default)"
  location_id                       = var.region
  type                              = "FIRESTORE_NATIVE"
  point_in_time_recovery_enablement = "POINT_IN_TIME_RECOVERY_ENABLED"
  delete_protection_state           = "DELETE_PROTECTION_ENABLED"
  depends_on                        = [google_project_service.apis]
}

resource "google_pubsub_topic" "workflow_events" {
  name       = "workflow-events"
  depends_on = [google_project_service.apis]
}

resource "google_pubsub_topic" "workflow_dead_letter" {
  name       = "workflow-events-dead-letter"
  depends_on = [google_project_service.apis]
}

resource "google_healthcare_dataset" "main" {
  name       = "hygieia"
  location   = var.region
  depends_on = [google_project_service.apis]
}

resource "google_healthcare_fhir_store" "scheduling" {
  name                          = "scheduling"
  dataset                       = google_healthcare_dataset.main.id
  version                       = "R4"
  enable_update_create          = true # allows PUT with stable IDs for deterministic seeding
  disable_referential_integrity = false
}

# Backend runs as its own least-privilege identity, never the default compute account.
resource "google_service_account" "backend" {
  account_id   = "hygieia-backend"
  display_name = "Hygieia backend (Cloud Run)"
}

resource "google_project_iam_member" "backend" {
  for_each = toset([
    "roles/datastore.user",
    "roles/pubsub.publisher",
    "roles/healthcare.fhirResourceEditor",
    "roles/aiplatform.user",
    "roles/logging.logWriter",
  ])
  project = var.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.backend.email}"
}
