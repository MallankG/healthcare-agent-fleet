# Relay

A hospital agent fleet: software agents that coordinate patient access, post-procedure recovery follow-up, billing disputes and supply replenishment, with deterministic authorization and human approval for anything clinical or financial.

Built as a production-minded portfolio project: the goal was not a demo that works once, but a system whose safety properties are enforced in code and proven by tests.

> **Status: built and tested locally; never deployed; not ready for real patients.** Synthetic data only. Not HIPAA compliant, not a medical device, and it does not diagnose. [docs/READINESS.md](docs/READINESS.md) says exactly what is and is not proven.

## Documents

| Read this | For |
| --- | --- |
| [HANDOFF.md](HANDOFF.md) | Current state, what is next, what is blocked. Start here to continue the work |
| [docs/PROJECT_EXPLAINER.md](docs/PROJECT_EXPLAINER.md) | What Relay does, the ideas behind it, the stack, and what "production level" adds |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Components, data flow, security model, decisions |
| [docs/prd/](docs/prd/README.md) | Requirements per product area, with the state of each, and the roadmap |
| [docs/READINESS.md](docs/READINESS.md) | The gates before real data, and what each part has actually been verified against |
| [docs/SECURITY.md](docs/SECURITY.md) | Threat model and known weaknesses |
| [docs/DEPLOY.md](docs/DEPLOY.md) | How to run it: on your machine for free, or live on Google Cloud |
| [docs/RUNBOOK.md](docs/RUNBOOK.md) | Deploying, operating, incidents, backup |
| [docs/COSTS.md](docs/COSTS.md) | Running at no cost: locally with Docker, or inside Google Cloud's free allowances |
| [docs/INTERVIEW.md](docs/INTERVIEW.md) | Interview questions about this project, with answers grounded in what was actually built |
| [docs/INTEGRATION.md](docs/INTEGRATION.md) | What a pilot hospital must provide and what will need adapting |

## What it does

- **Patients** book, reschedule and cancel appointments by form or by chatting with an assistant, join a waitlist, answer recovery check-ins, read messages, and see their bills. A billing agent checks a bill for errors (duplicates, prices above the hospital's list, cancelled visits, insurance left off) and drafts a dispute.
- **Clinicians** start recovery plans for patients in their care, see check-ins, and decide escalations that the plan's rules raise.
- **Operations** approve drafted purchase orders and billing disputes, watch stock, switch agents and capabilities on or off, and read the audit log.
- **In the background** recovery plans advance for days on a scheduler, missed check-ins are chased then escalated, overdue reviews are re-notified, and low stock opens a replenishment case.

The rules that make this safe are enforced in code, not prompts: a patient's identity comes only from their token; an agent can request a review but never decide one; nothing is ordered until a human other than the requester approves.

## Run it

Quickest, with everything real except the cloud (needs Docker; see [docs/COSTS.md](docs/COSTS.md)):

```bash
docker compose up --build
```

Then open <http://localhost:3000>. It starts with demo data: two weeks of synthetic activity across all three portals (who to sign in as is in [HANDOFF.md](HANDOFF.md), "Demo data"). If ports 3000 or 8000 are busy, set `FRONTEND_PORT` and `BACKEND_PORT`. Or run the two processes directly, as below; add `DEMO_DATA=true` to the backend command for the same demo data.

Requires [uv](https://docs.astral.sh/uv/) and Node 22+. All commands below use in-memory synthetic data.

Backend, from `backend/`:

```bash
uv sync --extra agent
```

```bash
AUTH_MODE=dev AUTH_JWT_SECRET=dev-secret-dev-secret-dev-secret-00 DB_BACKEND=memory EVENT_BUS=inline CORS_ORIGINS=http://localhost:3000 uv run uvicorn app.main:app --port 8000
```

Frontend, from `frontend/`:

```bash
npm install
```

```bash
npm run dev
```

Open <http://localhost:3000> and pick a synthetic user. Try: sign in as Dr. Kim and start a plan for `pat-alice`; sign in as Alice and send a check-in with pain 9; go back to Dr. Kim's Reviews.

The assistant tab needs a free Gemini key: put it in `GOOGLE_API_KEY` in `.env` (see [.env.example](.env.example)). Without it the assistant replies that it is unavailable and the rest of the portal works.

Background work (recovery steps, overdue reminders, stock checks) is **off by default** to keep everything free; set `WORKERS_ENABLED=true` to turn it on. It runs when the scheduler calls `POST /internal/tick`; locally, call it yourself with a `system` token, or use `docker compose`, which runs it every minute when enabled.

## Test it

Everything, from the repository root:

```bash
make check
```

Integration tests need a FHIR server and the Firestore emulator; the commands are at the top of [backend/tests/test_integration_fhir.py](backend/tests/test_integration_fhir.py) and [backend/tests/test_db_contract.py](backend/tests/test_db_contract.py). CI runs them on every push.

Agent evaluations against a real model (needs credentials), from `backend/`:

```bash
AUTH_MODE=dev AUTH_JWT_SECRET=dev-secret-dev-secret-dev-secret-00 DB_BACKEND=memory EVENT_BUS=inline uv run --extra agent python -m evals.run --min 0.9
```

## Layout

```
backend/app/
  auth.py            token verification (dev and OIDC), roles
  ratelimit.py       token-bucket limits (user, chat, address, failed tokens)
  routes.py          HTTP API; translates HTTP to domain calls
  scheduling.py      booking rules            fhir.py     scheduling repository (memory, FHIR)
  recovery.py        recovery episodes        db.py       document store (memory, Firestore)
  supply.py          replenishment            supplier.py synthetic supplier
  billing.py         bills, error checks, disputes
  approvals.py       human review queue       events.py   event bus (inline, Pub/Sub)
  capabilities.py    capability registry and on/off flags
  agent.py chat.py   Patient Access agent and conversation runner
  guard.py model_armor.py   input/output screening
  audit.py trace.py  audit log, request tracing
  smart.py managed.py       external FHIR auth; managed sessions and memory
  seed.py            synthetic data
backend/evals/       agent evaluation cases and runner
backend/tests/       unit, contract and integration tests
frontend/            Next.js portals: patient, clinician, ops
infra/terraform/     Google Cloud infrastructure (validated, never applied)
docs/                everything in the table above
```

Deliberate shortcuts are marked in code with `ponytail:` comments naming the limit and the upgrade path. Search for them before relying on a module at scale.

## Acknowledgements

The idea of a coordinated hospital agent fleet was sparked by the [EIR: Healthcare Agent Fleet](https://devpost.com/software/eir-healthcare-agent-fleet) hackathon entry. Relay is a separate implementation; no code was taken from it.
