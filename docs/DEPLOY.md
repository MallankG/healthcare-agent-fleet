# Deploying Relay

Two ways to run it, cheapest first. Costs and limits are in [COSTS.md](COSTS.md).

## 1. On your own machine (free, no account, no card)

This is the recommended way to show the project.

1. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and start it.
2. From the repository root, create your settings file:
   ```bash
   cp .env.example .env
   ```
3. Optional: paste a free Gemini key from <https://aistudio.google.com/apikey> into `GOOGLE_API_KEY` in `.env`. Without it, everything works except the assistant's replies.
4. Start everything (the first build takes a few minutes):
   ```bash
   docker compose up --build
   ```
5. Open <http://localhost:3000> and pick a demo user.
6. Stop with Ctrl+C. Run `docker compose down` to wipe the data, and it reloads fresh next time.

If port 3000 or 8000 is taken, add `FRONTEND_PORT=3200` and `BACKEND_PORT=8200` to `.env`.

## 2. Live on Google Cloud (needs a payment card)

Google Cloud asks for a card even on its free tier, and anything past the free allowance is charged. **No step below has ever been run.** Treat each one as a draft and fix this file when reality differs.

**Blocker first:** a cloud deployment refuses the demo user picker, and the portal has no real sign-in page yet. Before deploying, one of these has to happen:
- add sign-in with an identity provider that issues tokens with a `role` claim (for example Firebase Authentication), or
- decide to allow the demo picker on a public demo with synthetic data only. This is a code change and a security decision, so make it deliberately.

Then:

1. Create a Google Cloud project, attach billing, and set a budget alert.
2. Install `gcloud` and Terraform 1.9+, then sign in: `gcloud auth login` and `gcloud auth application-default login`.
3. Create the image registry, then build and push both images:
   ```bash
   gcloud artifacts repositories create relay --repository-format=docker --location=us-central1
   ```
   Then run `docker build` and `docker push` for `backend/` and `frontend/`.
4. In `infra/terraform/`, write `terraform.tfvars` (git ignores it) with `project_id`, `billing_account`, `backend_image`, `frontend_image`, `oidc_issuer`, `oidc_audience`, `oidc_jwks_url`, `frontend_origin`, `github_repository` and `alert_email`. Leave `free_tier` and `enable_workers` at their defaults.
5. Create the Gemini key secret first, give it your key, then create everything else:
   ```bash
   terraform init
   terraform apply -target=google_secret_manager_secret.gemini_api_key
   printf '%s' "$KEY" | gcloud secrets versions add gemini-api-key --data-file=-
   terraform plan
   terraform apply
   ```
   Read the plan before you apply it.
6. Load the synthetic data once from your machine, from `backend/` with `DB_BACKEND=firestore` and `FHIR_BASE_URL` pointing at the new FHIR store:
   ```bash
   uv run python -m app.seed
   uv run python -m app.seed fhir
   ```
7. For later deploys from GitHub:
   - Add these repository variables from the Terraform outputs: `GCP_PROJECT`, `GCP_REGION`, `GCP_WIF_PROVIDER`, `GCP_DEPLOYER_SA` and `BACKEND_URL`.
   - Add the Gemini key as a repository secret named `GEMINI_API_KEY`.
   - Run the **Deploy** workflow from `main`.

To stop all charges, run `terraform destroy` in `infra/terraform/`, or shut the project down in the Cloud console.

Operating it after deployment (alerts, rollbacks, incidents) is covered in [RUNBOOK.md](RUNBOOK.md).

## Why not Vercel?

The portal would run on Vercel's free plan, but the backend needs a database and a FHIR server reachable from the internet. Today that means Google Cloud. A free, no-card backend would need a different database; see [COSTS.md](COSTS.md), option 3.
