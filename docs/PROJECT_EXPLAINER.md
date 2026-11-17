# Project explainer

A plain-language guide to the project this repo is modelled on, the ideas that make it work, and what changes when you build it for production instead of a hackathon.

Source: the [EIR Devpost page](https://devpost.com/software/eir-healthcare-agent-fleet) and the layout of its public repo. Anything below about EIR is their description, not something verified here.

## 1. What EIR is

EIR was submitted to the "All Things Agentic" hackathon. Its claim is that hospitals do not lack software; they lack coordination between systems. Instead of one chatbot, EIR runs a *fleet* of specialised agents that share the same security, memory, registry, monitoring and approval machinery.

It has three audiences, each with their own screen:

| Audience | What they do there |
| --- | --- |
| Patients | See appointments, search availability, book, reschedule, cancel, follow their recovery, chat with the agent |
| Clinicians | See their schedule and patients, handle recovery escalations, work a human review queue |
| Operations | Run a command centre over appointments, patients, monitoring and the agent fleet |

And three workflows:

1. **Patient access.** A conversational agent that books and manages appointments. It remembers preferences between sessions (for example "Main Clinic, afternoons").
2. **Recovery episodes.** A workflow that stays alive for days or weeks after a procedure. It schedules follow-ups, sends outreach, scores structured risk signals, tracks whether the patient is following the plan, and escalates to a clinician when needed.
3. **Supply replenishment.** Agents watch stock, contact a (synthetic) supplier and draft a purchase order, then stop. A human must approve the spend.

## 2. The five ideas worth copying

**Conversation is separate from authorization.** The model works out what someone is asking for. Ordinary code decides whether they are allowed and performs the action. A patient's identity comes from their login, never from what the model says. This is why prompt injection cannot reach another patient's records: the model was never the thing guarding them.

**Agents know when not to act.** Clinical risk produces a human review, not a medical decision. Procurement agents can draft an order but cannot approve it. The "stop here and ask a person" step is part of the design, not an afterthought.

**Capabilities, not chains.** Workflows ask for a capability ("evaluate risk", "draft purchase order") rather than calling a specific agent. EIR's authors say this is what let them add supply workflows without rewriting recovery.

**Long-running work is event-driven.** A recovery episode cannot live inside one chat request. State is stored durably, steps are triggered by messages, and a scheduler wakes the workflow up days later.

**Agents are first-class identities.** Each agent authenticates as itself with the minimum permissions it needs, its outbound traffic goes through a gateway with an allowlist, and everything is traced.

## 3. EIR's stack

| Layer | What they used |
| --- | --- |
| Frontend | Next.js, TypeScript |
| Backend | FastAPI, Python |
| Agents | Google ADK, Gemini 3.5 Flash |
| Agent hosting | Google's managed Agent Runtime, with Memory Bank, Agent Registry, Agent Identity, Agent Gateway |
| Guardrails | Model Armor, plus backend role checks as the final boundary |
| Clinical data | Cloud Healthcare API, FHIR R4 (Patient, Practitioner, HealthcareService, Schedule, Slot, Appointment) |
| Operational state | Firestore |
| Async work | Pub/Sub, Cloud Scheduler |
| Monitoring | Cloud Logging, Trace, Monitoring |
| Infrastructure | Terraform; GitHub Actions deploying with Workload Identity Federation (no stored keys) |
| Voice | Voximplant and Gemini Live, which they mark as unverified |

Lessons they reported that will save you time:

- Memory Bank is attached to the agent's runtime resource; it is not a standalone resource.
- Cloud Run consumes the `Authorization` header itself, so agent-identity calls to a Cloud Run backend need care.
- With gateway enforcement on, even Gemini's own endpoints must be on the allowlist. They fixed the allowlist rather than turning enforcement off.
- Seeding FHIR with transaction bundles behaved differently from local fixtures; they switched to `PUT` with stable IDs.

## 4. What "production level" adds

A hackathon demo proves the idea works once with fake data. Production means it keeps working, safely, with real people. The gap is mostly not agent code.

| Gap | Demo | Production |
| --- | --- | --- |
| Data | 12 synthetic patients | Real patient data, which brings legal duties (below) |
| Identity | Demo logins | Real sign-in, MFA for staff, sessions that expire, access tied to care relationships |
| Audit | Traces | An append-only record of who saw or changed what, kept for years |
| Failure | Retry by hand | Idempotent steps, dead-letter queues, alerts, a runbook |
| Agent quality | Looks right in the demo | An evaluation suite run on every change, including adversarial prompts |
| Clinical rules | Developer-chosen thresholds | Thresholds owned and signed off by clinicians, versioned |
| Integration | Its own FHIR store | The hospital's actual record system and scheduling system |
| Approval | Any ops user | Separation of duties: the requester cannot approve their own spend |
| Operations | One environment | Dev, staging, production; backups; tested restore; on-call |

### The regulatory part, briefly

This is not legal advice; confirm each point with counsel before handling real data.

- **HIPAA (US).** If you handle patient data for a hospital you are generally its "business associate". You need a signed agreement (BAA) with the hospital and with every vendor that touches the data, including your cloud and model provider. Check which specific services your provider covers under its BAA before using them: newer agent services may not be.
- **Medical device rules.** Software that informs clinical decisions can be regulated as a medical device. Keeping the system to administration and escalation, with clinicians making the decisions, is a deliberate way to stay on the lower-risk side. A risk score that drives care is closer to the line than a booking assistant.
- **Other regions** have their own regimes (GDPR in the EU, DPDP in India, and so on). Decide your first market early because it fixes where data may live.

The practical consequence: **keep using synthetic data until the agreements, audit logging and access controls are in place.** The roadmap in [prd/README.md](prd/README.md) is ordered around that.

## 5. How this repo maps to EIR

| EIR concept | Here | State |
| --- | --- | --- |
| Backend authorization as final boundary | [backend/app/auth.py](../backend/app/auth.py) | Tested; real sign-in needs an identity provider |
| Deterministic scheduling on FHIR | [scheduling.py](../backend/app/scheduling.py), [fhir.py](../backend/app/fhir.py) | Tested against a HAPI FHIR server |
| Capability routing and fleet controls | [capabilities.py](../backend/app/capabilities.py) | Tested |
| Recovery episodes, event-driven | [recovery.py](../backend/app/recovery.py), [events.py](../backend/app/events.py) | Tested with simulated time; Pub/Sub path unverified |
| Supply: draft, then human approval | [supply.py](../backend/app/supply.py), [approvals.py](../backend/app/approvals.py) | Tested against a synthetic supplier |
| Patient Access agent | [agent.py](../backend/app/agent.py), [chat.py](../backend/app/chat.py) | Tested with scripted models; never run on a real one |
| Memory Bank, managed sessions | [managed.py](../backend/app/managed.py) | Wiring only |
| Model Armor | [model_armor.py](../backend/app/model_armor.py) | Client built; unverified against the live service |
| Three portals | [frontend/app/](../frontend/app/) | Built |
| GCP infrastructure, keyless deploys | [infra/terraform/](../infra/terraform/) | Validates; never applied |
| Agent Gateway, Agent Identity, Agent Registry | — | Not built |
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
