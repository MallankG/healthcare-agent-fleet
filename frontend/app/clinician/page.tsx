"use client";
import { useState } from "react";
import { Messages, ReviewQueue } from "../../components/Shared";
import { Empty, Err, Head, Shell, Stat } from "../../components/Shell";
import { ago, label, longDate, post, useLoad } from "../../lib/api";

function Overview({ name, go }: { name: string; go: (t: string) => void }) {
  const patients = useLoad<any[]>("/clinician/patients");
  const reviews = useLoad<any[]>("/reviews");
  const active = patients.data?.filter((p) => p.episodes.some((e: any) => e.status === "active")).length;
  const missed = patients.data?.reduce((n, p) => n + p.episodes.filter((e: any) => e.status === "active" && e.misses > 0).length, 0);
  return (
    <>
      <Head eyebrow={longDate(new Date().toISOString())} title={<>Morning, <em className="accent">{name.replace(/ ?\(.*synthetic\)/, "")}</em></>}
        sub="The agents watched every recovery plan overnight. Here's what needs a human." />
      <div className="grid cols-3">
        <Stat label="Needs your decision" value={reviews.data?.length} note={reviews.data?.length ? "Escalated by rules, not guesses" : "All clear"} tone={reviews.data?.length ? "danger" : "ok"} />
        <Stat label="Patients in your care" value={patients.data?.length} note={`${active ?? 0} on an active recovery plan`} />
        <Stat label="Missed check-ins" value={missed} note="Chased automatically before escalating" tone={missed ? "warn" : undefined} />
      </div>
      <div style={{ marginTop: 16 }}>
        <ReviewQueue approveLabel="Acknowledge" rejectLabel="Dismiss" onChange={reviews.reload} />
      </div>
      <p style={{ marginTop: 12 }}><button className="btn ghost sm" onClick={() => go("Patients")}>Open my patients</button></p>
    </>
  );
}

function PatientDetail({ patientId }: { patientId: string }) {
  const { data, error } = useLoad<any>(`/clinician/patients/${patientId}/recovery`);
  return (
    <div style={{ padding: "4px 0 8px 52px" }}>
      <Err>{error}</Err>
      {data?.checkins.length === 0 && <p className="muted small">No check-ins recorded yet.</p>}
      <div className="list">
        {data?.checkins.slice(0, 6).map((c: any) => (
          <div className="item small" key={c.id}>
            <span className="num" style={{ width: 48, color: c.answers.pain >= 8 ? "var(--danger)" : undefined }}>{c.answers.pain}/10</span>
            <div className="grow">Fever {c.answers.fever ? "yes" : "no"}{c.answers.note && <span className="muted"> · “{c.answers.note}”</span>}</div>
            <span className="muted">{ago(c.at)}</span>
            {c.escalated && <span className="badge danger">Escalated</span>}
          </div>
        ))}
      </div>
    </div>
  );
}

function Patients() {
  const { data, error, reload } = useLoad<any[]>("/clinician/patients");
  const plans = useLoad<any[]>("/plans");
  const [open, setOpen] = useState("");
  const [failed, setFailed] = useState("");
  const run = (p: Promise<unknown>) => p.then(() => (setFailed(""), reload())).catch((e) => setFailed(e.message));
  return (
    <>
      <Head eyebrow="Care team" title="My patients" sub="Only patients in your care appear here. The backend enforces it, not this screen." />
      <section className="card rise">
        <Err>{error || failed}</Err>
        {data?.length === 0 && <Empty>No patients are assigned to you.</Empty>}
        <div className="list">
          {data?.map((p) => {
            const ep = p.episodes.find((e: any) => e.status === "active");
            const pct = ep ? Math.min(100, (ep.step / 7) * 100) : 0; // ponytail: assumes the 7-check-in seeded plan
            return (
              <div key={p.patient_id}>
                <div className="item" style={{ flexWrap: "wrap" }}>
                  <span className="avatar">{p.patient_id.slice(4, 6).toUpperCase()}</span>
                  <div className="grow">
                    <strong>{label(p.patient_id.replace("pat-", ""))}</strong>
                    {ep ? (
                      <div style={{ display: "flex", alignItems: "center", gap: 10, marginTop: 6 }}>
                        <div className="bar" style={{ flex: 1, maxWidth: 220 }}><i style={{ width: `${pct}%` }} /></div>
                        <span className="muted small">{label(ep.plan_id)} · check-in {ep.step}</span>
                        {ep.misses > 0 && <span className="badge warn">{ep.misses} missed</span>}
                      </div>
                    ) : <span className="muted small">No active recovery plan</span>}
                  </div>
                  <button className="btn ghost sm" aria-expanded={open === p.patient_id} onClick={() => setOpen(open === p.patient_id ? "" : p.patient_id)}>Check-ins</button>
                  {ep
                    ? <button className="btn danger sm" onClick={() => confirm("Close this recovery plan?") && run(post(`/clinician/episodes/${ep.id}/close`))}>Close plan</button>
                    : plans.data?.map((plan) => (
                        <button key={plan.id} className="btn brand sm" onClick={() => run(post("/clinician/episodes", { patient_id: p.patient_id, plan_id: plan.id }))}>Start {plan.name}</button>
                      ))}
                </div>
                {open === p.patient_id && <PatientDetail patientId={p.patient_id} />}
              </div>
            );
          })}
        </div>
        {plans.data?.some((p) => !p.approved_by) && (
          <div className="notice" style={{ marginTop: 12 }}>Recovery plans here are synthetic and have not been clinically approved. Every plan carries a version and an approver before real use.</div>
        )}
      </section>
    </>
  );
}

export default function Clinician() {
  return (
    <Shell role="clinician" tabs={["Overview", "Patients", "Messages"]}>
      {(tab, go, s) => ({ Overview: <Overview name={s.name} go={go} />, Patients: <Patients />, Messages: <Messages /> })[tab]}
    </Shell>
  );
}
