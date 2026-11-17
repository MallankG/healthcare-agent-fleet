"use client";
import { useState } from "react";
import { Messages, Reviews } from "../../components/Shared";
import { Empty, Err, Shell } from "../../components/Shell";
import { post, useLoad, when } from "../../lib/api";

function PatientRecovery({ patientId }: { patientId: string }) {
  const { data, error } = useLoad<any>(`/clinician/patients/${patientId}/recovery`);
  return (
    <div>
      <Err>{error}</Err>
      {data?.checkins.length === 0 && <Empty>No check-ins recorded.</Empty>}
      {data?.checkins.slice(0, 10).map((c: any) => (
        <div className="row" key={c.id}>
          <div className="grow">{when(c.at)} · pain {c.answers.pain}/10 · fever {c.answers.fever ? "yes" : "no"}
            {c.answers.note && <div className="muted">Patient note: “{c.answers.note}”</div>}</div>
          {c.escalated && <span className="tag warn">Escalated</span>}
        </div>
      ))}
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
    <section className="card">
      <h2>Patients in your care</h2>
      <Err>{error || failed}</Err>
      {data?.length === 0 && <Empty>No patients are assigned to you.</Empty>}
      {data?.map((p) => {
        const active = p.episodes.find((e: any) => e.status === "active");
        return (
          <div key={p.patient_id}>
            <div className="row">
              <div className="grow"><strong>{p.patient_id}</strong>
                <div className="muted">{active ? `${active.plan_id} · check-in ${active.step} · ${active.misses} missed · next ${when(active.next_due)}` : "No active recovery plan"}</div>
              </div>
              <button className="secondary" aria-expanded={open === p.patient_id} onClick={() => setOpen(open === p.patient_id ? "" : p.patient_id)}>Check-ins</button>
              {active
                ? <button className="danger" onClick={() => confirm("Close this recovery plan?") && run(post(`/clinician/episodes/${active.id}/close`))}>Close plan</button>
                : plans.data?.map((plan) => (
                    <button key={plan.id} onClick={() => run(post("/clinician/episodes", { patient_id: p.patient_id, plan_id: plan.id }))}>Start: {plan.name}</button>
                  ))}
            </div>
            {open === p.patient_id && <PatientRecovery patientId={p.patient_id} />}
          </div>
        );
      })}
      {plans.data?.some((p) => !p.approved_by) && <p className="muted">Recovery plans in this environment are synthetic and have not been clinically approved.</p>}
    </section>
  );
}

export default function Clinician() {
  return (
    <Shell role="clinician" tabs={["Reviews", "Patients", "Messages"]}>
      {(tab) => ({ Reviews: <Reviews approveLabel="Acknowledge" rejectLabel="Dismiss" />, Patients: <Patients />, Messages: <Messages /> })[tab]}
    </Shell>
  );
}
