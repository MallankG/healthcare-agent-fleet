# Handoff

Working notes for whoever (human or model) continues this build. Keep it current: update it in the same commit as the work.

**Goal set by the owner:** build the whole project through every roadmap milestone in [docs/prd/README.md](docs/prd/README.md), using gstack, and keep this file good enough that another model can take over mid-way.

**Where it stands in one paragraph:** everything that can be built and proven without a cloud project, a real model, or other people is built and tested. No milestone is fully "reached" in the roadmap's sense, because each one ends in something running for real, and nothing has been deployed. The remaining work is listed under "Next, in order" and "Blocked on a human".

## How to work here

- Branches: `main` and `build/milestones` are at the same commit (the owner approved the merge on 2026-11-17). Do new work on a branch and fast-forward `main` only when the owner says so.
- Verify: `make check` (backend tests, then frontend build). gstack's `/verify` runs the same command through the `gstack:verify:` line in [CLAUDE.md](CLAUDE.md); it needs `gstack-checks trust` or `--allow-repo-commands` the first time. That declared check passes. gstack's separate `tests` lane reports FAIL because the repo has no `.gstack/pregate.json` mapping files to tests and its default runner does not know to run pytest from `backend/`; `gstack-checks run` prints a starter policy. Setting that up is open (it is toolchain configuration, not a failing test).
- gstack itself wants two one-time answers from the owner that were deferred: whether to upgrade gstack, and whether to add its skill-routing rules to `CLAUDE.md`. Ask them once; do not decide for them.
- Rules that must not be broken are in [CLAUDE.md](CLAUDE.md).
- Local servers for a browser check are defined in `.claude/launch.json` (`backend` on 8100, `frontend` on 3100).

## Status

Legend: **done** = built and passing automated tests. **unverified** = code exists but has never run against the real thing. **human** = cannot be done by writing code.

| Milestone | Code | What stops it being "reached" |
| --- | --- | --- |
| M0 Scaffold | done | — |
| M1 Real foundations | done | Deployed as the free public demo (Vercel + Render). Portal sign-in is the demo picker (identity provider not chosen). Agent runs on real Gemini |
| M2 Long-running recovery | done | Pub/Sub and Scheduler path unverified. Outreach only reaches the portal inbox |
| M3 Managed fleet | mostly done | Agent gateway and per-agent identities not built. Memory Bank and Model Armor unverified |
| M4 Production readiness | engineering parts done | Evaluations run on real Gemini: 52/55 (95%) on the full run, no blocking failures after the two-turn confirmation fix (booking, cancel and injection cases re-run: 11/12; open: change-08, the model treats an unknown appointment ID as the patient's real one). Pen test, agreements, clinical sign-off, restore drill are human work. See [docs/READINESS.md](docs/READINESS.md) |
| M5 Pilot | adapter and guide only | Needs a partner hospital |

Per-requirement state is in the PRD tables ([01](docs/prd/01-patient-access.md), [02](docs/prd/02-recovery-episodes.md), [03](docs/prd/03-supply-replenishment.md), [04](docs/prd/04-fleet-platform.md)). What each part was actually verified against is in [docs/READINESS.md](docs/READINESS.md).

Test count at last update: 75 passing, 14 skipped locally (the skipped ones are integration tests that run in CI against HAPI FHIR and the Firestore emulator).

## Cost constraint (owner, 2026-11-17)

**Everything must be able to run on free tiers.** Keep it that way:

- The load balancer (`enable_load_balancer`) is the one paid, optional piece; it stays off by default.
- **Background workers are off by default** (`WORKERS_ENABLED` in the backend, `enable_workers` in Terraform). The owner asked for this on 2026-11-17 to keep everything free; do not turn them on by default. Tests set `WORKERS_ENABLED=true` in `conftest.py`.
- **The owner is a student with no budget.** Prefer options that need no payment card at all (local Docker, Vercel Hobby, Gemini API key from AI Studio). Google Cloud needs a card even for its free tier; say so whenever it comes up.
- `infra/terraform` has `free_tier = true` by default. Any new resource needs a free allowance, or must be switched off when `free_tier` is true. Record it in [docs/COSTS.md](docs/COSTS.md).
- `docker compose up --build` runs the whole stack locally at no cost and is verified. Keep it working; it is also the only place the full API has run against a real FHIR server and Firestore together.
- The assistant uses the Gemini API with a key in free-tier mode (Vertex AI has no free allowance). Free-tier content is used to improve Google's products, so synthetic data only.
- Default model is `gemini-3.1-flash-lite` (changed 2026-12-23). Tested with a real key: the free tier gave `gemini-3.8-flash` only 20 requests a day, while the lite model allows 15 a minute. `agent.gemini_budget` runs before every model call: it waits up to 20 s for a slot under `MODEL_CALLS_PER_MIN` (12, bursts of at most 2) and replies "busy" past that or once `MODEL_CALLS_PER_DAY` (400) is spent.

## Next, in order

Things a model can do without anyone's help:

The backend is complete for everything that does not need a cloud project, a model key or an owner decision (as of 2026-12-10). The frontend now covers every backend feature (2026-12-13). What is left:

1. **Assistant in the demo video:** needs a Gemini key. The video shows the assistant's screen but no reply, because nothing is faked. With `GOOGLE_API_KEY` set, add a chat step to the `assistant` scene in `demo/relay/build.py`.
2. **Automated UI tests** (Playwright) for the three main flows.
3. **Content security policy** header in `frontend/next.config.ts`.
4. **Visit-type booking rules (PA-11, rest):** needs an owner decision on what visit types exist and what each restricts.
5. **Stock usage trend (SR-9):** needs consumption data, which nothing records yet (stock only changes on receipt).

## Frontend

Next 16, Tailwind 4, GSAP/Lenis on the landing page only. The look follows the owner's Trojan Connect project, in Relay's mint and violet.

- Tokens, themes and motion: `frontend/app/globals.css`. Light by default, dark follows the device, and the top-bar button overrides it (`lib/hooks.ts`).
- Shared components: `components/ui/kit.tsx`. Shell and navigation: `components/layout/AppShell.tsx`. Screens: `components/screens/`. Landing scenes: `components/landing/`.
- The serif (Libre Caslon) is only for words a person wrote, such as patient notes.

## Demo video

`demo/relay/relay.mp4` is a 90-second narrated walkthrough recorded live from the app with ndemo. The story is in `demo/relay/build.py`; `demo/relay/render.sh` starts a fresh stack (ports 8101/3101), records and normalises the sound. `demo/relay/serve.sh stop` shuts the stack down. Run `serve.sh stop` first after changing frontend code, so it rebuilds.

`brag-output/brag-60.mp4` is the 60-second launch film: the 120-second `brag.mp4` cut down (hook, reveal, booking, recovery, billing, outro), with a billing scene (`composition/compositions/bill.html`, voice `vo12.wav`) after recovery. Rebuild the billing clip with `hyperframes render` on a project whose index mounts only `bill.html`, then splice it with ffmpeg.

## Public demo

Live at the Vercel project `relay-care-demo` (website) and the Render service `relay-care-demo-api` (backend), set up as in [docs/DEPLOY.md](docs/DEPLOY.md). `PUBLIC_DEMO=true` is the one backend switch; it refuses anything that could hold real data. Data is in memory and rebuilt on each Render wake-up.

## Demo data

`backend/app/demo.py` loads a believable two weeks of activity by running the real app code, so audit entries, messages and escalations are genuine side effects. `docker compose up` loads it automatically. The in-memory dev server loads it with `DEMO_DATA=true`, which `.claude/launch.json` sets. It loads only once: a marker document guards it.

Who to sign in as for each demo moment:

| Sign in as | What you will see |
| --- | --- |
| Alice (patient) | Cardiology and orthopedics booked (orthopedics after a referral), knee plan with 4 check-ins answered and none missed, messages |
| Dev (patient) / Dr. Kim | Pain jumped to 9 with fever last night: escalation waiting in Dr. Kim's queue, with Dev's note |
| Emeka (patient) / Dr. Nair | Answered day 1 then went quiet: missed-check-in escalation for Dr. Nair |
| Goran (patient) / Dr. Osei | A fever on day 3 escalated and Dr. Osei already acknowledged it |
| Carol (patient) | Finished a 10-day hip plan, physiotherapy booked |
| Bob (patient) | Dermatology appointment that was moved to a later day |
| Hana (patient) | On the cardiology waitlist, told a slot opened when Kofi cancelled |
| Lee or Mora (ops) | Gloves order received (stock 540); IV sets ($5,600) waiting for a second approver (Lee requested it and Mora already approved, so neither can finish it); N95 masks drafted by the system, which Lee can approve; gauze rejected; 90 audit entries |

Check it on any backend: `API=<backend url> python3 scripts/demo_check.py` (16 checks). `scripts/smoke.sh` uses people and stock the demo leaves alone, so it passes with or without demo data.

## API map (for frontend work)

All routes need a bearer token except `/healthz` and the dev sign-in. Roles in brackets.

| Area | Routes |
| --- | --- |
| Everyone | `GET /me`, `GET /messages`, `GET /services` (booking rules per service) |
| Patient | `GET /slots?service&location`, `GET/POST /appointments`, `DELETE /appointments/{id}`, `POST /appointments/{id}/reschedule`, `POST /waitlist`, `GET /referrals`, `GET /recovery` (episodes with `timeline` and `adherence`, plus check-ins), `POST /recovery/checkins`, `POST /chat`, `GET /bills` (with `totals`), `POST /bills/{id}/check` (findings; opens a `bill_dispute` review for ops) |
| Clinician | `GET /plans`, `GET /clinician/patients` (episodes carry `adherence`), `GET /clinician/patients/{id}/recovery`, `POST /clinician/referrals`, `POST /clinician/episodes`, `POST /clinician/episodes/{id}/close` |
| Clinician and ops | `GET /reviews`, `POST /reviews/{id}/decision` |
| Ops | `GET /supply`, `POST /supply/replenishment`, `POST /supply/receipts`, `GET /fleet`, `POST /fleet/flags`, `GET /audit` |
| Machines (`system`) | `POST /internal/tick` (recovery steps, overdue reviews, stock checks, visit reminders; a no-op unless `WORKERS_ENABLED`), `POST /internal/events` |
| Dev only | `GET /dev/users`, `POST /dev/login` |

Errors: 401 bad token, 403 wrong role, 404 not found or not yours (deliberately the same), 409 conflict (slot taken, already decided), 422 rule broken (message in `detail`, safe to show), 429 rate limited (`Retry-After` header).

Things that need the owner first: see the next section.

## Blocked on a human

| Item | What is needed | What it unblocks |
| --- | --- | --- |
| A GCP project with a billing account, and a go-ahead to create resources | Owner decision. Free-tier mode should cost nothing, but a billing account is still required and overage is charged | Every "unverified" item; follow [docs/RUNBOOK.md](docs/RUNBOOK.md) "First deployment" |
| A Gemini API key (free from Google AI Studio) | Owner creates it; never commit it | Running the assistant and `python -m evals.run` at no cost |
| Identity provider choice | Owner decision | Real portal sign-in; then delete the dev picker path from production builds |
| Agent gateway, agent identity, agent registry | Current provider documentation for the Terraform resources. They were not written because the resource names could not be verified offline | FP-4, FP-10 |
| Outreach channels | Provider accounts and consent rules | SMS/email/voice |
| Agreements, penetration test, clinical sign-off, pilot hospital | People | M4 gates, M5 |

## Design decisions already made

Follow these unless there is a concrete reason not to; record any change here.

1. **Two storage seams, each with a memory and a cloud implementation.** `db.py` is a small document store (memory, Firestore). `fhir.py` is the scheduling repository (memory, FHIR R4 over HTTP). Chosen by env (`DB_BACKEND`, `FHIR_BASE_URL`). Domain code never touches a backend directly. Both are held to the same behaviour by `tests/test_db_contract.py` and `tests/test_integration_fhir.py`.
2. **All document operations are single-document and atomic** (`create` fails if present, `update` is read-modify-write). No multi-document transactions; uniqueness and idempotency come from deterministic document IDs.
3. **Slot booking is one FHIR transaction bundle**: conditional `PUT` of the Slot (`If-Match`) plus `POST` of the Appointment. A version conflict is a 409 to the caller.
4. **One principal model for humans and machines.** Roles: `patient`, `clinician`, `ops`, `system`. `AUTH_MODE=dev` accepts HS256 tokens. `AUTH_MODE=oidc` (the default) verifies RS256 tokens against the issuer's JWKS; Google-signed tokens from the configured invoker service account map to `system`.
5. **Events**: `events.publish(type, key, **payload)`; handlers registered with `@events.on(type)`. Inline bus for tests and dev, Pub/Sub push to `POST /internal/events` in production. Every handler is idempotent: side effects write documents whose ID derives from the event key.
6. **A decision and its side effect are separate steps.** `approvals.decide` records the decision and publishes `review.decided`; the effect is registered with `@approvals.on_decided(kind)`. The tick re-publishes decided reviews whose effect has not run.
7. **Time** comes from `clock.now()`; tests freeze it. Slot times are generated on the clinic's wall clock (`SITE_TZ`) and stored as UTC; the portals display clinic time.
8. **Risk rules and recovery plans are data** (`plans` collection, with `version` and `approved_by`). Seeded plans are marked as not clinically approved.
9. **Outreach goes to an `outbox` collection** through `outreach.send()`, which always appends emergency guidance to patient-facing text. The portals read it as an inbox.
10. **The agent is tested with scripted `BaseLlm` stand-ins**, including a deliberately hostile one, so the boundary is proven without model credentials. Real-model quality is a separate, credential-gated suite (`backend/evals/`).
11. **Supply "agents" are deterministic handlers**, not model calls. A model adds nothing to a reorder rule; add one only where there is free text to write or read.
12. **Frontend sign-in is a dev user picker** backed by `POST /dev/login`, which only exists when `AUTH_MODE=dev`.

## Things learned the hard way

- HAPI FHIR reuses cached search results for about a minute, so a just-booked slot still appeared free. Searches now send `Cache-Control: no-cache`. Booking was never unsafe (it re-reads and uses `If-Match`).
- Firestore aborts contended writes, and the Python client's transaction retry gives up with a plain `ValueError`. `FirestoreDB._retry` handles both, and updates are queued behind a process-local lock to stop same-process thrash.
- Deleting a `uv` virtualenv frees almost no disk space; the cache holds the files. The owner's disk was full once already. Check `df -h` before pulling images.
- The scheduler tick does several jobs at once, so tests that count "overdue reviews" must filter by review ID or they also count supply reviews.
- A sync FastAPI dependency and the route body run in different threadpool contexts, so a contextvar set in one is not visible in the other. Actor identity is passed explicitly for that reason; the trace ID is set in async middleware, which does propagate.

## Environment facts (checked 2026-11-17)

- macOS, Python 3.13 via `uv`, Node 26, Docker running, Java 17 present.
- `gcloud` is installed with application-default credentials, but **no project is configured**. Nothing has been deployed and no cloud resource exists.
- No Gemini or Vertex API key in the environment.
- Docker images already pulled: `hapiproject/hapi:latest`, `gcr.io/google.com/cloudsdktool/google-cloud-cli:emulators`, `hashicorp/terraform:1.9`.
- Terraform is not installed locally; validate with `docker run --rm -v "$PWD":/w -w /w hashicorp/terraform:1.9 validate` from `infra/terraform` after an `init -backend=false` (delete `.terraform/` afterwards).

## Log

Newest first. One line per working session: what changed, what is next.

- 2026-12-24 (session 13, Opus): final videos. `brag-output/brag-60.mp4` (60 s: hook, reveal, booking, recovery, billing, outro). `demo/relay-hook-60s.mp4` and `relay-hook-7s.mp4` from the viral-hook-launch skill (installed in ~/.agents/skills); its Remotion project is in `viral-hook/` (README there) with `STRETCH` in `src/timeline.ts` (8.53 = 60 s, 1 = 7 s).

- 2026-12-24 (session 12, Opus): live performance run with `scripts/perf_check.py` against Render + Vercel: API p50 ~150 ms, 240 req at 8 req/s with 0 errors, burst answered 429, 20-way slot race booked once, TTFB 80-94 ms, Lighthouse mobile 94-99. Results in docs/PERFORMANCE.md and README. Not measured: cold start.

- 2026-12-23 (session 11, Opus): Render backend live; `scripts/demo_check.py` passes 18/18 against it, CORS allows the Vercel site, and the live assistant answered on real Gemini. README rewritten to present the project; PRD statuses brought up to date; billing gets its own PRD 05. Real-model eval: 52/55 (95%) on the full run, no blocking failures after the two-turn confirmation fix (booking, cancel and injection cases re-run: 11/12; open: change-08, the model treats an unknown appointment ID as the patient's real one). Booking, cancelling and rescheduling through the assistant now need the patient's own yes (or a proposal in an earlier turn), enforced in `agent._confirmed`, not just the prompt. `python -m evals.run --only <ids>` re-runs a few cases. Next: the human gates in docs/READINESS.md.

- 2026-12-29: CI starts no run for a change of only the texts, stops an older run when a newer push arrives, and no longer uses Node 20 actions. Dependabot groups its updates, so a week gives one pull request per part instead of up to five. A run takes as long as before: most of it is the FHIR server starting.
- 2026-12-23 (session 10, Opus): tested the assistant against real Gemini; the free tier gave `gemini-3.8-flash` only 20 calls a day, so the default is now `gemini-3.1-flash-lite` with an app-wide Gemini limiter (`agent.gemini_budget`). Removed unused frontend code (`Tabs`, needless exports). Launch film re-cut to 70 s with a billing scene. Next: create the Render service from `render.yaml` so the Vercel site has a backend.

- 2026-11-17 (session 2): Built the code for M1 to M5 on `build/milestones`: storage seams verified against HAPI and the Firestore emulator, OIDC, audit, tracing, episodes, supply, chat with scripted-model tests, three portals, Model Armor client, SMART auth, 55-case evaluation suite, Terraform for the full runtime, CI integration and image jobs, deploy workflow, and the readiness, security, runbook and integration docs. Next: the numbered list above, or deployment once the owner provides a project.
- 2026-12-10 (session 8, Opus): demo data (`app/demo.py`), larger seed (care teams for all 12 patients, 3 recovery plans, 8 stock items), `scripts/demo_check.py`, configurable compose ports. Verified on the in-memory store, and on the FHIR server plus Firestore emulator via compose (demo check, smoke test, 14 integration tests, restart is idempotent). 75 backend tests.
- 2026-12-13 (session 8, Opus): frontend rebuilt in Trojan Connect's style with light and dark themes; referrals, moving a visit, recovery timeline and adherence now have screens. 90-second demo video in `demo/relay/`. Checked in the browser in light, dark and phone widths.
- 2026-12-23 (session 8, Opus): simpler `.env.example`. Public demo: `PUBLIC_DEMO=true` (backend: in-memory data, demo story, demo picker; refuses real stores or OIDC) and `NEXT_PUBLIC_PUBLIC_DEMO` (frontend notices). Website on Vercel (project `relay-care-demo`, root `frontend/`), backend on Render free (`render.yaml`). Bigger demo: 30 patients, 8 clinicians, 14 stock items, 6 slots a weekday for two weeks, 10 recovery plans. Steps in [docs/DEPLOY.md](docs/DEPLOY.md). A real Google Cloud deploy is still blocked on real sign-in.
- 2026-12-23 (session 8, Opus): billing. `app/billing.py`: bills with lines, insurance and totals; the `billing.audit_bill` capability (rule-based: cancelled visit, duplicate, above list price, insurance left off) drafts a dispute as a `bill_dispute` review for ops; only an approval adds adjustments. Patient Bills page, assistant tools `list_my_bills` and `check_my_bill`, dispute card in Approvals. Demo: Alice open with errors, Kofi disputed, Beatriz reduced, Goran declined.
- 2026-12-10 (session 7, Opus): finished the backend: referral rule, pre-visit reminders, recovery timeline and adherence, chat sessions stored in the database, striped Firestore locks, document delete, audit export in Terraform, Dependabot, compose smoke test in CI (`scripts/smoke.sh`). 74 backend tests. Next: frontend for these features.
- 2026-11-24 (session 6, Opus): UI redesign, then renamed to **Relay** with a vivid dark-first palette (branch `ui/redesign`). 120-second narrated launch film rendered to `brag-output/brag.mp4` (HyperFrames project in `brag-output/composition/`, plan in `brag-plan.md`, brief, share copy). Dev servers on 8100/3100. Next: merge the PR for `ui/redesign`.
- 2026-11-17 (session 5, Opus): `WORKERS_ENABLED` / `enable_workers` flag, off by default; zero-budget summary at the top of [docs/COSTS.md](docs/COSTS.md). On branch `build/workers-flag`, not yet merged. Discussed Vercel: possible via Vercel Services, but data, scheduling and chat sessions need changes (see COSTS.md option 3). Not started; waiting on the owner.
- 2026-11-17 (session 4): token-bucket rate limits (`ratelimit.py`: user, chat, address, failed tokens), optional load balancer + Cloud Armor in `infra/terraform/edge.tf` (off by default: not free), Cloud Run concurrency setting, [docs/INTERVIEW.md](docs/INTERVIEW.md).
- 2026-11-17 (session 3): free-tier mode in Terraform (scale to zero, API-key Gemini, no paid backups, image cleanup, budget alert), verified local Docker stack, in-process dev tick, [docs/COSTS.md](docs/COSTS.md). On branch `free-tier`.
- 2026-11-17 (session 2, later): owner approved; `build/milestones` fast-forwarded into `main`.
- 2026-11-17 (session 1): M0 scaffold on `main`.
