# Handoff

Working notes for whoever (human or model) continues this build. Keep it current: update it in the same commit as the work.

**Goal set by the owner:** build the whole project through every roadmap milestone in [docs/prd/README.md](docs/prd/README.md), using gstack, and keep this file good enough that another model can take over mid-way.

## How to work here

- Branch: `build/milestones` (pushed). `main` holds the M0 scaffold. Do not commit to `main` directly.
- Verify: `make check` (backend tests, then frontend build). gstack's `/verify` runs the same command via the `gstack:verify:` line in [CLAUDE.md](CLAUDE.md).
- Commit after each milestone slice with tests green, update the status table below, push the branch.
- Rules that must not be broken are in [CLAUDE.md](CLAUDE.md).

## Status

Legend: done = built and tested locally. built-unverified = code exists but could not be exercised (needs a GCP project, model access or a third party). human = cannot be done by writing code.

| Milestone | State | Notes |
| --- | --- | --- |
| M0 Scaffold | done | On `main`, CI green |
| M1 Real foundations | in progress | See checklist |
| M2 Long-running recovery | not started | |
| M3 Managed fleet | not started | |
| M4 Production readiness | not started | Several gates are human-only |
| M5 Pilot | not started | Needs a real hospital; only the integration adapter is buildable |

## Environment facts (checked 2026-11-17)

- macOS, Python 3.13 via `uv`, Node 26, Docker running, Java 17 present.
- `gcloud` is installed with application-default credentials, but **no project is configured**. Nothing has been deployed and no cloud resource exists. Do not create billable resources without the owner's go-ahead.
- No Gemini or Vertex API key in the environment, so the agent has never talked to a real model. Agent behaviour is tested with a scripted fake model.
- The disk is nearly full (about 6 GB free at the time of writing). Large Docker images or `node_modules` copies can fill it; check `df -h` before pulling images.
- Terraform is not installed locally; validate with `docker run --rm -v "$PWD":/w -w /w hashicorp/terraform:1.9 validate` from `infra/terraform` (delete `.terraform/` afterwards).

## Design decisions already made

Follow these unless there is a concrete reason not to; record any change here.

1. **Two storage seams, each with a memory and a cloud implementation.** `db.py` is a small document store (memory, Firestore). `fhir.py` is the scheduling repository (memory, FHIR R4 over HTTP). Chosen by env (`DB_BACKEND`, `FHIR_BASE_URL`). Domain code never touches a backend directly.
2. **All document operations are single-document and atomic** (`create` fails if present, `update` is read-modify-write). No multi-document transactions; uniqueness and idempotency come from deterministic document IDs.
3. **Slot booking is one FHIR transaction bundle**: conditional `PUT` of the Slot (`If-Match`) plus `POST` of the Appointment. A version conflict is a 409 to the caller.
4. **One principal model for humans and machines.** Roles: `patient`, `clinician`, `ops`, `system`. `AUTH_MODE=dev` accepts HS256 tokens signed with `AUTH_JWT_SECRET`. `AUTH_MODE=oidc` verifies RS256 tokens against the issuer's JWKS; Google-signed tokens from the configured invoker service account map to `system` (used by Pub/Sub push and Cloud Scheduler).
5. **Events**: `events.publish(type, key, payload)`; handlers registered with `@events.on(type)`. Backend `inline` (in-process queue, used in tests and dev) or `pubsub` (publish, then Pub/Sub pushes to `POST /internal/events`). Handlers are idempotent by construction.
6. **Time** comes from `clock.now()` so tests can run a multi-day episode in milliseconds.
7. **Risk rules and recovery plans are data** (`plans` collection, with `version` and `approved_by`), not constants. Seeded plans are marked as not clinically approved.
8. **Outreach goes to an `outbox` collection** through one `outreach.send()` that always appends emergency guidance. No real SMS or email provider is wired; that needs an account and consent rules.
9. **The agent is tested with a scripted `BaseLlm`**, so chat, tools and guardrails are exercised without model credentials. Real-model evaluations are a separate, credential-gated suite.
10. **Frontend sign-in is a dev user picker** backed by `POST /dev/login` (only exists when `AUTH_MODE=dev`). Production sign-in needs the owner to choose an identity provider first.

## Milestone checklists

Tick items as they land. Requirement IDs refer to the PRDs in [docs/prd/](docs/prd/).

### M1 Real foundations

- [ ] `config.py`, `clock.py`, `db.py` (memory + Firestore), `fhir.py` (memory + FHIR HTTP)
- [ ] OIDC token verification, `system` role, rate limiting (FP-1, FP-5, FP-6)
- [ ] Audit log for reads and writes, JSON logs without PHI (FP-16, FP-18)
- [ ] Care teams; clinicians limited to their patients (FP-3)
- [ ] Reschedule, booking notice rule, waitlist (PA-7, PA-11, PA-9)
- [ ] `/chat` endpoint on the ADK runner with a scripted-model test (PA-5)
- [ ] Deterministic FHIR and synthetic data seeding
- [ ] Patient portal: sign-in, appointments, booking, check-in, chat
- [ ] Integration tests against HAPI FHIR and the Firestore emulator (CI job)
- [ ] Terraform: Cloud Run services, workload identity for CI, secrets; deploy workflow

### M2 Long-running recovery

- [ ] `events.py` with inline and Pub/Sub backends, `/internal/events`, `/internal/tick`
- [ ] Episodes: start, scheduled check-ins, reminders, missed-check-in escalation, completion (RE-1, RE-2, RE-7, RE-8, RE-9)
- [ ] Plans and risk rules as versioned data (RE-4)
- [ ] Escalations routed to the care team with deadlines and re-notification (RE-10, RE-11, FP-15)
- [ ] Outreach outbox with emergency guidance on every message
- [ ] Time-accelerated seven-day episode test and redelivery fault test
- [ ] Clinician workspace: review queue, patients, episodes, start an episode
- [ ] Terraform: push subscription, dead-letter, scheduler job

### M3 Managed fleet

- [ ] Capability and agent enable/disable without a deploy (FP-9), fleet API
- [ ] Supply end to end: scheduled checks, one open case per item, supplier quote, separation of duties, second approver, exactly-once transmit (SR-5 to SR-11)
- [ ] Model Armor screening on chat input and output (FP-11)
- [ ] Per-patient memory (FP-12, PA-8)
- [ ] Request tracing across agent and workflow steps (FP-17), alert policies (FP-19)
- [ ] Ops command center: reviews, supply cases, fleet controls, audit view
- [ ] Terraform: agent identity, gateway, registry (verify resource names against current provider docs first)

### M4 Production readiness

- [ ] Agent evaluation suite, 50+ scripted conversations including injection and clinical questions (FP-20)
- [ ] Version stamping of model, prompt and rules on agent actions (FP-21)
- [ ] 50-way concurrent booking test; idempotency fault tests
- [ ] Runbooks, incident process, backup and restore procedure, threat model
- [ ] Readiness checklist document tracking the seven gates

### M5 Pilot

- [ ] External FHIR endpoint support (SMART backend services auth) so a hospital's own FHIR server can be the system of record
- [ ] Integration guide for a pilot site

## Blocked on a human

Nothing below can be completed by writing code. Record progress here when the owner acts.

| Item | What is needed |
| --- | --- |
| Any deployment | A GCP project with billing, and the owner's go-ahead to create resources |
| Real-model agent runs and evaluations | Vertex AI access in that project; confirm the current Gemini model ID |
| Production sign-in | Choice of identity provider; how clinician-to-patient relationships are sourced |
| Outreach channels | SMS/email/voice provider accounts and consent rules |
| Agreements (BAAs) | Legal work with the hospital and vendors |
| Penetration test | External tester |
| Clinical sign-off on rules and messages | A named clinical owner |
| Pilot | A partner hospital and access to its record and scheduling systems |

## Log

Newest first. One line per working session: what changed, what is next.

- 2026-11-17: Created this file, `CLAUDE.md`, `Makefile`, branch `build/milestones`. Next: M1 backend foundations.
