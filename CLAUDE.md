# Hygieia (healthcare-agent-fleet)

**Read [HANDOFF.md](HANDOFF.md) first.** It holds the current state, the plan for
every remaining milestone, design decisions already made, and what is blocked
on a human. Update it in the same commit as any work you do.

<!-- gstack:verify: make check -->

## Rules for this repo

- Synthetic data only. Never add real patient data, real credentials or a real hospital's name.
- Identity comes from the verified token. No route, tool or handler accepts a patient ID from a body, a tool argument or model output.
- Agents never decide clinical or financial outcomes: they request a review (`approvals.request_review`).
- Every handler reachable from an event must be idempotent (deterministic document IDs, create-if-absent).
- No patient-identifying or clinical content in logs.
- Mark a deliberate shortcut with a `ponytail:` comment naming the limit and the upgrade path.
- Background workers stay off by default (`WORKERS_ENABLED=false`, `enable_workers = false`).
- Everything must run on free tiers: `free_tier = true` stays the Terraform default and `docker compose up` must keep working (see docs/COSTS.md).
- Run `make check` before every commit. Work on a branch, not `main`.
