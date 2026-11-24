"use client";
import { useState } from "react";
import { ago, label, post, useLoad, when } from "../lib/api";
import { Empty, Err, Head, Icon } from "./Shell";

export function Messages() {
  const { data, error } = useLoad<any[]>("/messages");
  return (
    <>
      <Head eyebrow="Inbox" title="Messages" sub="Confirmations, reminders and alerts sent to you by the platform." />
      <section className="card rise">
        <Err>{error}</Err>
        {data?.length === 0 && <Empty>No messages yet.</Empty>}
        <div className="list">
          {data?.map((m) => {
            const [body, ...rest] = m.body.split("\n\n");
            return (
              <div className="item" key={m.id} style={{ alignItems: "flex-start" }}>
                <span className="avatar sm"><Icon name="Messages" size={15} /></span>
                <div className="grow">
                  <div>{body}</div>
                  {rest.length > 0 && <div className="muted small" style={{ marginTop: 4 }}>{rest.join(" ")}</div>}
                </div>
                <span className="muted small">{ago(m.at)}</span>
              </div>
            );
          })}
        </div>
      </section>
    </>
  );
}

function describe(r: any) {
  if (r.kind === "purchase_order") {
    return { title: `${r.payload.quantity.toLocaleString()} × ${r.payload.item}`, sub: `Purchase order · ${r.payload.total.toLocaleString(undefined, { style: "currency", currency: "USD" })} · ${r.payload.on_hand} on hand` };
  }
  return { title: `${label(r.patient_id.replace("pat-", ""))} needs a look`, sub: r.payload.reasons.join(" · ") };
}

export function ReviewQueue({ approveLabel, rejectLabel, compact = false, onChange }: { approveLabel: string; rejectLabel: string; compact?: boolean; onChange?: () => void }) {
  const { data, error, reload } = useLoad<any[]>("/reviews");
  const [failed, setFailed] = useState("");
  const decide = (id: string, approve: boolean) =>
    post(`/reviews/${id}/decision`, { approve }).then(() => (setFailed(""), reload(), onChange?.())).catch((e) => setFailed(e.message));
  const items = compact ? data?.slice(0, 3) : data;
  return (
    <section className="card rise">
      <header>
        <h2>Waiting for you</h2>
        <span className="badge ai"><span className="dot" /> Agents asked · humans decide</span>
      </header>
      <Err>{error || failed}</Err>
      {data?.length === 0 && <Empty>Nothing is waiting. The agents will ask when something needs you.</Empty>}
      <div className="list">
        {items?.map((r) => {
          const d = describe(r);
          const clinical = r.kind === "recovery_escalation";
          return (
            <div className="item" key={r.id} style={{ alignItems: "flex-start", flexWrap: "wrap" }}>
              <span className={`avatar ${clinical ? "" : "ai"}`} style={clinical ? { background: "var(--danger-soft)", color: "var(--danger)" } : undefined}>
                <Icon name={clinical ? "Recovery" : "Supply"} />
              </span>
              <div className="grow">
                <strong>{d.title}</strong>
                <div className="muted small">{d.sub}</div>
                <div className="small" style={{ display: "flex", gap: 6, flexWrap: "wrap", marginTop: 8 }}>
                  <span className={`badge ${clinical ? "danger" : "brand"}`}>{clinical ? "Clinical escalation" : "Spend approval"}</span>
                  <span className="badge">due {when(r.due_at)}</span>
                  {r.approvals_needed > 1 && <span className="badge warn">{r.decisions.length}/{r.approvals_needed} approvers</span>}
                  {r.payload.flags?.map((f: string) => <span key={f} className="badge warn">{f}</span>)}
                </div>
                {r.payload.answers?.note && <div className="muted small" style={{ marginTop: 8 }}>Patient wrote: “{r.payload.answers.note}”</div>}
              </div>
              <div style={{ display: "flex", gap: 8 }}>
                <button className="btn danger sm" onClick={() => decide(r.id, false)}>{rejectLabel}</button>
                <button className="btn brand sm" onClick={() => decide(r.id, true)}>{approveLabel}</button>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
