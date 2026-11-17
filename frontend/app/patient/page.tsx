"use client";
import { FormEvent, useEffect, useRef, useState } from "react";
import { Messages } from "../../components/Shared";
import { Empty, Err, Shell } from "../../components/Shell";
import { api, post, useLoad, when } from "../../lib/api";

const SERVICES = ["", "cardiology", "orthopedics", "physiotherapy", "dermatology", "general-medicine"];
const LOCATIONS = ["", "Main Clinic", "North Campus", "East Pavilion"];

function Appointments() {
  const { data, error, reload } = useLoad<any[]>("/appointments");
  const [failed, setFailed] = useState("");
  const cancel = (id: string) => {
    if (!confirm("Cancel this appointment?")) return;
    api(`/appointments/${id}`, { method: "DELETE" }).then(reload).catch((e) => setFailed(e.message));
  };
  const upcoming = data?.filter((a) => a.status === "booked");
  return (
    <section className="card">
      <h2>Your appointments</h2>
      <Err>{error || failed}</Err>
      {upcoming?.length === 0 && <Empty>You have no upcoming appointments. Use “Book” to find a time.</Empty>}
      {upcoming?.map((a) => (
        <div className="row" key={a.id}>
          <div className="grow"><strong>{when(a.start)}</strong><div className="muted">{a.service} · {a.location}</div></div>
          <button className="danger" onClick={() => cancel(a.id)}>Cancel</button>
        </div>
      ))}
    </section>
  );
}

function Book() {
  const [service, setService] = useState("");
  const [location, setLocation] = useState("");
  const query = new URLSearchParams({ ...(service && { service }), ...(location && { location }) }).toString();
  const { data, error, reload } = useLoad<any[]>(`/slots?${query}`);
  const [note, setNote] = useState("");
  const [failed, setFailed] = useState("");
  const done = (text: string) => (setNote(text), setFailed(""), reload());
  const book = (slot: any) =>
    post("/appointments", { slot_id: slot.id }).then(() => done(`Booked: ${when(slot.start)}, ${slot.service} at ${slot.location}.`)).catch((e) => (setFailed(e.message), reload()));
  const wait = () => post("/waitlist", { service }).then(() => done(`You are on the ${service} waitlist. We will message you when a time opens.`)).catch((e) => setFailed(e.message));
  return (
    <section className="card">
      <h2>Book an appointment</h2>
      <form className="inline" onSubmit={(e) => e.preventDefault()}>
        <label>Service
          <select value={service} onChange={(e) => setService(e.target.value)}>{SERVICES.map((s) => <option key={s} value={s}>{s || "Any"}</option>)}</select>
        </label>
        <label>Location
          <select value={location} onChange={(e) => setLocation(e.target.value)}>{LOCATIONS.map((s) => <option key={s} value={s}>{s || "Any"}</option>)}</select>
        </label>
        {service && <button type="button" className="secondary" onClick={wait}>Join waitlist</button>}
      </form>
      {note && <p role="status"><span className="tag ok">{note}</span></p>}
      <Err>{error || failed}</Err>
      {data?.length === 0 && <Empty>No free times match. Try another location, or join the waitlist for a service.</Empty>}
      {data?.slice(0, 30).map((s) => (
        <div className="row" key={s.id}>
          <div className="grow"><strong>{when(s.start)}</strong><div className="muted">{s.service} · {s.location} · {s.practitioner}</div></div>
          <button onClick={() => book(s)}>Book</button>
        </div>
      ))}
    </section>
  );
}

function Recovery() {
  const { data, error, reload } = useLoad<any>("/recovery");
  const [pain, setPain] = useState(0);
  const [fever, setFever] = useState(false);
  const [note, setNote] = useState("");
  const [result, setResult] = useState("");
  const [failed, setFailed] = useState("");
  const active = data?.episodes.find((e: any) => e.status === "active");
  const submit = (e: FormEvent) => {
    e.preventDefault();
    post("/recovery/checkins", { pain, fever, note }).then((r) => (setResult(r.message), setFailed(""), setNote(""), reload())).catch((err) => setFailed(err.message));
  };
  return (
    <>
      <section className="card">
        <h2>Recovery check-in</h2>
        <Err>{error || failed}</Err>
        {data && !active && <Empty>You have no active recovery plan. If you are worried about your recovery, contact your care team directly.</Empty>}
        {active && (
          <form className="inline" onSubmit={submit}>
            <label>Pain right now: {pain} / 10
              <input type="range" min={0} max={10} value={pain} onChange={(e) => setPain(+e.target.value)} />
            </label>
            <label>Fever?
              <select value={fever ? "yes" : "no"} onChange={(e) => setFever(e.target.value === "yes")}><option value="no">No</option><option value="yes">Yes</option></select>
            </label>
            <label className="grow">Anything else for your care team (optional)
              <input value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} />
            </label>
            <button>Send check-in</button>
          </form>
        )}
        {result && <p role="status">{result}</p>}
      </section>
      <section className="card">
        <h2>History</h2>
        {data?.checkins.length === 0 && <Empty>No check-ins yet.</Empty>}
        {data?.checkins.map((c: any) => (
          <div className="row" key={c.id}>
            <div className="grow">{when(c.at)}<div className="muted">Pain {c.answers.pain}/10 · fever {c.answers.fever ? "yes" : "no"}</div></div>
            {c.escalated && <span className="tag warn">Sent to your care team</span>}
          </div>
        ))}
      </section>
    </>
  );
}

function Assistant() {
  const [log, setLog] = useState<{ me: boolean; text: string }[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const session = useRef<string | null>(null);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => end.current?.scrollIntoView({ block: "nearest" }), [log]);
  const send = async (e: FormEvent) => {
    e.preventDefault();
    const message = text.trim();
    if (!message || busy) return;
    setText(""); setBusy(true);
    setLog((l) => [...l, { me: true, text: message }]);
    try {
      const r = await post("/chat", { message, session_id: session.current });
      session.current = r.session_id;
      setLog((l) => [...l, { me: false, text: r.reply }]);
    } catch (err: any) {
      setLog((l) => [...l, { me: false, text: `The assistant is unavailable (${err.message}). You can still use the Book and Appointments tabs.` }]);
    } finally { setBusy(false); }
  };
  return (
    <section className="card">
      <h2>Assistant</h2>
      <p className="muted">Helps with appointments only. It cannot give medical advice. In an emergency, call your local emergency number.</p>
      <div className="chat" aria-live="polite">
        {log.map((m, i) => <div key={i} className={`bubble ${m.me ? "me" : ""}`}>{m.text}</div>)}
        {busy && <div className="bubble muted">…</div>}
        <div ref={end} />
      </div>
      <form className="inline" onSubmit={send} style={{ marginTop: 12 }}>
        <label className="grow">Message
          <input value={text} maxLength={2000} onChange={(e) => setText(e.target.value)} placeholder="e.g. Find me a cardiology appointment next week" />
        </label>
        <button disabled={busy}>Send</button>
      </form>
    </section>
  );
}

export default function Patient() {
  return (
    <Shell role="patient" tabs={["Appointments", "Book", "Recovery", "Messages", "Assistant"]}>
      {(tab) => ({ Appointments: <Appointments />, Book: <Book />, Recovery: <Recovery />, Messages: <Messages />, Assistant: <Assistant /> })[tab]}
    </Shell>
  );
}
