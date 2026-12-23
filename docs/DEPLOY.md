# Deploying Relay

Three ways to run it, cheapest first. Costs and limits are in [COSTS.md](COSTS.md).

## 1. On your own machine (free, no account, no card)

Best for working on it.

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

## 2. Public demo: Vercel + Render (free, no card)

Anyone can open the site, pick a made-up person and use it. No real sign-in.

- **Website:** Vercel project `relay-care-demo`, built from `frontend/`. It deploys itself on every push to `main`.
- **Backend:** Render free web service `relay-care-demo-api`, defined in [render.yaml](../render.yaml).
- **One switch:** `PUBLIC_DEMO=true` on the backend. It keeps everything in memory, loads the demo story at startup, uses the demo picker, and refuses to start if anything points at a real database or real sign-in.
- **What to expect:** the backend sleeps after 15 idle minutes, and the first visit after that waits about a minute (the picker shows a "waking up" note). Each wake-up starts from a fresh demo, so changes visitors make don't last.

### Set up the backend (once)

1. Sign up at <https://render.com> with GitHub. No card is needed.
2. Click **New → Blueprint**, pick this repository, and confirm. Render reads `render.yaml` and creates `relay-care-demo-api`.
3. When asked for `GOOGLE_API_KEY`, paste a free key from <https://aistudio.google.com/apikey>, or leave it empty (the assistant then says it is unavailable).
4. Wait for the first deploy (a few minutes). Check that `https://relay-care-demo-api.onrender.com/healthz` answers.

If Render gives the service a different address, update `NEXT_PUBLIC_API_URL` in the Vercel project's settings and redeploy the website.

### Set up the website (once)

Already done for this project. To redo it on another account:

1. On <https://vercel.com>, choose **Add New → Project**, import the repository, and set the root directory to `frontend`.
2. Add two environment variables:
   - `NEXT_PUBLIC_API_URL` = the Render address
   - `NEXT_PUBLIC_PUBLIC_DEMO` = `true`
3. Under Deployment Protection, protect previews only, so the main site is public.
4. If the site's address differs from the ones in `render.yaml`, add it to `CORS_ORIGINS` there, so the backend accepts calls from it.

### Keep it free

- Leave both projects on their free plans, with no card attached. At the limit, they pause instead of charging you.
- Render gives 750 free hours a month, which is enough for one always-available service.

## 3. A real deployment on Google Cloud (needs a payment card)

Google Cloud asks for a card even on its free tier, and anything past the free allowance is charged. **No step below has ever been run.** Treat each one as a draft and fix this file when reality differs.

This is for real use, not the public demo. **Blocker first:** it refuses the demo picker, and the portal has no real sign-in page yet. Add sign-in with an identity provider that issues tokens with a `role` claim (for example Firebase Authentication) before using it.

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

## Not free

The load balancer (`enable_load_balancer`) and anything on Google Cloud beyond its allowances cost money. See [COSTS.md](COSTS.md).
