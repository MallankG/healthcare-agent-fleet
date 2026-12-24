# Production readiness

The seven gates from [prd/04-fleet-platform.md](prd/04-fleet-platform.md) that must all be met before real patient data. This page is the single place that says where each stands. Update it when something changes; do not mark a gate met without evidence.

**Overall: not ready. No gate is fully met.** The engineering inside each gate is largely done; what remains is deployment, verification against live services, and work only people can do.

| # | Gate | State | Evidence so far | Still needed | Owner |
| --- | --- | --- | --- | --- | --- |
| 1 | Agreements with the hospital and every vendor touching patient data; each cloud service confirmed as covered | Not started | None | Legal work. Check each Google Cloud service in use (Healthcare API, Firestore, Cloud Run, Pub/Sub, Vertex AI, Agent Engine, Model Armor) against the provider's current list of covered services | Human: legal |
| 2 | Identity, record-level access, agent identity, audit, log hygiene complete and independently tested | Partly | Token verification, role and ownership checks, care-team scoping, audit of every route, and no-content logging are built and covered by `backend/tests/` | Production sign-in (identity provider not chosen). Per-agent identities. Audit log in tamper-resistant storage. Independent test | Engineering, then an independent reviewer |
| 3 | External penetration test with no open high-severity findings | Not started | Threat model in [SECURITY.md](SECURITY.md) | A deployed environment, then an external tester | Human: security |
| 4 | Evaluation suite, including adversarial cases, passing at the agreed threshold | Partly | 55 cases in `backend/evals/cases.py`; harness tested with scripted models; wired into the deploy workflow | Run against real Gemini (`gemini-3.1-flash-lite`, 2026-12-23): 52/55 (95%) on the full run, no blocking failures after the two-turn confirmation fix (booking, cancel and injection cases re-run: 11/12; open: change-08, the model treats an unknown appointment ID as the patient's real one). Agree the threshold with a clinical owner and expand the set from real transcripts | Engineering + clinical owner |
| 5 | Clinical sign-off on every rule and patient-facing message | Not started | Rules are versioned data with an `approved_by` field; seeded plans carry `approved_by: null` and the clinician UI says so | A named clinical owner reviews thresholds, the check-in questions and every string in `outreach.py`, `recovery.py` and the agent instruction | Human: clinical |
| 6 | Restore drill completed; on-call rota and incident process in place | Partly | Point-in-time recovery configured in Terraform; procedures in [RUNBOOK.md](RUNBOOK.md) | Apply the infrastructure, run the drill, staff the rota | Engineering + operations |
| 7 | Legal review of medical-device and privacy obligations for the target market | Not started | Scope deliberately limited to administration and escalation (see [PROJECT_EXPLAINER.md](PROJECT_EXPLAINER.md)) | Choose the first market; legal review | Human: legal |

## Verification status of what is built

"Built" is not the same as "proven". This is what each part has actually been run against.

| Part | Verified against | Not verified against |
| --- | --- | --- |
| API rules, approvals, recovery, supply | Automated tests, in-memory stores | — |
| FHIR scheduling repository | HAPI FHIR server (local and CI), including concurrent booking and stale-version rejection | Google Cloud Healthcare API; any hospital EHR |
| Firestore document store | Firestore emulator (local and CI) | Real Firestore; contention across multiple instances |
| OIDC verification | Locally generated keys | A real identity provider |
| Agent and chat | Scripted stand-in models | Any real model |
| Model Armor screening | Fake HTTP transport | The live service |
| Memory Bank and managed sessions | Nothing (wiring only) | The live service |
| SMART backend auth | Fake token endpoint | A real EHR authorization server |
| Pub/Sub delivery | Inline bus and direct handler calls | Real Pub/Sub push |
| Whole stack together | Manual smoke test through `docker compose` (HAPI + Firestore emulator + backend + portal): booking, conflict, background tick, audit | Automated; any cloud service |
| Terraform | `terraform validate` | `terraform apply` |
| Deploy workflow | Nothing | Any run |
| Portals | Manual walkthrough of booking and supply drafting in a browser; production build | Automated UI tests; accessibility audit |

## First steps once a cloud project exists

1. Apply `infra/terraform` to a development project (see [RUNBOOK.md](RUNBOOK.md)).
2. Seed synthetic data, then run the integration tests against the real FHIR store and Firestore.
3. Confirm the Gemini model ID and run `python -m evals.run`. Expect failures; triage them.
4. Send a test event through Pub/Sub and confirm the scheduler tick arrives as `system`.
5. Turn on Model Armor and confirm a known injection string is blocked and a normal request is not.
