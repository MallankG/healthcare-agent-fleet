# Architecture

Target architecture for Relay, with what exists today marked. Background and vocabulary are in [PROJECT_EXPLAINER.md](PROJECT_EXPLAINER.md); requirements are in [prd/](prd/).

## Principles

1. **The model proposes, deterministic code disposes.** Agents interpret intent and call tools. Tools enforce identity, ownership and business rules. No authorization decision is ever made by a prompt.
2. **Identity comes from the token.** A patient ID is never accepted from a request body, a tool argument or model output.
3. **Critical actions stop at a human.** Clinical escalations and spend are requests for review; only an authenticated human with the right role can decide them.
4. **Workflows depend on capabilities, not agents.** Agents register what they can do; workflows dispatch by capability name.
5. **Everything long-lived is durable and event-driven.** No workflow state lives in process memory.
6. **Defence in depth, with the backend last.** Gateway and model guardrails reduce risk; backend authorization is what must hold if they fail.

## System

```mermaid
flowchart TB
  subgraph Users
    P[Patient portal]
    C[Clinician workspace]
    O[Ops command center]
  end
  P & C & O --> UI[Next.js frontend<br/>Cloud Run]
  UI -->|OIDC bearer token| API[FastAPI backend<br/>Cloud Run]

  subgraph Backend[Backend: the authorization boundary]
    API --> AUTH[Auth + RBAC]
    AUTH --> SVC[Deterministic services<br/>scheduling, approvals]
    AUTH --> WF[Workflows<br/>recovery, supply]
    WF --> CAP[Capability registry]
  end

  API -->|session with patient_id in state| AG[Agent runtime<br/>Google ADK + Gemini]
  AG -->|tools only| SVC
  AG --- MEM[(Memory Bank)]
  AG -->|egress allowlist| GW[Agent Gateway + Model Armor]

  SVC --> FHIR[(FHIR R4 store<br/>Cloud Healthcare API)]
  SVC & WF --> FS[(Firestore<br/>episodes, reviews, POs, audit)]
  WF <--> PS[[Pub/Sub]]
  SCH[Cloud Scheduler] --> PS
  API & AG --> OBS[Logging, Trace, Monitoring]
```

## Components

| Component | Responsibility | Code | State |
| --- | --- | --- | --- |
| Frontend | Three role-specific portals. Holds no secrets and makes no authorization decisions | `frontend/app/` | Built; development sign-in only |
| Backend API | The only path to data. Verifies tokens, enforces roles and ownership | `routes.py`, `auth.py` | Built, tested |
| Scheduling | Booking rules; repository with in-memory and FHIR implementations | `scheduling.py`, `fhir.py` | Built; FHIR verified against HAPI, not against Cloud Healthcare API |
| Document store | Operational state; in-memory and Firestore implementations behind one contract | `db.py` | Built; Firestore verified against the emulator |
| Approvals | Review queue, separation of duties, multi-approver, deadlines | `approvals.py` | Built, tested |
| Capability registry | Capability to handler map, with on/off flags | `capabilities.py` | Built, in-process |
| Event bus | Inline (dev/test) or Pub/Sub with push delivery | `events.py` | Built; Pub/Sub path unverified |
| Recovery | Episodes, check-ins, rule evaluation, escalation | `recovery.py` | Built, tested |
| Supply | Stock checks, quotes, draft orders, transmit | `supply.py`, `supplier.py` | Built against a synthetic supplier |
| Chat sessions | Conversation history stored per patient in the document store, so chat survives restarts and works across instances | `sessions.py` | Built, tested |
| Agent | Patient Access agent and chat runner | `agent.py`, `chat.py`, `managed.py` | Built; tested with a scripted model only |
| Guardrails | Model Armor screening, fail closed | `guard.py`, `model_armor.py` | Built; unverified against the live service |
| Audit and tracing | Append-only audit entries; trace ID on every log line | `audit.py`, `trace.py` | Built, tested |
| External FHIR auth | SMART Backend Services, for a hospital's own server | `smart.py` | Built; unverified against a real EHR |
| Infrastructure | Cloud Run, Firestore, FHIR store, Pub/Sub, Scheduler, IAM, alerts | `infra/terraform/` | Validates; never applied |

## Request flows

### Patient books by chat

```mermaid
sequenceDiagram
  actor Patient
  participant UI as Frontend
  participant API as Backend
  participant AG as Access agent
  participant S as scheduling.py
  Patient->>UI: "Afternoon cardiology at Main Clinic"
  UI->>API: POST /chat (bearer token)
  API->>API: verify token, role = patient
  API->>AG: run turn, session state patient_id = token.sub
  AG->>S: search_slots(service, location)
  S-->>AG: free slots
  AG-->>Patient: offers a slot, asks to confirm
  Patient->>AG: "Yes"
  AG->>S: book(state.patient_id, slot_id)
  S->>S: lock, check slot is free
  S-->>AG: appointment
  AG-->>Patient: confirmation
```

The agent never sees or chooses a patient ID. The session is looked up by (patient, session ID), so one patient cannot continue another's conversation. See [backend/app/chat.py](../backend/app/chat.py) and [backend/app/agent.py](../backend/app/agent.py).

### Recovery escalation

1. A check-in arrives (portal today; outreach reply later).
2. The workflow dispatches `risk.evaluate`. The handler applies fixed thresholds.
3. If it escalates, the workflow creates a `recovery_escalation` review requiring the `clinician` role.
4. A clinician sees it in their queue and decides. The decision records who made it.

The system never tells the patient a clinical conclusion.

### Supply replenishment

1. Ops (later: a schedule) triggers replenishment for an item.
2. `inventory.check_stock` compares on-hand with the reorder point.
3. `procurement.draft_po` creates a purchase order with status `draft`.
4. The workflow creates a `purchase_order` review requiring `ops`. Nothing is sent to a supplier.
5. Approval moves the order to `authorized`; rejection to `rejected`. A decision is final.

## Security model

| Layer | Control | Fails safe to |
| --- | --- | --- |
| Edge | TLS, OIDC sign-in, MFA for staff | No session |
| Backend | Token verification, role per route, ownership per record | 401 / 403 / 404 |
| Tools | Identity from session state only; errors returned, not raised into the model | Tool error |
| Agent egress | Gateway allowlist; agents have their own least-privilege identity | Blocked call |
| Model I/O | Model Armor inspection for injection and sensitive data | Blocked turn |
| Human boundary | Reviews for clinical and financial actions | Stays pending |
| Data | Encryption at rest and in transit; PHI never in logs or traces | — |
| Delivery | Workload Identity Federation from CI; no long-lived keys | — |

Rules that follow from this:

- "Not found" and "not yours" return the same response, so one patient cannot probe for another's records.
- Log identifiers and event types, not message text or clinical content.
- A new agent gets a new identity and an explicit tool list. It does not inherit another agent's permissions.

Gaps against this table today: the portal uses a development sign-in; the audit log is in the ordinary document store rather than tamper-resistant storage; rate limiting is per instance; the agent gateway and per-agent identities are not built. See [SECURITY.md](SECURITY.md) for the threat model and [READINESS.md](READINESS.md) for the gates.

## Load and abuse control

Three layers, from the outside in. Only the last two exist in free-tier mode.

| Layer | What it does | Where | Cost |
| --- | --- | --- | --- |
| Edge (optional) | Global HTTPS load balancer: one domain, `/api/*` to the backend and everything else to the portal. Cloud Armor refuses an address above 300 requests a minute and bans repeat offenders for five minutes. Cloud Run then accepts traffic only from the load balancer | `infra/terraform/edge.tf`, `enable_load_balancer` | Paid; off by default |
| Platform | Cloud Run balances requests across instances automatically, starts a new instance when one is handling 40 requests, and stops at a fixed instance cap | `infra/terraform/run.tf` | Free allowance |
| Application | Token-bucket limits: 120 a minute per signed-in user, 10 a minute per patient on chat (each turn costs model calls), 600 a minute per client address, and an address that sends 20 rejected tokens in a minute is cut off before token verification | `backend/app/ratelimit.py`, `main.py` | Free |

Limits return `429` with a `Retry-After` header. The client address is taken from `X-Forwarded-For` counting from the right by the number of proxies we operate (`TRUSTED_PROXY_HOPS`), because everything to the left of that is written by the client and can be forged.

Application buckets live in each instance's memory, so with N instances a client can reach N times the limit. With the instance cap at 2 that is an acceptable worst case; a limit that must hold exactly belongs at the edge.

## Data

| Data | Store | Why |
| --- | --- | --- |
| Patient, Practitioner, HealthcareService, Schedule, Slot, Appointment | FHIR R4 store | Standard model; the integration surface for hospital systems |
| Recovery episodes, check-ins, workflow step state | Firestore | Durable, document-shaped, cheap to query by episode |
| Reviews, purchase orders | Firestore | Operational, not clinical record |
| Audit log | Firestore now; append-only export to BigQuery or locked storage before real data | Retention and tamper resistance |
| Conversation memory | Memory Bank, scoped per patient | Preferences across sessions |

Slot booking must be atomic. In-memory this is a lock; against FHIR it is one transaction bundle: a conditional update of the Slot (`If-Match` on its version) plus creation of the Appointment. A version conflict fails the whole bundle and the caller gets a 409.

## Long-running workflows

- One Firestore document per episode holds its state and next due time.
- Every step is an event carrying `episode_id` and a step number. Handlers are idempotent: side effects write documents with IDs derived from the event key (`db.create` fails if present), and the state change is conditional on the step number.
- A human decision and its side effect are separate steps. If the process dies between them, the scheduler tick finds the decided-but-unapplied review and re-publishes it.
- Cloud Scheduler publishes a tick; a handler finds due episodes and enqueues their next step.
- Failed messages go to the dead-letter topic and raise an alert.

Chosen over a workflow engine because the state machines are small and the pieces are already in the stack. Revisit if workflows grow branching or compensation logic.

## Decisions

| # | Decision | Reason | Revisit when |
| --- | --- | --- | --- |
| 1 | Google Cloud, ADK, Gemini | One provider covers hosting, a managed FHIR store (Healthcare API) and an agent framework with first-party model support | A target hospital mandates another cloud |
| 2 | Backend is the only data path, including for agents | One place to enforce and audit access | Never |
| 3 | Capability registry is an in-process dict | One service today | Agents run as separate services: move to Agent Registry |
| 4 | Pub/Sub + Scheduler, no workflow engine | Small state machines | Workflows need compensation or complex branching |
| 5 | Risk scoring is fixed rules | Explainable, reviewable by clinicians, testable | A clinically validated model exists and is approved |
| 6 | Monorepo | One team, shared versions | Teams split |

## Not decided yet

- Identity provider and how clinician-to-patient care relationships are represented.
- Outreach channels (SMS, email, voice) and their consent rules.
- First deployment region, which fixes data residency.
- Whether agents run on the managed runtime or alongside the backend on Cloud Run for M1.
