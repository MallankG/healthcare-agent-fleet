# Architecture

Target architecture for Hygieia, with what exists today marked. Background and vocabulary are in [PROJECT_EXPLAINER.md](PROJECT_EXPLAINER.md); requirements are in [prd/](prd/).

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

| Component | Responsibility | Today |
| --- | --- | --- |
| Frontend | Three role-specific portals. Holds no secrets and makes no authorization decisions | Stubs |
| Backend API | The only path to data. Verifies tokens, enforces roles and ownership, runs workflows | Working |
| Deterministic services | Scheduling rules, review queue. Pure business logic | Working, in-memory |
| Capability registry | Maps capability names to handlers | Working, in-process |
| Workflows | Recovery episodes and supply replenishment, composed of capability calls | Working, inline only |
| Agent runtime | Hosts ADK agents. Agents reach data only through backend tools | Agent defined |
| FHIR store | System of record for scheduling resources | Terraform written |
| Firestore | Operational state: episodes, reviews, purchase orders, audit log | Terraform written |
| Pub/Sub + Scheduler | Step delivery and wake-ups for long-running workflows | Topics in Terraform |
| Gateway + Model Armor | Egress allowlist and content inspection for agent traffic | Not started |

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

The agent never sees or chooses a patient ID. `/chat` is not built yet; the tools and the state contract are in [backend/app/agent.py](../backend/app/agent.py).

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

Today's gaps against this table: tokens are dev-grade shared-secret JWTs; there is no audit log, rate limiting, gateway or Model Armor. These are M1 and M3 in the [roadmap](prd/README.md).

## Data

| Data | Store | Why |
| --- | --- | --- |
| Patient, Practitioner, HealthcareService, Schedule, Slot, Appointment | FHIR R4 store | Standard model; the integration surface for hospital systems |
| Recovery episodes, check-ins, workflow step state | Firestore | Durable, document-shaped, cheap to query by episode |
| Reviews, purchase orders | Firestore | Operational, not clinical record |
| Audit log | Firestore now; append-only export to BigQuery or locked storage before real data | Retention and tamper resistance |
| Conversation memory | Memory Bank, scoped per patient | Preferences across sessions |

Slot booking must be atomic. In-memory this is a lock; against FHIR it is a conditional update on the Slot's version (`If-Match`), retried on conflict.

## Long-running workflows (M2 design)

- One Firestore document per episode holds its state and next due time.
- Every step is a Pub/Sub message carrying `episode_id` and a step ID. Handlers are idempotent: a step that already ran is a no-op.
- Cloud Scheduler publishes a tick; a handler finds due episodes and enqueues their next step.
- Failed messages go to the dead-letter topic and raise an alert.

Chosen over a workflow engine because the state machines are small and the pieces are already in the stack. Revisit if workflows grow branching or compensation logic.

## Decisions

| # | Decision | Reason | Revisit when |
| --- | --- | --- | --- |
| 1 | Google Cloud, ADK, Gemini | Matches the reference project; Healthcare API gives a managed FHIR store | A target hospital mandates another cloud |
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
