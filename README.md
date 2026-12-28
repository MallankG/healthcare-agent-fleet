# Relay

**Care, coordinated.** Relay is a hospital "agent fleet": AI agents that do the busywork of care (booking visits, following up after surgery, checking bills, keeping stock) while plain, tested code decides who can see what, and a human makes every clinical or financial call.

**Live demo:** <https://relay-care-demo.vercel.app>. Pick a made-up patient, clinician or operations lead; no sign-up. The backend sleeps when idle, so the first load can take about a minute.

**Videos:** [launch film](brag-output/brag-60.mp4) (60 s, narrated) · [hook film](demo/relay-hook-60s.mp4) (60 s, fast-cut; [7 s cut](demo/relay-hook-7s.mp4)) · [walkthrough](demo/relay/relay.mp4) (90 s, recorded live). The hook films flash between light and dark in the first seconds.

> Synthetic data only. Not HIPAA compliant, not a medical device, and it does not diagnose. [docs/READINESS.md](docs/READINESS.md) says exactly what is and is not proven.

![Relay's clinician screen: two patients whose recovery check-ins need a person to look, each with an Acknowledge button](docs/images/clinician-queue.png)

| Patient | Operations |
| --- | --- |
| ![Patient home screen with the next visit, recovery check-ins and messages](docs/images/patient-home.png) | ![Operations command center with two agent-drafted orders waiting for approval and a stock watch list](docs/images/operations-command-center.png) |

## Highlights

- **Four AI agents, one safety model.** Patient access (chat booking on Gemini), recovery follow-up, billing review and supply ordering share one identity, approval and audit layer, built with FastAPI, Google ADK and Next.js.
- **Safety enforced in code, not prompts.** Patient identity comes only from the signed token; agents can request a review but never approve one; booking by chat needs the patient's own yes. On the live system, 20 patients racing for one slot produced exactly one booking.
- **Tested against a real model.** 95% (52/55) on a 55-case evaluation suite (booking, clinical refusals, prompt injection) on real Gemini, with zero privacy or safety failures.
- **Fast on free hardware.** On Render's free 0.1-CPU plan: API p50 ~150 ms across the country, 0 errors under sustained load, and bursts answered 429 by a token-bucket limiter instead of failing. Website TTFB 80–94 ms, Lighthouse 94–99.
- **Built to last for days, not one request.** Recovery plans run on a scheduler for a week; handlers are idempotent, so a redelivered event never sends a second message or a second order. Tested with redelivery and a mid-step crash.
- **Runs for $0.** Vercel + Render + Gemini free tier, with an app-wide Gemini limiter that keeps the assistant inside the free quota. The Google Cloud version is written in Terraform and validated.

## Why it exists

Hospitals lose patients in the gaps between systems: a visit that is hard to book, a check-in nobody sends after surgery, a bill with a duplicate charge, gloves that run out on a Friday. Most of that is coordination, not medicine, so agents can do it, **as long as they cannot exceed their authority**. Relay is built around that one idea:

- **Identity comes from the token, never from the model.** No route, tool or prompt can ask for another patient's data; the agent's tools look the patient up from the signed-in session.
- **Agents draft, people decide.** An agent can request a review (an escalation, a purchase order, a billing dispute) but never approve one. Orders also need someone other than the requester.
- **Everything is replay-safe and audited.** Event handlers use deterministic IDs so a redelivered message never sends a second text or a second order; every read and write of patient data is logged with who, what and when.

## Status

Built, tested (90 unit tests, integration tests against a real FHIR server and the Firestore emulator) and **deployed for free**: the website on Vercel, the API on Render, the assistant on Google's free Gemini tier. Against the [product requirements](docs/prd/README.md), every patient-facing and workflow requirement is done; what is left needs a hospital or a paid cloud project (an outbound gateway, a separate identity per agent, penetration test, clinical sign-off). Details in [HANDOFF.md](HANDOFF.md).

## Performance (measured on the live deployment)

Measured on 2026-12-24 against the deployed demo (Render free plan: 0.1 CPU, 512 MB; Vercel free plan), from a client across the country. Method, per-endpoint tables and limits: [docs/PERFORMANCE.md](docs/PERFORMANCE.md).

| | |
| --- | --- |
| API latency | **p50 ~150 ms, p95 ~200 ms** under load; the app adds under ~25 ms over the network floor |
| Sustained load | **240 requests at 8 req/s, 0 errors**, p99 486 ms |
| Rate limiting | 150-request burst from one user: served up to the limit, **the rest answered 429**, no 5xx |
| Concurrency safety | **20 patients racing for one slot: exactly 1 booking**, 19 clean 409s |
| Website | **TTFB p50 80–94 ms** on every page; Lighthouse mobile **94–99 performance, 100 best practices, 100 SEO**, CLS 0 |
| AI assistant | Real Gemini: typical turn **0.8–3.8 s**; **95% (52/55)** on the evaluation suite with zero privacy or safety failures |

## What you can try

| As | You can |
| --- | --- |
| **Patient** (Alice) | Book, move or cancel visits by form or by chatting with the assistant; join a waitlist; answer a recovery check-in; read messages; see bills and have the billing agent check one for errors (duplicates, prices above the hospital's list, cancelled visits, insurance left off) |
| **Clinician** (Dr. Kim) | See only patients in your care, start recovery plans, read check-ins, refer patients, and decide escalations the plan's rules raise (a pain score of 9, missed check-ins) |
| **Operations** (Lee or Mora) | Approve purchase orders and billing disputes, watch stock, switch agents on or off without a deploy, read the audit log |

In the background, recovery plans advance for days on a scheduler, missed check-ins are chased then escalated, overdue reviews re-notify, and low stock opens a replenishment case.

## The agents

| Agent | Does | Cannot |
| --- | --- | --- |
| Patient access (Gemini) | Finds slots, books, reschedules, cancels, joins waitlists, lists and checks bills, all by chat | See other patients, book without a clear yes, give medical advice, promise refunds |
| Recovery | Sends scheduled check-ins, scores them with versioned rules, escalates to the care team | Decide anything clinical |
| Billing | Checks each bill line against the price list, the visit record and the insurance plan; drafts a dispute | Change a bill: billing staff approve or uphold |
| Inventory and procurement | Spots low stock, gets a quote, drafts an order, sends it exactly once after approval | Spend money |

The assistant was tested against real Gemini on the 55-case evaluation suite (booking, confirming, clinical questions, prompt injection, out of scope, tool errors); see [HANDOFF.md](HANDOFF.md) for the latest score. A limiter keeps the whole app under the free-tier quota and answers "busy" instead of failing.

## How it is built

```
Browser (Next.js 16, Vercel)
   │  signed token
   ▼
FastAPI (Render / Cloud Run) ── roles + record checks on every route ── audit log
   ├─ Patient Access agent (Google ADK + Gemini) ── tools look up identity from the session
   ├─ Recovery, Billing, Supply workflows ── event bus (inline / Pub/Sub), idempotent handlers
   ├─ Approvals queue ── humans decide; deadlines and re-notification
   └─ Stores: FHIR (appointments), Firestore or memory (everything else)
```

Stack: Python 3.13, FastAPI, Google ADK, Gemini, FHIR R4, Firestore, Pub/Sub, Next.js 16, Tailwind 4, Terraform (Google Cloud, validated), Docker, GitHub Actions. Design decisions and trade-offs are in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/INTERVIEW.md](docs/INTERVIEW.md).

## Documents

| Read this | For |
| --- | --- |
| [HANDOFF.md](HANDOFF.md) | Current state, what is next, what is blocked. Start here to continue the work |
| [docs/PROJECT_EXPLAINER.md](docs/PROJECT_EXPLAINER.md) | What Relay does, the ideas behind it, the stack, and what "production level" adds |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Components, data flow, security model, decisions |
| [docs/prd/](docs/prd/README.md) | Requirements per product area, with the state of each, and the roadmap |
| [docs/READINESS.md](docs/READINESS.md) | The gates before real data, and what each part has actually been verified against |
| [docs/SECURITY.md](docs/SECURITY.md) | Threat model and known weaknesses |
| [docs/DEPLOY.md](docs/DEPLOY.md) | How to run it: on your machine, as the free public demo (Vercel + Render), or on Google Cloud |
| [docs/RUNBOOK.md](docs/RUNBOOK.md) | Deploying, operating, incidents, backup |
| [docs/PERFORMANCE.md](docs/PERFORMANCE.md) | Latency, load, rate-limit, concurrency and page-speed results from the live deployment |
| [docs/COSTS.md](docs/COSTS.md) | Running at no cost: locally with Docker, or inside Google Cloud's free allowances |
| [docs/INTERVIEW.md](docs/INTERVIEW.md) | Interview questions about this project, with answers grounded in what was actually built |
| [docs/INTEGRATION.md](docs/INTEGRATION.md) | What a pilot hospital must provide and what will need adapting |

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
  ratelimit.py       token-bucket limits (user, chat, address, failed tokens, Gemini calls)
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

