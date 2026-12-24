# Product requirements

## Product

Relay is an operations layer for hospitals: a fleet of specialised agents that handle patient access, post-procedure recovery follow-up and supply replenishment, under one security and approval model.

**Problem.** Hospital work crosses many systems and teams. Patients wait on hold to book, miss follow-ups after procedures, and deteriorate unnoticed at home. Staff spend time on coordination that needs no clinical judgement.

**Bet.** Agents can do the coordination if, and only if, they cannot exceed their authority: deterministic code enforces access, and humans decide anything clinical or financial.

## Users

| User | Goal |
| --- | --- |
| Patient | Book and manage care without a phone queue; feel looked after during recovery |
| Clinician | See only the cases that need them, with the context to decide quickly |
| Operations lead | Keep schedules full and stock available; see what the fleet is doing and why |
| Compliance / security officer | Prove who accessed what, and that agents stayed inside their limits |

## PRDs

| # | Area | Doc |
| --- | --- | --- |
| 01 | Patient access | [01-patient-access.md](01-patient-access.md) |
| 02 | Recovery episodes | [02-recovery-episodes.md](02-recovery-episodes.md) |
| 03 | Supply replenishment | [03-supply-replenishment.md](03-supply-replenishment.md) |
| 04 | Fleet platform (security, approvals, observability) | [04-fleet-platform.md](04-fleet-platform.md) |
| 05 | Billing review | [05-billing.md](05-billing.md) |

## Non-goals (whole product)

- Diagnosis, triage decisions or treatment advice by an agent.
- Autonomous spending.
- Replacing the hospital's record system; Relay integrates with it.
- Handling real patient data before M4's gates are met.

## Roadmap

Each milestone ends in something demonstrable. Real patient data is not allowed before M4.

| Milestone | Outcome | Main work |
| --- | --- | --- |
| **M0 Scaffold** (done) | Safety properties proven in tests on synthetic in-memory data | Backend API, capability registry, approval boundary, agent definition, Terraform baseline |
| **M1 Real foundations** (done; deployed as a free public demo on Vercel + Render) | A patient signs in and books by form or chat against real stores | OIDC sign-in; FHIR store and Firestore replace in-memory data; `/chat` endpoint; patient portal; audit log; deploy pipeline to a dev project |
| **M2 Long-running recovery** (code done) | An episode runs for days unattended and escalates correctly | Pub/Sub and Scheduler workflow; outreach channel; clinician workspace |
| **M3 Managed fleet** (partly: gateway and per-agent identity open) | Agents run with their own identities behind the gateway, with memory | Agent runtime, Memory Bank, Agent Identity, Gateway, Model Armor; ops command centre; supply workflow end to end |
| **M4 Production readiness** (engineering parts done; human gates open, see [READINESS](../READINESS.md)) | Cleared to pilot with one hospital on real data | Evaluation suite as a release gate; penetration test; BAAs; backup and restore drill; on-call and runbooks; clinical sign-off on thresholds |
| **M5 Pilot** (adapter only; needs a hospital) | One department live | Integration with the hospital's record and scheduling systems |

## Product-level success measures

Targets are placeholders to be set with the pilot hospital.

| Measure | Why |
| --- | --- |
| Share of bookings completed without staff | Core value of patient access |
| Recovery check-in response rate | Whether patients engage |
| Time from escalation to clinician decision | Whether escalations are useful and timely |
| Cross-patient access incidents | Must be zero |
| Actions taken without a required approval | Must be zero |
