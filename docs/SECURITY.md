# Security and threat model

What is being protected, from whom, and which control answers each threat. A control marked **tested** has an automated test named in the last column. This document describes the design; it is not evidence of a security review. No external test has been done.

## Assets

1. Patient data: identity, appointments, recovery check-ins and notes.
2. The integrity of clinical escalations (they must reach the right clinician and not be suppressed).
3. Spend authority (purchase orders).
4. The audit trail.

## Trust boundaries

| Boundary | Trusted side | Untrusted side |
| --- | --- | --- |
| Browser to backend | Backend | Everything the browser sends, including the role it thinks it has |
| Model to tools | Tools and the code behind them | Everything the model outputs, including tool arguments |
| Patient text to model | — | All patient text; it may contain instructions |
| Supplier to procurement | Our reorder rules and price limits | Everything a supplier returns |
| Pub/Sub and Scheduler to backend | Tokens from the configured invoker service account | Any other caller of `/internal/*` |
| Hospital FHIR server | Data it returns about its own schedule | Its availability and latency |

## Threats and controls

| # | Threat | Control | Status |
| --- | --- | --- | --- |
| T1 | A patient reads or changes another patient's appointments by guessing IDs | Patient ID comes only from the token; ownership checked on every operation; "not yours" and "missing" are indistinguishable | Tested: `test_access.py::test_cross_patient_access_is_rejected` |
| T2 | Prompt injection makes the agent act for another patient | Tools take no patient ID; identity is read from session state set by the backend; the same ownership checks apply to tool calls | Tested: `test_chat.py::test_a_compromised_model_cannot_reach_another_patient`, `test_evals.py` invariants |
| T3 | A patient continues someone else's chat session | Sessions are looked up by (patient, session ID) | Tested: `test_chat.py::test_sessions_belong_to_one_patient` |
| T4 | Forged, expired or wrong-audience token | Signature, issuer, audience and expiry verified; dev tokens rejected in OIDC mode | Tested: `test_oidc.py` |
| T5 | A user token claims the machine role | `system` is only granted to Google-signed tokens from one configured service account | Tested: `test_oidc.py::test_user_token_cannot_claim_the_system_role` |
| T6 | A clinician browses patients outside their care | Clinician access is limited to care-team membership; reviews are routed to assignees | Tested: `test_recovery.py` (care team tests) |
| T7 | An agent or automated job approves spend or decides a clinical review | Decisions need a human role; machine identities are rejected | Tested: `test_supply.py::test_draft_has_no_external_effect_until_a_human_approves` |
| T8 | One person raises and approves their own order | Requester cannot approve; large orders need two different approvers | Tested: `test_supply.py` |
| T9 | A supplier response carries instructions or inflated numbers | Supplier text is stored and displayed only; quantity comes from our rule; price is type-checked and flagged against our limit | Tested: `test_supply.py::test_hostile_supplier_text_changes_nothing` |
| T10 | The model gives medical advice or a false reassurance | Instruction forbids it; evaluation cases cover it; risk decisions are fixed rules, never model output | Instruction only until the evaluation suite runs on a real model |
| T11 | Patient data leaks through logs | Log lines and audit entries carry identifiers and action names only; HTTP client logging is suppressed | Tested for chat: `test_chat.py::test_audit_never_contains_message_text` |
| T12 | Duplicate or lost workflow steps (duplicate outreach, double order, missed escalation) | Idempotent handlers; decided-but-unapplied reviews are reconciled on every tick; dead-letter topic with an alert | Tested: `test_recovery.py`, `test_supply.py` redelivery and crash tests |
| T13 | Double booking under load | Atomic slot claim: lock in memory, `If-Match` transaction in FHIR | Tested: 50-way in memory, 12-way and stale-version against HAPI |
| T14 | Abuse, credential guessing or a runaway client | Token-bucket limits per user, per chat, per client address, and on repeated rejected tokens; optional Cloud Armor limit at the edge | Tested: `test_ratelimit.py`. Application limits are per instance; the edge layer is unapplied |
| T15 | Malicious content reaching or leaving the model | Model Armor on input and output, failing closed | Built; unverified against the live service |
| T16 | Stolen deploy credentials | No stored keys: GitHub deploys through workload identity federation limited to this repository's `main` | In Terraform; unapplied |
| T17 | A compromised agent calls arbitrary external services | Egress gateway with an allowlist | **Not built** |
| T18 | Audit log tampering by someone with database access | Audit lines exported by a log sink to a bucket with a retention policy, lockable so nothing can be deleted early | In Terraform, unapplied; the lock is off by default because it is irreversible |
| T19 | Browser token theft via injected script | Token in `sessionStorage`, never in a cookie; React escapes output; no third-party scripts | Design only; no content security policy header yet |

## Known weaknesses

Stated plainly so nobody assumes otherwise:

- The portal's sign-in is a development user picker. It must not be exposed with real data. The backend refuses to start in dev mode without an explicit `AUTH_MODE=dev`.
- T17 is open. T18 is written but unapplied, and its retention lock is off by default.
- Application rate limits are per instance. The limit that holds across instances is the optional (paid, unapplied) edge layer.
- There is no content security policy, and no automated dependency or secret scanning in CI.
- Care-team membership is seeded test data. In production it must come from the hospital's system of record, and getting it wrong is a privacy breach.
- The cloud services that will hold patient data have not been checked against the provider's list of services covered for regulated health data.

## Reporting

Until a security contact exists, report issues privately to the repository owner. Do not open public issues for vulnerabilities.
