# Hygieia

A hospital agent fleet: specialised AI agents that coordinate patient access, post-procedure recovery, scheduling and supply work, with deterministic authorization and human approval for anything clinical or financial.

This is an independent, production-oriented build inspired by [EIR: Healthcare Agent Fleet](https://devpost.com/software/eir-healthcare-agent-fleet). No code is taken from that project. "Hygieia" is a working name.

> **Status: scaffold.** Synthetic data only. Not HIPAA compliant, not a medical device, and it does not diagnose. See [what is real today](#what-is-real-today).

## Documents

| Read this | For |
| --- | --- |
| [docs/PROJECT_EXPLAINER.md](docs/PROJECT_EXPLAINER.md) | What the original project is, the ideas behind it, and what "production level" adds |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Components, data flow, security model, key decisions |
| [docs/prd/](docs/prd/) | One PRD per product area, plus the milestone roadmap |

## What is real today

| Area | State |
| --- | --- |
| Backend API (FastAPI) | Works, tested. Appointments, recovery check-ins, review queue, supply replenishment |
| Auth and roles | Works, tested. Dev-grade shared-secret JWT; OIDC is milestone M1 |
| Capability registry | Works. Workflows call capabilities by name |
| Human approval boundary | Works, tested. Purchase orders and clinical escalations wait for the right human role |
| Patient Access agent (Google ADK) | Defined and imports; never run against a live model |
| Data | In-memory and synthetic. FHIR store and Firestore are milestone M1 |
| Frontend (Next.js) | Builds. Home page and three portal stubs, no real screens |
| Terraform | Baseline resources written; never applied to a project |
| Long-running workflows, memory, gateway, Model Armor, voice | Not started |

## Run it

Requires [uv](https://docs.astral.sh/uv/) and Node 22+.

```bash
cp .env.example .env
```

Backend, from `backend/`:

```bash
uv sync
```

```bash
uv run pytest -q
```

```bash
AUTH_JWT_SECRET=dev-secret-dev-secret-dev-secret-00 uv run uvicorn app.main:app --reload
```

API docs are then at <http://localhost:8000/docs>. Every endpoint except `/healthz` needs a bearer token; mint a dev one with:

```bash
uv run python -c "import jwt,time;print(jwt.encode({'sub':'pat-alice','role':'patient','exp':int(time.time())+3600},'dev-secret-dev-secret-dev-secret-00',algorithm='HS256'))"
```

Roles are `patient`, `clinician` and `ops`.

Agent (needs a Google Cloud project with Vertex AI enabled and `gcloud auth application-default login`), from `backend/`:

```bash
uv sync --extra agent
```

```bash
uv run adk web
```

Frontend, from `frontend/`:

```bash
npm install
```

```bash
npm run dev
```

## Layout

```
backend/app/
  auth.py          token verification, roles (the final authorization boundary)
  scheduling.py    deterministic appointment rules
  capabilities.py  capability registry
  workflows.py     recovery and supply workflows, built from capabilities
  approvals.py     human review queue
  agent.py         Patient Access agent (Google ADK)
  store.py         synthetic in-memory data (to be replaced)
  main.py          HTTP API
backend/tests/     security and workflow tests
frontend/          Next.js app: patient, clinician, ops portals
infra/terraform/   GCP baseline
docs/              explainer, architecture, PRDs
```

Deliberate shortcuts are marked in code with `ponytail:` comments naming the limit and the upgrade path. Search for them before relying on any module.
