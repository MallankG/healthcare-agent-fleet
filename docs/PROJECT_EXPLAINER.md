# Project explainer

A plain-language guide to Hygieia: what it does, the ideas that make it safe, the technology it uses, and what separates it from a system ready for real patients.

## 1. What Hygieia is

Hospitals do not lack software; they lack coordination between systems. Booking happens by phone, follow-up after surgery depends on someone remembering to call, and stock runs out before anyone notices. Hygieia hands that coordination to a *fleet* of small, specialised agents that share one set of security, approval, audit and monitoring machinery, instead of one chatbot with every permission.

It has three audiences, each with its own portal:

| Audience | What they do there |
| --- | --- |
| Patients | See appointments, search availability, book, reschedule, cancel, join a waitlist, answer recovery check-ins, chat with the assistant |
| Clinicians | See the patients in their care, start recovery plans, decide escalations in a review queue |
| Operations | Approve purchase orders, watch stock, switch agents on and off, read the audit log |

And three workflows:

1. **Patient access.** A conversational assistant that books and manages appointments, using exactly the same rules as the booking pages.
2. **Recovery episodes.** A follow-up plan that runs for days after a procedure. It sends check-ins, applies fixed rules to the answers, chases missed check-ins, and escalates to the patient's care team.
3. **Supply replenishment.** When stock runs low, a case opens, a quote is fetched from a (synthetic) supplier and a purchase order is drafted. Then it stops: a person, not the requester, must approve the spend.

## 2. The ideas the design rests on

**Conversation is separate from authorization.** The model works out what someone is asking for. Ordinary code decides whether they are allowed and performs the action. A patient's identity comes from their login, never from what the model says. This is why prompt injection cannot reach another patient's records: the model was never the thing guarding them.

**Agents know when not to act.** Clinical risk produces a human review, not a medical decision. Procurement can draft an order but never approve it. The "stop here and ask a person" step is part of the design, not an afterthought.

**Capabilities, not chains.** Workflows ask for a capability ("evaluate risk", "draft purchase order") rather than calling a specific agent. Agents can be replaced or switched off at runtime, and a new workflow reuses what already exists.

**Long-running work is event-driven.** A recovery plan cannot live inside one web request. State is stored durably, each step is an event that may be delivered more than once, and every handler is written so that running it twice changes nothing.

**Use a model only where it adds something.** Reading free text from a patient is a job for a model. Deciding to reorder when stock falls below a threshold is a rule. Supply and risk evaluation are deterministic on purpose.

## 3. The stack

| Layer | Choice |
| --- | --- |
| Frontend | Next.js, TypeScript |
| Backend | FastAPI, Python |
| Agents | Google Agent Development Kit (ADK), Gemini Flash |
| Guardrails | Backend role and ownership checks as the final boundary; Google Model Armor screening in front of the model |
| Scheduling data | FHIR R4 (Slot, Schedule, Appointment), on Google Cloud Healthcare API or any FHIR server |
| Operational state | Firestore |
| Async work | Pub/Sub for events, Cloud Scheduler for the background tick |
| Hosting | Cloud Run, with a free-tier mode that scales to zero |
| Infrastructure | Terraform; GitHub Actions deploying with workload identity federation, so no stored keys |
| Local | Docker Compose with a real FHIR server (HAPI) and the Firestore emulator |

Design notes worth knowing:

- **Cloud Run's built-in IAM authentication is left off.** With it on, Cloud Run consumes the `Authorization` header itself and the backend never sees the user's token. The backend authenticates every request on its own instead.
- **FHIR seed data is written with `PUT` and stable IDs**, so seeding can be re-run safely.
- **Booking is one FHIR transaction with a version check**, so two people can never hold the same slot.

## 4. What "production level" adds

A demo proves the idea works once with fake data. Production means it keeps working, safely, with real people. The gap is mostly not agent code.

| Gap | Demo | Production |
| --- | --- | --- |
| Data | Synthetic patients | Real patient data, which brings legal duties (below) |
| Identity | Development sign-in | Real sign-in, MFA for staff, sessions that expire, access tied to care relationships |
| Audit | Log lines | An append-only record of who saw or changed what, kept for years |
| Failure | Retry by hand | Idempotent steps, dead-letter queues, alerts, a runbook |
| Agent quality | Looks right in a demo | An evaluation suite run on every change, including adversarial prompts |
| Clinical rules | Developer-chosen thresholds | Thresholds owned and signed off by clinicians, versioned |
| Integration | Its own FHIR store | The hospital's actual record and scheduling systems |
| Approval | Any ops user | Separation of duties: the requester cannot approve their own spend |
| Operations | One environment | Dev, staging, production; backups; tested restore; on-call |

Hygieia already covers several of these in code (audit, idempotency, evaluations, separation of duties, versioned rules). [READINESS.md](READINESS.md) tracks the rest.

### The regulatory part, briefly

This is not legal advice; confirm each point with counsel before handling real data.

- **HIPAA (US).** If you handle patient data for a hospital you are generally its "business associate". You need a signed agreement (BAA) with the hospital and with every vendor that touches the data, including your cloud and model provider. Check which specific services your provider covers before using them: newer agent services may not be.
- **Medical device rules.** Software that informs clinical decisions can be regulated as a medical device. Keeping the system to administration and escalation, with clinicians making the decisions, is a deliberate way to stay on the lower-risk side. A risk score that drives care is closer to the line than a booking assistant.
- **Other regions** have their own regimes (GDPR in the EU, DPDP in India, and so on). Decide your first market early because it fixes where data may live.

The practical consequence: **keep using synthetic data until the agreements, audit logging and access controls are in place.** The roadmap in [prd/README.md](prd/README.md) is ordered around that.

## 5. Where each idea lives in the code

| Idea | Code | State |
| --- | --- | --- |
| Backend authorization as the final boundary | [backend/app/auth.py](../backend/app/auth.py) | Tested; real sign-in needs an identity provider |
| Deterministic scheduling on FHIR | [scheduling.py](../backend/app/scheduling.py), [fhir.py](../backend/app/fhir.py) | Tested against a HAPI FHIR server |
| Capability routing and fleet controls | [capabilities.py](../backend/app/capabilities.py) | Tested |
| Recovery episodes, event-driven | [recovery.py](../backend/app/recovery.py), [events.py](../backend/app/events.py) | Tested with simulated time; Pub/Sub path unverified |
| Supply: draft, then human approval | [supply.py](../backend/app/supply.py), [approvals.py](../backend/app/approvals.py) | Tested against a synthetic supplier |
| Patient Access agent | [agent.py](../backend/app/agent.py), [chat.py](../backend/app/chat.py) | Tested with scripted models; never run on a real one |
| Rate limiting | [ratelimit.py](../backend/app/ratelimit.py) | Tested |
| Memory Bank, managed sessions | [managed.py](../backend/app/managed.py) | Wiring only |
| Model Armor | [model_armor.py](../backend/app/model_armor.py) | Client built; unverified against the live service |
| Three portals | [frontend/app/](../frontend/app/) | Built |
| Google Cloud infrastructure, keyless deploys | [infra/terraform/](../infra/terraform/) | Validates; never applied |
| Agent gateway, per-agent identities | — | Not built |
| Voice | — | Not built |

## 6. Suggested order to learn the code

1. Read the tests first. [test_access.py](../backend/tests/test_access.py), [test_recovery.py](../backend/tests/test_recovery.py), [test_supply.py](../backend/tests/test_supply.py) and [test_chat.py](../backend/tests/test_chat.py) state every safety property in plain assertions.
2. Run the app locally (see the [README](../README.md)) and walk one flow in each portal.
3. Read [scheduling.py](../backend/app/scheduling.py), then [agent.py](../backend/app/agent.py): the same functions serve the API and the agent, which is the whole idea.
4. Read [recovery.py](../backend/app/recovery.py) for how a multi-day workflow stays correct when messages are delivered twice.
5. Read [READINESS.md](READINESS.md) for what stands between this and a real deployment.

## Glossary

- **Agent**: a model plus instructions plus a set of tools it may call.
- **Tool**: an ordinary function the agent can invoke; the only way it affects anything.
- **ADK**: Google's Agent Development Kit, the Python library used to define agents.
- **FHIR**: the standard data format and API for healthcare records. R4 is the widely deployed version.
- **Slot / Appointment**: FHIR resources for a bookable time and a booking of it.
- **RBAC**: role-based access control.
- **Human in the loop**: a required human decision inside an automated workflow.
- **BAA**: business associate agreement, the HIPAA contract between parties handling patient data.
