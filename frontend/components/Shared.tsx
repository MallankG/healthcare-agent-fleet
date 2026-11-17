"use client";
import { useState } from "react";
import { post, useLoad, when } from "../lib/api";
import { Empty, Err } from "./Shell";

export function Messages() {
  const { data, error } = useLoad<any[]>("/messages");
  return (
    <section className="card">
      <h2>Messages</h2>
      <Err>{error}</Err>
      {data?.length === 0 && <Empty>No messages.</Empty>}
      {data?.map((m) => (
        <div className="row" key={m.id}>
          <div className="grow"><pre className="msg">{m.body}</pre><span className="muted">{when(m.at)}</span></div>
        </div>
      ))}
    </section>
  );
}

const describe = (r: any) =>
  r.kind === "purchase_order"
    ? `Purchase order: ${r.payload.quantity} × ${r.payload.item}, total ${r.payload.total.toFixed(2)} (on hand: ${r.payload.on_hand})`
    : `Recovery escalation for ${r.patient_id}: ${r.payload.reasons.join(", ")}`;

export function Reviews({ approveLabel, rejectLabel }: { approveLabel: string; rejectLabel: string }) {
  const { data, error, reload } = useLoad<any[]>("/reviews");
  const [failed, setFailed] = useState("");
  const decide = (id: string, approve: boolean) =>
    post(`/reviews/${id}/decision`, { approve }).then(() => (setFailed(""), reload())).catch((e) => setFailed(e.message));
  return (
    <section className="card">
      <h2>Waiting for your decision</h2>
      <Err>{error || failed}</Err>
      {data?.length === 0 && <Empty>Nothing is waiting.</Empty>}
      {data?.map((r) => (
        <div className="row" key={r.id}>
          <div className="grow">
            <div>{describe(r)}</div>
            <span className="muted">
              Requested by {r.requested_by} · {when(r.created_at)} · due {when(r.due_at)}
              {r.approvals_needed > 1 && ` · needs ${r.approvals_needed} approvers (${r.decisions.length} so far)`}
            </span>
            {r.payload.flags?.map((f: string) => <div key={f}><span className="tag warn">{f}</span></div>)}
            {r.payload.answers && (
              <div className="muted">Pain {r.payload.answers.pain}/10 · fever {r.payload.answers.fever ? "yes" : "no"}
                {r.payload.answers.note && <> · patient note: “{r.payload.answers.note}”</>}</div>
            )}
          </div>
          <button onClick={() => decide(r.id, true)}>{approveLabel}</button>
          <button className="danger" onClick={() => decide(r.id, false)}>{rejectLabel}</button>
        </div>
      ))}
    </section>
  );
}
