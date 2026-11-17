# Runbook

How to stand the system up, operate it and respond when something breaks. **Nothing here has been executed against a real project.** Treat every cloud command as a draft to verify the first time, and correct this file when reality differs.

## First deployment

The configuration defaults to free-tier mode. Read [COSTS.md](COSTS.md) first: it changes two of the steps below.

Prerequisites: a Google Cloud project with billing, Terraform 1.9+, `gcloud` authenticated as a project owner, an identity provider that issues OIDC tokens with a `role` claim.

1. Create a state bucket and add a `backend "gcs"` block to `infra/terraform/main.tf`. Local state is acceptable only for a throwaway project.
2. Build and push the first images by hand (the services cannot be created without an image):
   - `gcloud artifacts repositories create hygieia --repository-format=docker --location=<region>` (or apply only that resource first)
   - `docker build` and `docker push` for `backend/` and `frontend/`
3. Write a `terraform.tfvars` (it is git-ignored) with `project_id`, `backend_image`, `frontend_image`, `oidc_issuer`, `oidc_audience`, `oidc_jwks_url`, `frontend_origin`, `github_repository`, `alert_email`.
4. `terraform init && terraform plan`. Read the plan. `terraform apply`.
5. Seed synthetic data from a machine with access: `python -m app.seed` (plans, stock, care teams) and `python -m app.seed fhir` (FHIR resources), with `DB_BACKEND=firestore` and `FHIR_BASE_URL` set to the store.
6. Set the GitHub repository variables listed at the top of `.github/workflows/deploy.yml` from the Terraform outputs.
7. Work through "First steps once a cloud project exists" in [READINESS.md](READINESS.md).

## Routine operations

| Task | How |
| --- | --- |
| Deploy | Run the "Deploy" workflow from `main`. It runs the agent evaluation gate first and stops if it fails |
| Roll back | Cloud Run: route traffic to the previous revision. The data model has no migrations yet, so a rollback is safe |
| Switch off an agent or capability | Ops command center, Fleet tab. Takes effect on the next call. Portals keep working without the assistant |
| See what the fleet did | Ops command center, Audit tab; or filter Cloud Logging on `jsonPayload.audit.actor` |
| Follow one request | Filter Cloud Logging on its trace; workflow steps it caused carry the same trace |
| Change a recovery rule | Write a new plan version with a named approver. Never edit rules in place: check-ins record the version they were judged by |

## Alerts and what to do

| Alert | Meaning | First actions |
| --- | --- | --- |
| Workflow events dead-lettered | A step failed ten times | Pull a message from `workflow-events-dead-letter-hold`, read the event type and key, find the error in the backend logs by trace. Fix, then re-publish the same event: handlers are idempotent, so replaying is safe |
| Backend 5xx responses | Requests are failing | Check the newest revision's logs. If it started with a deploy, roll back first and investigate after |
| Scheduler tick failing (only exists when `enable_workers` is true) | Episodes are not advancing, overdue reviews are not being re-notified, supply is not being checked | Check the job's last attempt and the backend's `/internal/tick` logs. Ticks are safe to run by hand and safe to run twice |
| On-call inbox message "A review is overdue" | A clinical escalation or purchase approval has waited more than three reminders | Contact the assignee or their cover directly. For a clinical escalation, treat it as urgent |

## Incidents

Severity is set by patient impact, not by how broken the software is.

| Severity | Examples | Response |
| --- | --- | --- |
| 1 | Patient data exposed to the wrong person; escalations not reaching clinicians; the assistant giving clinical advice | Stop the cause immediately (switch off the agent, or take the service down). Notify the clinical owner and the privacy officer. Preserve logs and the audit trail |
| 2 | Booking unavailable; outreach not sending; approvals stuck | Restore service; tell front-desk staff to fall back to their manual process |
| 3 | A portal page broken with a workaround | Fix in normal hours |

For every severity 1 or 2: write down what happened, the timeline, what was affected, and the change that prevents a repeat. A suspected exposure of patient data may carry legal notification deadlines; involve the privacy officer at once rather than after the investigation.

**Safe defaults under uncertainty:** switching the assistant off never blocks care (the portal pages still work). Stopping the scheduler stops outreach and escalation re-notification, which can hide a deteriorating patient: do not leave it stopped.

## Backup and restore

- Firestore: point-in-time recovery is enabled in Terraform (seven days). Scheduled exports to a bucket are not configured yet.
- FHIR store: no export is configured yet. Add a scheduled export before real data.
- Restore drill (not yet performed): restore both stores into a separate project, point a backend at them, and run the integration tests. Record how long it took and what was missing. Repeat at a set interval.

Recovery objectives have not been agreed. They need the pilot hospital's input.

## Local development

See the "Run it" section of the [README](../README.md).
