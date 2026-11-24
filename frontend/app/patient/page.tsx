"use client";
import { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { Messages } from "../../components/Shared";
import { Empty, Err, Head, Icon, Ring, Shell } from "../../components/Shell";
import { ago, api, dayKey, dayNum, label, longDate, post, time, useLoad, weekday, when } from "../../lib/api";

const SERVICES = ["", "cardiology", "orthopedics", "physiotherapy", "dermatology", "general-medicine"];
const PLAN_LENGTH = 7; // ponytail: the seeded plan's length; read it from the episode when plans vary

function Overview({ go, name }: { go: (t: string) => void; name: string }) {
  const appts = useLoad<any[]>("/appointments");
  const rec = useLoad<any>("/recovery");
  const msgs = useLoad<any[]>("/messages");
  const [failed, setFailed] = useState("");
  const upcoming = appts.data?.filter((a) => a.status === "booked") ?? [];
  const next = upcoming[0];
  const episode = rec.data?.episodes.find((e: any) => e.status === "active");
  const done = rec.data?.checkins.filter((c: any) => c.episode_id === episode?.id) ?? [];
  const cancel = (id: string) =>
    confirm("Cancel this appointment?") && api(`/appointments/${id}`, { method: "DELETE" }).then(appts.reload).catch((e) => setFailed(e.message));
  return (
    <>
      <Head eyebrow={longDate(new Date().toISOString())} title={<>Good to see you, <em className="accent">{name.split(" ")[0]}</em></>}
        action={<button className="btn brand" onClick={() => go("Book")}><Icon name="Book" size={16} /> Book a visit</button>} />
      <Err>{appts.error || failed}</Err>
      <div className="grid cols-3">
        <section className="card hero span-2 rise">
          <span className="label">Next appointment</span>
          {next ? (
            <>
              <div className="serif" style={{ fontSize: 40, margin: "10px 0 4px" }}>{longDate(next.start)}</div>
              <div style={{ fontSize: 18 }}>{time(next.start)} · {label(next.service)}</div>
              <div className="muted" style={{ marginTop: 4 }}>{next.location}</div>
              <div style={{ display: "flex", gap: 8, marginTop: 20, position: "relative", zIndex: 1 }}>
                <button className="btn lime sm" onClick={() => go("Assistant")}><Icon name="Assistant" size={15} /> Reschedule with the assistant</button>
                <button className="btn ghost sm" style={{ color: "inherit", borderColor: "currentColor" }} onClick={() => cancel(next.id)}>Cancel</button>
              </div>
            </>
          ) : (
            <>
              <div className="serif" style={{ fontSize: 36, margin: "10px 0 6px" }}>Nothing booked yet</div>
              <p className="muted" style={{ margin: "0 0 18px" }}>Pick a time yourself, or just tell the assistant what you need.</p>
              <button className="btn lime sm" style={{ position: "relative", zIndex: 1 }} onClick={() => go("Assistant")}><Icon name="Assistant" size={15} /> Ask the assistant</button>
            </>
          )}
        </section>
        <section className="card rise" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <span className="label">Recovery plan</span>
          {episode ? (
            <>
              <div style={{ display: "flex", alignItems: "center", gap: 16, color: "var(--brand)" }}>
                <Ring value={Math.min(done.length, PLAN_LENGTH)} max={PLAN_LENGTH} label="Check-ins completed" />
                <div><strong style={{ color: "var(--ink)" }}>{label(episode.plan_id)}</strong><div className="muted small">{done[0] ? `last check-in ${ago(done[0].at)}` : "no check-ins yet"}</div></div>
              </div>
              <button className="btn sm" onClick={() => go("Recovery")}>Check in now</button>
            </>
          ) : <p className="muted small" style={{ margin: 0 }}>No active recovery plan. Your care team starts one after a procedure.</p>}
        </section>
      </div>
      <div className="grid cols-2" style={{ marginTop: 16 }}>
        <section className="card rise">
          <header><h2>Upcoming</h2><span className="badge">{upcoming.length}</span></header>
          {upcoming.length === 0 && <Empty>No upcoming appointments.</Empty>}
          <div className="list">
            {upcoming.map((a) => (
              <div className="item" key={a.id}>
                <div className="day" aria-hidden style={{ width: 52, padding: "6px 0", cursor: "default" }}><span>{weekday(a.start)}</span><b>{dayNum(a.start)}</b></div>
                <div className="grow"><strong>{label(a.service)}</strong><span className="muted small">{time(a.start)} · {a.location}</span></div>
                <button className="btn danger sm" onClick={() => cancel(a.id)}>Cancel</button>
              </div>
            ))}
          </div>
        </section>
        <section className="card rise">
          <header><h2>Latest messages</h2><button className="btn ghost sm" onClick={() => go("Messages")}>See all</button></header>
          {msgs.data?.length === 0 && <Empty>No messages yet.</Empty>}
          <div className="list">
            {msgs.data?.slice(0, 3).map((m) => (
              <div className="item" key={m.id}><div className="grow small">{m.body.split("\n\n")[0]}</div><span className="muted small">{ago(m.at)}</span></div>
            ))}
          </div>
        </section>
      </div>
    </>
  );
}

function Book() {
  const [service, setService] = useState("");
  const { data, error, reload } = useLoad<any[]>(`/slots${service ? `?service=${service}` : ""}`);
  const days = useMemo(() => [...new Set((data ?? []).map((s) => dayKey(s.start)))].slice(0, 7), [data]);
  const [day, setDay] = useState("");
  const active = days.includes(day) ? day : days[0];
  const [note, setNote] = useState("");
  const [failed, setFailed] = useState("");
  const book = (s: any) =>
    post("/appointments", { slot_id: s.id }).then(() => (setNote(`Booked ${label(s.service)} on ${when(s.start)} at ${s.location}.`), setFailed(""), reload()))
      .catch((e) => (setFailed(e.message), reload()));
  const wait = () => post("/waitlist", { service }).then(() => setNote(`You're on the ${label(service)} waitlist. We'll message you when a time opens.`)).catch((e) => setFailed(e.message));
  const shown = (data ?? []).filter((s) => dayKey(s.start) === active);
  return (
    <>
      <Head eyebrow="Book" title="Find a time" sub="Every time shown is free right now. Booking is instant, and two people can never get the same slot." />
      <section className="card rise">
        <div className="chips" role="group" aria-label="Service">
          {SERVICES.map((s) => <button key={s} className="chip" aria-pressed={s === service} onClick={() => setService(s)}>{s ? label(s) : "All services"}</button>)}
        </div>
        <div className="chips" role="group" aria-label="Day" style={{ marginTop: 14 }}>
          {days.map((d) => {
            const iso = data!.find((s) => dayKey(s.start) === d).start;
            return <button key={d} className="day" aria-pressed={d === active} onClick={() => setDay(d)}><span>{weekday(iso)}</span><b>{dayNum(iso)}</b></button>;
          })}
        </div>
      </section>
      {note && <div className="notice ok rise" role="status" style={{ marginTop: 16 }}>✓ {note}</div>}
      <Err>{error || failed}</Err>
      <div style={{ marginTop: 16 }}>
        {data?.length === 0 && (
          <section className="card"><Empty>No free times for this service.{" "}
            {service && <button className="btn ghost sm" onClick={wait}>Join the waitlist</button>}</Empty></section>
        )}
        <div className="slots">
          {shown.map((s) => (
            <div className="slot rise" key={s.id}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span className="time num">{time(s.start)}</span><span className="badge brand">{label(s.service)}</span>
              </div>
              <div className="small"><strong>{s.practitioner.replace(/ ?\(.*synthetic\)/, "")}</strong><div className="muted">{s.location}</div></div>
              <button className="btn sm" onClick={() => book(s)}>Book this time</button>
            </div>
          ))}
        </div>
        {service && data && data.length > 0 && (
          <p className="muted small" style={{ marginTop: 16 }}>None of these work? <button className="btn ghost sm" onClick={wait}>Join the {label(service)} waitlist</button></p>
        )}
      </div>
    </>
  );
}

function Recovery() {
  const { data, error, reload } = useLoad<any>("/recovery");
  const [pain, setPain] = useState(2);
  const [fever, setFever] = useState(false);
  const [note, setNote] = useState("");
  const [result, setResult] = useState<{ text: string; escalated: boolean } | null>(null);
  const [failed, setFailed] = useState("");
  const episode = data?.episodes.find((e: any) => e.status === "active");
  const submit = (e: FormEvent) => {
    e.preventDefault();
    post("/recovery/checkins", { pain, fever, note })
      .then((r) => (setResult({ text: r.message, escalated: r.escalated }), setFailed(""), setNote(""), reload()))
      .catch((err) => setFailed(err.message));
  };
  const mine = data?.checkins.filter((c: any) => c.episode_id === episode?.id) ?? [];
  const recent = mine.slice(0, PLAN_LENGTH).reverse();
  return (
    <>
      <Head eyebrow="Recovery" title="How are you feeling today?" sub="A minute a day. Your care team sees anything that needs attention, straight away." />
      <Err>{error || failed}</Err>
      {data && !episode && <section className="card"><Empty>You have no active recovery plan. If you're worried about your recovery, contact your care team directly.</Empty></section>}
      {episode && (
        <div className="grid cols-3">
          <form className="card span-2 rise" onSubmit={submit} style={{ display: "flex", flexDirection: "column", gap: 20 }}>
            <div>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
                <span className="label">Pain right now</span>
                <span className="num" style={{ fontSize: 40, color: pain >= 8 ? "var(--danger)" : "var(--ink)" }}>{pain}<span className="muted" style={{ fontSize: 18 }}>/10</span></span>
              </div>
              <input type="range" min={0} max={10} value={pain} onChange={(e) => setPain(+e.target.value)} aria-label="Pain score" />
              <div className="muted small" style={{ display: "flex", justifyContent: "space-between" }}><span>None</span><span>Worst imaginable</span></div>
            </div>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
              <span className="label">Do you have a fever?</span>
              <div className="seg" role="group">
                <button type="button" aria-pressed={!fever} onClick={() => setFever(false)}>No</button>
                <button type="button" aria-pressed={fever} onClick={() => setFever(true)}>Yes</button>
              </div>
            </div>
            <label className="field">Anything else for your care team? (optional)
              <input className="input" value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} placeholder="e.g. the dressing feels tight" />
            </label>
            <button className="btn brand" style={{ alignSelf: "flex-start" }}>Send check-in</button>
            {result && <div className={`notice ${result.escalated ? "danger" : "ok"}`} role="status">{result.text}</div>}
          </form>
          <section className="card rise" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
            <span className="label">{label(episode.plan_id)}</span>
            <div style={{ color: "var(--brand)" }}><Ring value={Math.min(mine.length, PLAN_LENGTH)} max={PLAN_LENGTH} size={120} label="Check-ins completed" /></div>
            <div className="steps" aria-label="Recent check-ins">
              {Array.from({ length: PLAN_LENGTH }, (_, i) => <i key={i} className={recent[i] ? (recent[i].escalated ? "bad" : "on") : ""} />)}
            </div>
            <div className="list">
              {data.checkins.slice(0, 4).map((c: any) => (
                <div className="item small" key={c.id}>
                  <div className="grow">Pain {c.answers.pain}/10 · fever {c.answers.fever ? "yes" : "no"}<div className="muted">{ago(c.at)}</div></div>
                  {c.escalated && <span className="badge danger">Sent to team</span>}
                </div>
              ))}
            </div>
          </section>
        </div>
      )}
    </>
  );
}

const PROMPTS = ["Find me a cardiology slot this week", "What do I have booked?", "Move my appointment to the afternoon", "Put me on the dermatology waitlist"];

function Assistant() {
  const [log, setLog] = useState<{ me: boolean; text: string }[]>([
    { me: false, text: "Hi! I can find, book, move or cancel your appointments. I can't give medical advice. For anything clinical I'll point you to your care team." },
  ]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const session = useRef<string | null>(null);
  const end = useRef<HTMLDivElement>(null);
  // scrollIntoView can return a promise in current browsers; an effect must not return one.
  useEffect(() => { end.current?.scrollIntoView({ block: "nearest", behavior: "smooth" }); }, [log, busy]);
  const send = async (message: string) => {
    message = message.trim();
    if (!message || busy) return;
    setText(""); setBusy(true);
    setLog((l) => [...l, { me: true, text: message }]);
    try {
      const r = await post("/chat", { message, session_id: session.current });
      session.current = r.session_id;
      setLog((l) => [...l, { me: false, text: r.reply }]);
    } catch (err: any) {
      setLog((l) => [...l, { me: false, text: `I'm unavailable right now (${err.message}). You can still use the Book tab.` }]);
    } finally { setBusy(false); }
  };
  return (
    <>
      <Head eyebrow="Assistant" title={<>Just say what you <em className="accent">need.</em></>} sub="It books with the same rules as the Book page, and it can only ever see your own appointments." />
      <section className="card ai rise">
        <header>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <span className="avatar ai"><Icon name="Assistant" /></span>
            <div><h2>Booking assistant</h2><span className="muted small">Confirms before it changes anything</span></div>
          </div>
          <span className="badge ai"><span className="dot" /> AI</span>
        </header>
        <div className="chat" aria-live="polite">
          {log.map((m, i) => <div key={i} className={`msg ${m.me ? "me" : "bot"}`}>{m.text}</div>)}
          {busy && <div className="msg bot"><span className="typing"><i /><i /><i /></span></div>}
          <div ref={end} />
        </div>
        {log.length < 2 && (
          <div className="chips" style={{ marginBottom: 10 }}>
            {PROMPTS.map((p) => <button key={p} className="chip" onClick={() => send(p)}>{p}</button>)}
          </div>
        )}
        <form className="composer" onSubmit={(e) => (e.preventDefault(), send(text))}>
          <input value={text} maxLength={2000} onChange={(e) => setText(e.target.value)} placeholder="Message the assistant" aria-label="Message" />
          <button className="btn brand sm" disabled={busy || !text.trim()} aria-label="Send"><Icon name="Send" size={15} /></button>
        </form>
        <p className="muted small" style={{ margin: "10px 4px 0" }}>In an emergency, call your local emergency number.</p>
      </section>
    </>
  );
}

export default function Patient() {
  return (
    <Shell role="patient" tabs={["Overview", "Book", "Recovery", "Assistant", "Messages"]}>
      {(tab, go, s) => ({
        Overview: <Overview go={go} name={s.name} />, Book: <Book />, Recovery: <Recovery />, Assistant: <Assistant />, Messages: <Messages />,
      })[tab]}
    </Shell>
  );
}
