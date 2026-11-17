"use client";
import { useState } from "react";
import { Messages, Reviews } from "../../components/Shared";
import { Empty, Err, Shell } from "../../components/Shell";
import { post, useLoad, when } from "../../lib/api";

function Supply() {
  const { data, error, reload } = useLoad<any>("/supply");
  const [failed, setFailed] = useState("");
  const run = (p: Promise<unknown>) => p.then(() => (setFailed(""), reload())).catch((e) => setFailed(e.message));
  return (
    <>
      <section className="card">
        <h2>Stock</h2>
        <Err>{error || failed}</Err>
        {data?.stock.map((s: any) => {
          const low = s.on_hand + s.on_order < s.reorder_point;
          return (
            <div className="row" key={s.id}>
              <div className="grow"><strong>{s.id}</strong>
                <div className="muted">{s.on_hand} on hand · {s.on_order} on order · reorder below {s.reorder_point}</div></div>
              {low && <span className="tag warn">Low</span>}
              <button className="secondary" disabled={!low} onClick={() => run(post("/supply/replenishment", { item: s.id }))}>Draft order</button>
            </div>
          );
        })}
        <p className="muted">Drafting an order sends nothing to the supplier. It goes to Reviews, and someone other than you must approve it.</p>
      </section>
      <section className="card">
        <h2>Purchase orders</h2>
        {data?.purchase_orders.length === 0 && <Empty>No purchase orders yet.</Empty>}
        {data?.purchase_orders.map((p: any) => (
          <div className="row" key={p.id}>
            <div className="grow"><strong>{p.quantity} × {p.item}</strong> · {p.total.toFixed(2)}
              <div className="muted">{p.id} · lead time {p.lead_days} days{p.confirmation && ` · ${p.confirmation}`}</div>
              <div className="muted">Supplier note (untrusted text): “{p.supplier_note}”</div></div>
            <span className={`tag ${p.status === "draft" ? "warn" : "ok"}`}>{p.status}</span>
            {p.status === "transmitted" && <button onClick={() => run(post("/supply/receipts", { po_id: p.id }))}>Mark received</button>}
          </div>
        ))}
      </section>
    </>
  );
}

function Fleet() {
  const { data, error, reload } = useLoad<any[]>("/fleet");
  const [failed, setFailed] = useState("");
  const toggle = (name: string, enabled: boolean) => {
    if (!enabled && !confirm(`Switch off ${name}? Workflows that need it will stop until it is switched back on.`)) return;
    post("/fleet/flags", { name, enabled }).then(reload).catch((e) => setFailed(e.message));
  };
  const Switch = ({ name, on }: { name: string; on: boolean }) => (
    <button className={on ? "secondary" : "danger"} aria-pressed={on} onClick={() => toggle(name, !on)}>{on ? "On" : "Off"}</button>
  );
  return (
    <section className="card">
      <h2>Agent fleet</h2>
      <Err>{error || failed}</Err>
      {data?.map((a) => (
        <div key={a.agent}>
          <div className="row"><div className="grow"><strong>{a.agent}</strong> <span className="muted">agent</span></div><Switch name={`agent:${a.agent}`} on={a.enabled} /></div>
          {a.capabilities.map((c: any) => (
            <div className="row" key={c.name} style={{ paddingLeft: 20 }}><div className="grow">{c.name}</div><Switch name={c.name} on={c.enabled} /></div>
          ))}
        </div>
      ))}
    </section>
  );
}

function Audit() {
  const { data, error } = useLoad<any[]>("/audit?limit=200");
  return (
    <section className="card">
      <h2>Audit log</h2>
      <Err>{error}</Err>
      <div className="scroll">
        <table>
          <thead><tr><th>When</th><th>Actor</th><th>Action</th><th>Resource</th><th>Version</th></tr></thead>
          <tbody>
            {data?.map((e) => (
              <tr key={e.id}><td>{when(e.at)}</td><td>{e.actor}</td><td>{e.action}{!e.ok && " (failed)"}</td><td>{e.resource}</td><td>{e.version ?? ""}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export default function Ops() {
  return (
    <Shell role="ops" tabs={["Reviews", "Supply", "Fleet", "Audit", "Messages"]}>
      {(tab) => ({ Reviews: <Reviews approveLabel="Approve" rejectLabel="Reject" />, Supply: <Supply />, Fleet: <Fleet />, Audit: <Audit />, Messages: <Messages /> })[tab]}
    </Shell>
  );
}
