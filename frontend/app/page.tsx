"use client";
import { useState } from "react";
import { Err, Icon } from "../components/Shell";
import { initials, signIn, useLoad } from "../lib/api";

const ROLES = [
  { role: "patient", title: "Patients", line: "Book in seconds, by tapping or by asking. Get checked on after surgery.", tag: "Assistant + recovery" },
  { role: "clinician", title: "Clinicians", line: "See only the patients who need you today, with the reason attached.", tag: "Escalations" },
  { role: "ops", title: "Operations", line: "Approve what the agents drafted. Switch any agent off in one tap.", tag: "Fleet control" },
] as const;

const PILLARS = [
  { n: "01", t: "The model proposes. Code decides.", d: "Agents understand what people want. Ordinary, tested code checks who is asking and does the work." },
  { n: "02", t: "Hard calls go to humans.", d: "Clinical risk and spending always stop at a person. The agent can ask; it can never approve." },
  { n: "03", t: "Every action, on the record.", d: "Who did what, when, and which model version did it. No patient details in the logs." },
];

export default function Landing() {
  const { data, error } = useLoad<any[]>("/dev/users");
  const [failed, setFailed] = useState("");
  const go = (sub: string) => signIn(sub).then((s) => (window.location.href = `/${s.role}`)).catch((e) => setFailed(e.message));
  return (
    <div className="landing">
      <nav>
        <span className="logo" style={{ padding: 0 }}><span className="mark"><Icon name="Logo" size={18} /></span>Hygieia</span>
        <span className="badge brand"><Icon name="Shield" size={14} /> Synthetic demo</span>
      </nav>

      <div className="label rise">Hospital operations · AI agent fleet</div>
      <h1 className="hero-title serif rise" style={{ margin: "14px 0 0" }}>Care, <em className="accent">coordinated.</em></h1>
      <p className="hero-sub rise">
        AI agents that run the busywork of a hospital (booking, post-surgery follow-ups, restocking) and hand every hard call back to a human.
      </p>

      <Err>{failed || (error && "The backend is not reachable, or it is not running in development mode.")}</Err>

      <div className="grid cols-3">
        {ROLES.map((r) => (
          <section className="card role rise" key={r.role}>
            <span className="badge ai" style={{ alignSelf: "flex-start" }}>{r.tag}</span>
            <div>
              <h2 style={{ fontSize: 22 }}>{r.title}</h2>
              <p className="muted" style={{ margin: "6px 0 0" }}>{r.line}</p>
            </div>
            <div className="label">Sign in as</div>
            <div className="people">
              {data?.filter((u) => u.role === r.role).slice(0, r.role === "patient" ? 4 : 3).map((u) => (
                <button className="person" key={u.sub} onClick={() => go(u.sub)}>
                  <span className="avatar sm">{initials(u.name)}</span>{u.name.replace(/ ?\(.*synthetic\)| Synthetic/, "")}
                </button>
              ))}
            </div>
          </section>
        ))}
      </div>

      <div className="pillars">
        {PILLARS.map((p) => (
          <div className="pillar rise" key={p.n}>
            <span className="n mono">{p.n}</span>
            <h3>{p.t}</h3>
            <p className="muted small" style={{ margin: 0 }}>{p.d}</p>
          </div>
        ))}
      </div>

      <p className="muted small" style={{ textAlign: "center" }}>
        Development sign-in with synthetic people. Production sign-in uses the hospital's identity provider.
      </p>
    </div>
  );
}
