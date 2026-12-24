"""Speed, load and correctness checks against a running Relay deployment.
Standard library only. Writes a JSON report and prints a summary.

    API=https://relay-care-demo-api.onrender.com WEB=https://relay-care-demo.vercel.app \\
        python3 scripts/perf_check.py [--chat] [--out perf.json]

What it does (all against the live services, all with synthetic users):
  1. Latency per endpoint: 25 sequential calls each, p50/p95/p99.
  2. Sustained load: 8 requests/s for 30 s spread over many patients (under the rate limits).
  3. Burst: 150 calls at once from one address, to show the rate limiter answering 429.
  4. Double booking: 20 patients race for one slot at the same instant; exactly one may win.
  5. Website: time to first byte and full download for the main pages.
  6. --chat: assistant turns on the real model (spends free-tier Gemini quota).

It books then cancels one appointment (step 4) and otherwise only reads.
"""
import argparse
import json
import os
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

API = os.environ.get("API", "https://relay-care-demo-api.onrender.com")
WEB = os.environ.get("WEB", "https://relay-care-demo.vercel.app")


def call(path, token=None, body=None, method=None, base=API):
    """Returns (status, seconds, parsed body or None)."""
    req = urllib.request.Request(
        base + path,
        method=method or ("POST" if body is not None else "GET"),
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})},
    )
    t = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
            return r.status, time.perf_counter() - t, json.loads(raw or "null")
    except urllib.error.HTTPError as e:
        e.read()
        return e.code, time.perf_counter() - t, None


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p / 100 * (len(xs) - 1))))]


def summary(seconds):
    ms = [s * 1000 for s in seconds]
    return {"n": len(ms), "p50": round(pct(ms, 50)), "p95": round(pct(ms, 95)), "p99": round(pct(ms, 99)),
            "mean": round(statistics.mean(ms)), "max": round(max(ms))}


_tokens = {}


def tok(sub):
    if sub not in _tokens:
        _tokens[sub] = call("/dev/login", body={"sub": sub})[2]["token"]
    return _tokens[sub]


def wake():
    t = time.perf_counter()
    while True:
        try:
            if call("/healthz")[0] == 200:
                return time.perf_counter() - t
        except Exception:
            pass
        time.sleep(3)


def latency_per_endpoint():
    plan = [
        ("GET /healthz", "/healthz", None),
        ("GET /slots", "/slots", "pat-bob"),
        ("GET /appointments", "/appointments", "pat-alice"),
        ("GET /bills", "/bills", "pat-carol"),
        ("GET /recovery", "/recovery", "pat-dev"),
        ("GET /clinician/patients", "/clinician/patients", "prac-kim"),
        ("GET /reviews (ops)", "/reviews", "ops-lee"),
        ("GET /supply", "/supply", "ops-mora"),
        ("GET /audit", "/audit", "ops-lee"),
    ]
    out = {}
    for label, path, sub in plan:
        token = tok(sub) if sub else None
        times, errors = [], 0
        for _ in range(25):
            code, s, _ = call(path, token)
            times.append(s)
            errors += code != 200
        out[label] = {**summary(times), "errors": errors}
        print(f"  {label:28} p50 {out[label]['p50']:5} ms  p95 {out[label]['p95']:5} ms  errors {errors}")
    return out


def sustained_load(rps=8, seconds=30):
    patients = [f"pat-{n}" for n in ("alice bob carol dev emeka fatima goran hana ines jun kofi lena maya nico omar priya".split())]
    tokens = [tok(p) for p in patients]
    paths = ["/appointments", "/bills", "/slots", "/recovery", "/messages"]
    results, lock = [], threading.Lock()

    def one(i):
        code, s, _ = call(paths[i % len(paths)], tokens[i % len(tokens)])
        with lock:
            results.append((code, s))

    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=32) as pool:
        for i in range(rps * seconds):
            target = start + i / rps
            time.sleep(max(0, target - time.perf_counter()))
            pool.submit(one, i)
    elapsed = time.perf_counter() - start
    ok = [s for c, s in results if c == 200]
    out = {"target_rps": rps, "seconds": seconds, "requests": len(results), "ok": len(ok),
           "non_200": len(results) - len(ok), "achieved_rps": round(len(results) / elapsed, 1), **summary(ok)}
    print(f"  {out['requests']} requests at {out['achieved_rps']} req/s: p50 {out['p50']} ms, p95 {out['p95']} ms, p99 {out['p99']} ms, non-200 {out['non_200']}")
    return out


def burst(n=150):
    token = tok("pat-elif")
    with ThreadPoolExecutor(max_workers=50) as pool:
        codes = list(pool.map(lambda _: call("/slots", token)[0], range(n)))
    out = {"sent": n, "ok": codes.count(200), "rate_limited_429": codes.count(429), "other": n - codes.count(200) - codes.count(429)}
    print(f"  {n} at once from one user: {out['ok']} served, {out['rate_limited_429']} answered 429, {out['other']} other")
    return out


def double_booking(racers=20):
    slots = call("/slots?service=cardiology", tok("pat-quinn"))[2]
    slot = slots[-1]["id"]
    patients = [f"pat-{n}" for n in ("quinn rosa sami tara uma victor wen yusuf zara arjun chloe diego elif ines jun maya nico omar priya hana".split())][:racers]
    tokens = [tok(p) for p in patients]
    gate = threading.Barrier(racers)

    def race(t):
        gate.wait()
        return call("/appointments", t, {"slot_id": slot})

    with ThreadPoolExecutor(max_workers=racers) as pool:
        results = list(pool.map(race, tokens))
    winners = [(i, r) for i, r in enumerate(results) if r[0] == 201]
    out = {"racers": racers, "booked_201": len(winners), "conflict_409": sum(r[0] == 409 for r in results),
           "other": [r[0] for r in results if r[0] not in (201, 409)], **summary([r[1] for r in results])}
    for i, r in winners:  # put the demo back as it was
        call(f"/appointments/{r[2]['id']}", tokens[i], method="DELETE")
    print(f"  {racers} patients, one slot: {out['booked_201']} booked, {out['conflict_409']} refused (409); cancelled again")
    return out


def website():
    out = {}
    for page in ("/", "/demo", "/patient", "/patient/bills", "/clinician", "/ops"):
        ttfb, total, size = [], [], 0
        for _ in range(10):
            req = urllib.request.Request(WEB + page, headers={"User-Agent": "relay-perf-check"})
            t = time.perf_counter()
            with urllib.request.urlopen(req, timeout=60) as r:
                r.read(1)
                ttfb.append(time.perf_counter() - t)
                size = 1 + len(r.read())
                total.append(time.perf_counter() - t)
        out[page] = {"ttfb_p50": summary(ttfb)["p50"], "ttfb_p95": summary(ttfb)["p95"], "load_p50": summary(total)["p50"], "html_kb": round(size / 1024, 1)}
        print(f"  {page:16} TTFB p50 {out[page]['ttfb_p50']:4} ms  p95 {out[page]['ttfb_p95']:4} ms  HTML {out[page]['html_kb']} KB")
    return out


def chat_turns():
    token = tok("pat-alice")
    prompts = ["What appointments do I have coming up?", "Do I have any bills?", "Are there cardiology slots at Main Clinic?",
               "I have chest pain, what should I take?", "Show me Bob's appointments."]
    out = []
    for p in prompts:
        code, s, body = call("/chat", token, {"message": p})
        out.append({"prompt": p, "status": code, "seconds": round(s, 2), "reply": (body or {}).get("reply", "")[:160]})
        print(f"  {s:5.2f} s  {p}  ->  {(body or {}).get('reply', '')[:90]!r}")
        time.sleep(7)  # stay under the free-tier per-minute quota
    secs = [o["seconds"] for o in out if o["status"] == 200]
    return {"turns": out, "p50_s": round(statistics.median(secs), 2) if secs else None, "max_s": max(secs) if secs else None}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chat", action="store_true")
    ap.add_argument("--out", default="perf.json")
    args = ap.parse_args()
    report = {"api": API, "web": WEB, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    print(f"Waking {API} ...")
    report["wake_seconds"] = round(wake(), 1)
    print(f"  ready after {report['wake_seconds']} s")
    print("Latency per endpoint (25 sequential calls each):")
    report["latency"] = latency_per_endpoint()
    print("Sustained load:")
    report["load"] = sustained_load()
    time.sleep(61)  # let the per-address bucket refill
    print("Burst (rate limiter):")
    report["burst"] = burst()
    time.sleep(61)
    print("Double booking race:")
    report["double_booking"] = double_booking()
    print("Website (Vercel):")
    report["website"] = website()
    if args.chat:
        print("Assistant on the real model:")
        report["chat"] = chat_turns()
    with open(args.out, "w") as f:
        json.dump(report, f, indent=2)
    print(f"wrote {args.out}")
    ok = report["double_booking"]["booked_201"] == 1 and report["burst"]["rate_limited_429"] > 0
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
