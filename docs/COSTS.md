# Running at no cost

Two ways to run everything without paying. Limits and prices below were read from Google's pricing pages on 2026-11-17; they change, so re-check before relying on them.

## Summary for a zero budget

Checked 2026-11-17. The safest rule: **if no payment card is attached to an account, it cannot charge you.** Google Cloud needs a card even for its free tier; Vercel's and Google AI Studio's free tiers do not.

| Where | Cost | Card needed? | What happens past the free limit |
| --- | --- | --- | --- |
| Your own machine (`docker compose up`) | $0 | No | Nothing; there is no limit |
| GitHub repository and CI | $0 | No | Public repos: unlimited CI minutes. Private repos: 2,000 minutes a month, then CI stops |
| Vercel Hobby (portal, and possibly the backend) | $0 | No | The project is paused, not billed |
| Gemini API key from Google AI Studio (the assistant) | $0 | No | Requests are refused until the limit resets |
| Google Cloud (database, FHIR store, Cloud Run) | $0 inside the allowances below | **Yes** | **You are charged** |
| Load balancer (`enable_load_balancer`) | About $18 a month | Yes | Off by default; leave it off |
| Background workers (`enable_workers` / `WORKERS_ENABLED`) | $0 inside allowances, but adds a scheduler job and steady database reads | Yes, on Google Cloud | Off by default |

Ways to show this project on a resume, cheapest and safest first:

1. **Public GitHub repo, plus a short screen recording** of `docker compose up` running. No accounts, no card, no risk. A recording is often more convincing to a reviewer than a link that may be asleep or broken.
2. **Live portal on Vercel, backend on your machine** for interviews you present yourself. No card.
3. **Fully live demo.** The backend's data needs somewhere to live that is reachable from the internet. Today that means Google Cloud, which needs a card. A no-card version would need code changes (a different free database for the data); ask if you want that.

Paid items still in the Google Cloud configuration, all off or tiny:
- **Load balancer:** off by default.
- **Alert policies:** free until 1 September 2027, then about $1 a month.
- **Container image storage:** can go a few cents over the 0.5 GB allowance.

## Background workers are off by default

Background work is the scheduled "tick":
- advancing recovery plans day by day;
- reminding patients about missed check-ins and escalating;
- re-notifying overdue reviews;
- automatic stock checks;
- replaying decisions whose effect did not run.

It is off by default everywhere, so nothing runs on a schedule and nothing accrues cost on its own.

| Setting | Where | Default |
| --- | --- | --- |
| `WORKERS_ENABLED` | Backend environment; `docker compose` | `false`: `/internal/tick` returns `{"workers_enabled": false}` and does nothing |
| `enable_workers` | Terraform | `false`: no Cloud Scheduler job, no scheduler alert |

With workers off, everything a person does still works:
- booking;
- check-ins, including immediate escalation of a bad answer;
- approving or rejecting orders;
- drafting supply orders by hand;
- chat.

What stops is anything that waits for time to pass.

To turn it on locally:

```bash
WORKERS_ENABLED=true docker compose up --build
```

On Google Cloud, set `enable_workers = true` in `terraform.tfvars`.

## Option 1: entirely on your own machine

No cloud account, no card, no limits.

```bash
docker compose up --build
```

Then open <http://localhost:3000>. This starts a real FHIR server (HAPI), the Firestore emulator, the backend and the portals, loads synthetic data, and (only when `WORKERS_ENABLED=true`) runs background work every 60 seconds. It was verified end to end on 2026-11-17: booking, double-booking rejection, background stock checks, audit and the portal all worked.

What is different from a cloud deployment: development sign-in, events handled in-process instead of through Pub/Sub, no Model Armor screening, data lost when containers are removed.

The assistant tab needs a model. Get a Gemini API key from Google AI Studio (free tier) and start with:

```bash
GOOGLE_API_KEY=your-key docker compose up --build
```

## Option 2: Google Cloud free allowances

`infra/terraform` has a `free_tier` variable, **on by default**, that keeps each resource inside a no-cost allowance.

**You still need a billing account.** Google requires one to use the free tier at all, and nothing here can cap spending: if usage passes an allowance, you are charged. Set `billing_account` so the configuration creates a budget that emails you at $0.50 and $1.00.

| Service | Used for | Free allowance | What `free_tier = true` does |
| --- | --- | --- | --- |
| Cloud Run | Backend and frontend | 2 million requests, 180,000 vCPU-seconds, 360,000 GB-seconds a month | Scales to zero, bills only while handling requests, 512 MB, at most 2 instances each |
| Firestore | Operational state, audit | 1 GiB stored; 50,000 reads, 20,000 writes, 20,000 deletes a day | Point-in-time recovery off (it is billed) |
| Cloud Healthcare API | FHIR store for scheduling | 1 GiB structured storage; first 25,000 requests a month | Nothing to change; watch the request count (below) |
| Cloud Storage | Audit export bucket | 5 GB a month in us-central1, us-east1 or us-west1 | Bucket in `var.region` (default us-central1); audit lines are small |
| Pub/Sub | Workflow events | 10 GiB of messages a month | — |
| Cloud Scheduler | Background tick | 3 jobs per billing account | None while `enable_workers` is false; otherwise one job, every 15 minutes |
| Secret Manager | Gemini API key | 6 active secret versions, 10,000 accesses a month | One secret, one version |
| Artifact Registry | Container images | 0.5 GB stored | Keeps only the newest image of each service |
| Model Armor | Screening chat input and output | 2 million tokens a month | — |
| Cloud Logging | Logs, audit lines | 50 GiB a month | — |
| Cloud Monitoring alerts | Three alert policies | No charge until 1 September 2027; after that $0.35 a month per metric referenced | Delete or accept roughly $1 a month from that date |
| Gemini API (API key) | The assistant | Free tier. Default `gemini-3.1-flash-lite` allows 15 calls a minute; full Flash models allow only 20 a day. The backend caps its own calls below that (`MODEL_CALLS_PER_MIN`, `MODEL_CALLS_PER_DAY`) | Backend uses the API key instead of Vertex AI |
| GitHub Actions | CI | 2,000 minutes a month for private repositories on the free plan | — |

### What is not free, and is therefore switched off or avoided

| Thing | Why | Consequence |
| --- | --- | --- |
| Vertex AI model calls | No free allowance | Free-tier mode uses the Gemini API with a key instead |
| Agent Engine sessions and Memory Bank | Billed | `agent_engine_id` is empty by default: chat sessions live in process memory and are lost on restart, and the assistant does not remember preferences between sessions |
| An always-warm backend | A permanently running instance is billed | Scale to zero: the first request after idle takes several seconds |
| Firestore point-in-time recovery | Billed | No point-in-time restore in free-tier mode |
| Global load balancer and Cloud Armor (`enable_load_balancer`) | A forwarding rule is billed by the hour, roughly $18 a month, plus Cloud Armor policy and rule charges | Off by default. Cloud Run still spreads load across instances itself, and the application enforces its own rate limits. You lose a single custom domain for portal and API, and a rate limit that holds across all instances |

### Where the allowances will pinch

- **FHIR requests: 25,000 a month** is the tightest limit, roughly 800 a day. A slot search is one request, a booking is three or four. Fine for a demo; a busy clinic would pass it in a day. After that it is $0.39 to $0.69 per 100,000 requests.
- **Firestore reads: 50,000 a day.** Each background tick costs a few dozen reads, so the default 15-minute schedule uses roughly 3,000 to 5,000 a day. Do not set the tick to every minute.
- **Artifact Registry: 0.5 GB.** The backend image is large because of the agent library. Two images may sit slightly over the limit; the overage is cents a month, not zero.
- **Gemini free tier rate limits** are low and vary by model. The evaluation suite makes over 100 model calls and may need to be run slowly or in parts.

## Free tier is for synthetic data only

Two reasons this configuration must never hold real patient data:

1. **On the Gemini API free tier, content is used to improve Google's products.** Anything typed into the assistant leaves your control. The paid tier and Vertex AI have different terms.
2. Backups are off, sign-in is the development picker unless you configure an identity provider, and none of the gates in [READINESS.md](READINESS.md) are met.

For a real deployment set `free_tier = false`, which restores an always-on backend, point-in-time recovery and Vertex AI.

## Deploying in free-tier mode

Follow "First deployment" in [RUNBOOK.md](RUNBOOK.md) with these differences:

1. Leave `free_tier` at its default and set `billing_account`.
2. Terraform creates an empty secret named `gemini-api-key`. The backend cannot start until it has a value, so on the first run apply the secret first, add the key, then apply the rest:
   - `terraform apply -target=google_secret_manager_secret.gemini_api_key`
   - `printf '%s' "$KEY" | gcloud secrets versions add gemini-api-key --data-file=-`
   - `terraform apply`
3. For the deploy workflow's evaluation gate, add the same key as a GitHub Actions secret named `GEMINI_API_KEY`.

None of these cloud steps has been executed; see [READINESS.md](READINESS.md).
