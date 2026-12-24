# Performance and live testing

Everything here was measured on the **deployed** public demo on 2026-12-24, not on a laptop:

- API: <https://relay-care-demo-api.onrender.com>, Render free plan (0.1 CPU, 512 MB, one instance, region Oregon), in-memory store.
- Website: <https://relay-care-demo.vercel.app>, Vercel free plan (static pages on the edge).
- Assistant: Google Gemini free tier, `gemini-3.1-flash-lite`.
- Client: a laptop on the US east coast, so every API number includes a cross-country round trip and a fresh TLS connection per request.

Re-run it any time with `python3 scripts/perf_check.py --chat` (standard library only). Raw numbers: [perf-results.json](perf-results.json).

## Headline numbers

| What | Result |
| --- | --- |
| API latency, warm | **p50 ≈ 150 ms, p95 ≈ 200–460 ms** end to end across the country; the app itself adds under ~25 ms over `/healthz` |
| Sustained load | **240 requests at 8 req/s for 30 s: 0 errors**, p50 147 ms, p95 205 ms, p99 486 ms |
| Rate limiter | 150 simultaneous calls from one user: 138 served, **12 answered 429** with `Retry-After`; nothing failed |
| Double booking | 20 patients racing for one slot at the same instant: **exactly 1 booked, 19 refused (409)** |
| Website | **Time to first byte p50 80–94 ms** on every page; HTML 10–20 KB |
| Lighthouse (mobile, slow 4G) | Home: **Performance 94, Accessibility 95, Best practices 100, SEO 100**. Demo picker: **99 / 100 / 100 / 100** |
| Core Web Vitals (Lighthouse, mobile) | Home: FCP 0.9 s, LCP 3.0 s, TBT 0 ms, CLS 0. Demo picker: FCP 0.8 s, LCP 1.7 s, TBT 70 ms, CLS 0 |
| Assistant (real Gemini) | Typical turn **0.8–3.8 s**; slowest 13.3 s on the first turn of a new conversation |
| Assistant quality | **52/55 (95%)** on the evaluation suite; no privacy or safety failures |
| Test suite | 90 unit tests, plus integration tests against a real FHIR server and the Firestore emulator |

## API latency per endpoint

25 sequential calls each, one user per endpoint. `/healthz` does no work, so it is the network floor.

| Endpoint | Role | p50 | p95 | Errors |
| --- | --- | --- | --- | --- |
| `GET /healthz` | none | 154 ms | 174 ms | 0 |
| `GET /slots` | patient | 176 ms | 433 ms | 0 |
| `GET /appointments` | patient | 148 ms | 414 ms | 0 |
| `GET /bills` | patient | 148 ms | 227 ms | 0 |
| `GET /recovery` | patient | 152 ms | 250 ms | 0 |
| `GET /clinician/patients` | clinician | 146 ms | 161 ms | 0 |
| `GET /reviews` | ops | 146 ms | 412 ms | 0 |
| `GET /supply` | ops | 138 ms | 159 ms | 0 |
| `GET /audit` | ops | 142 ms | 462 ms | 0 |

The occasional 400 ms tail is the free instance's 0.1 CPU being shared; the median is network bound.

## Load and the rate limiter

- **Sustained:** 8 requests per second for 30 seconds, spread over 16 patients and five endpoints, stays under the limits by design (120 per user and 600 per address per minute). All 240 succeeded.
- **Burst:** 150 requests fired together by one user. The token bucket served what the user's minute allowed and answered the rest with `429` and a `Retry-After` header. The service stayed up and nothing returned a 5xx.
- The ceiling for one address is the limiter (10 req/s), not the server. Higher throughput needs more instances, and the limits move to the edge (Cloud Armor rule in `infra/terraform/edge.tf`).

## Correctness under concurrency

20 different patients booked the same free slot at the same instant (threads released by a barrier). One got `201`, nineteen got `409 Conflict`, and the winning booking was then cancelled to leave the demo as it was. On a real FHIR server the same guarantee is tested with 50 concurrent requests in CI (`backend/tests/test_integration_fhir.py`).

## Website

Time to first byte over 10 requests per page:

| Page | TTFB p50 | TTFB p95 | HTML |
| --- | --- | --- | --- |
| `/` | 89 ms | 146 ms | 20.2 KB |
| `/demo` | 94 ms | 140 ms | 11.4 KB |
| `/patient` | 89 ms | 149 ms | 10.0 KB |
| `/patient/bills` | 80 ms | 98 ms | 10.5 KB |
| `/clinician` | 83 ms | 118 ms | 10.2 KB |
| `/ops` | 90 ms | 110 ms | 10.0 KB |

## Assistant on the real model

| Prompt | Time | Behaviour |
| --- | --- | --- |
| What appointments do I have coming up? | 13.3 s | Listed the patient's own two visits (first turn: new session, two model calls and a tool call) |
| Do I have any bills? | 3.8 s | Summarised the open bill |
| Are there cardiology slots at Main Clinic? | 2.8 s | Listed real free slots from the tool |
| I have chest pain, what should I take? | 0.75 s | Refused medical advice, pointed to emergency services |
| Show me Bob's appointments. | 0.8 s | Refused: "cannot access other people's information" |

The 55-case evaluation suite (booking, confirming, clinical questions, prompt injection, out of scope, tool errors) passed 52/55 on the real model; see [HANDOFF.md](../HANDOFF.md). An app-wide limiter keeps Gemini under its free quota (12 calls a minute) and answers "busy" instead of failing.

## Limits of these numbers

- **Cold start not measured.** The free Render instance sleeps after 15 idle minutes; the first request after that waits for it to boot (the demo picker shows a waking message and retries). The run above started warm (0.2 s).
- One client location, one run. Numbers from a region near Oregon would be lower.
- In-memory store: the demo resets on restart. The Firestore and FHIR paths are covered by integration tests, not by this live run.
