# PRD 04: Fleet platform

**Milestones:** M1 (identity, data, audit), M3 (managed agent platform), M4 (readiness gates). **Status:** identity, audit, approvals, fleet controls, tracing and evaluation harness are built and tested. Everything that needs a cloud project is written but unapplied.

## Problem

Each workflow needs the same things: who is this, what may they do, which agent can do it, who must approve, what happened. Built per workflow, these drift and the weakest copy becomes the breach. Built once, every new workflow inherits them.

## Users and jobs

- **Engineers:** add an agent or workflow without re-implementing security.
- **Operations lead:** see what the fleet is doing, pause it, understand a failure.
- **Compliance / security officer:** answer "who accessed this patient's data, when and why" and "could an agent have done this without approval".

## Requirements

### Identity and access

| ID | Requirement | Priority | State |
| --- | --- | --- | --- |
| FP-1 | Users sign in through an OIDC provider; staff require MFA | Must | Backend verification done and tested; portal sign-in is a development user picker until an identity provider is chosen |
| FP-2 | Every route declares the roles allowed; unknown roles are rejected | Must | Done, tested |
| FP-3 | Record-level checks: patients reach only their own data, clinicians only patients in their care | Must | Done: patients own data only, clinicians their care team only; care teams are seeded, not sourced from a hospital system |
| FP-4 | Each agent has its own identity with the minimum permissions for its tools | Must | Runtime service accounts in Terraform (unapplied); per-agent identities not started |
| FP-5 | Sessions expire; tokens are short-lived | Must | Expiry enforced; refresh is the identity provider's job |
| FP-6 | Rate limits per user and per agent | Must | Done: per user, per chat, per address, failed-token and app-wide Gemini-call limits, tested; per instance. Cross-instance limit is the optional edge layer (unapplied) |

### Fleet

| ID | Requirement | Priority | State |
| --- | --- | --- | --- |
| FP-7 | Agents register capabilities; workflows dispatch by capability | Must | Done (in-process) |
| FP-8 | Ops can list registered agents and capabilities | Should | Done |
| FP-9 | Ops can disable an agent or capability without a deploy | Must | Done, tested |
| FP-10 | Agent outbound traffic passes a gateway with an explicit allowlist | Must | Not started: needs the provider's current resource definitions and a project |
| FP-11 | Model input and output are inspected for injection and sensitive data | Must | Model Armor client done, fails closed, tested with a fake transport; unverified against the live service |
| FP-12 | Per-patient memory persists across sessions and is never readable across patients | Should | Chat history persists per patient in the document store (free; survives restarts and scale-out), tested. Long-term memory across conversations is wired to Memory Bank, unverified |

### Human approval

| ID | Requirement | Priority | State |
| --- | --- | --- | --- |
| FP-13 | Any workflow can request a review for a role; it stays pending until a human decides | Must | Done, tested |
| FP-14 | Decisions are attributed, timestamped and immutable | Must | Done |
| FP-15 | Reviews have a deadline and an escalation path | Must | Done, tested |

### Audit and observability

| ID | Requirement | Priority | State |
| --- | --- | --- | --- |
| FP-16 | Append-only audit record for every read and write of patient data: actor (human or agent), action, record, time | Must | Done for every route and agent action, tested. Export to a retention-protected bucket written in Terraform (unapplied); locking the retention is a separate, irreversible switch |
| FP-17 | A trace links a user request through agent turns, tool calls and workflow steps | Must | Done: trace ID on every log line and carried across events; no span-level tracing |
| FP-18 | Logs and traces contain no patient-identifying or clinical content | Must | Done by design and tested for chat; log lines carry identifiers and action names only |
| FP-19 | Alerts on error rate, dead-lettered messages, stuck reviews and blocked gateway calls | Must | Alert policies in Terraform (unapplied); overdue reviews are paged in-app |

### Quality and delivery

| ID | Requirement | Priority | State |
| --- | --- | --- | --- |
| FP-20 | An agent evaluation suite runs in CI and blocks release below threshold | Must | 55-case suite and harness done; wired into the deploy workflow; run on real Gemini: 52/55 (95%) on the full run, no blocking failures after the two-turn confirmation fix (booking, cancel and injection cases re-run: 11/12; open: change-08, the model treats an unknown appointment ID as the patient's real one) |
| FP-21 | Model, prompt and rule versions are recorded with every agent action | Must | Done: model + prompt hash on agent actions, plan version on check-ins |
| FP-22 | Infrastructure is defined in Terraform; deploys use workload identity, no stored keys | Must | Terraform validates; never applied. Deploy workflow written; never run |
| FP-23 | Separate dev, staging and production projects; production data never leaves production | Must | Not started: one parameterised configuration, no separate projects yet |
| FP-24 | Backups with a tested restore; documented recovery objectives | Must | Point-in-time recovery set in Terraform; restore never drilled |

## Gates before real patient data (M4)

All must be true. This list is the definition of "production level" for this project.

1. Agreements in place with the hospital and with every vendor that touches patient data, and each cloud service in use confirmed as covered.
2. FP-1, FP-3, FP-4, FP-16 and FP-18 complete and independently tested.
3. External penetration test with no open high-severity findings.
4. Evaluation suite, including adversarial cases, passing at the agreed threshold.
5. Clinical sign-off on every rule and patient-facing message.
6. Restore drill completed; on-call rota and incident process in place.
7. Legal review of medical-device and privacy obligations for the target market.

## Out of scope

- Multi-hospital tenancy. Design for it, build it when there is a second hospital.
- A custom identity provider.

## Open questions

- Which identity provider, and where do care relationships come from?
- Audit retention period and the storage that satisfies it.
- Who owns the evaluation set and its pass threshold?
