"use client";
import { useState } from "react";
import { Messages, ReviewQueue } from "../../components/Shared";
import { Empty, Err, Head, Icon, Shell, Stat } from "../../components/Shell";
import { ago, label, longDate, post, useLoad } from "../../lib/api";

const money = (n: number) => n.toLocaleString(undefined, { style: "currency", currency: "USD" });
const low = (s: any) => s.on_hand + s.on_order < s.reorder_point;

function Overview({ go }: { go: (t: string) => void }) {
  const supply = useLoad<any>("/supply");
  const fleet = useLoad<any[]>("/fleet");
  const reviews = useLoad<any[]>("/reviews");
  const lowCount = supply.data?.stock.filter(low).length;
  const caps = fleet.data?.flatMap((a) => a.capabilities.map((c: any) => a.enabled && c.enabled));
  const inFlight = supply.data?.purchase_orders.filter((p: any) => ["authorized", "transmitted"].includes(p.status)).length;
  return (
    <>
      <Head eyebrow={longDate(new Date().toISOString())} title={<>Command <em className="accent">center</em></>}
        sub="What the agent fleet did, what it drafted, and what is waiting for a person." />
      <div className="grid cols-4">
        <Stat label="Awaiting approval" value={reviews.data?.length} note="Nothing ships without you" tone={reviews.data?.length ? "warn" : "ok"} />
        <Stat label="Low-stock items" value={lowCount} note={lowCount ? "Orders drafted, not sent" : "Stock healthy"} tone={lowCount ? "danger" : "ok"} />
        <Stat label="Capabilities live" value={caps ? `${caps.filter(Boolean).length}/${caps.length}` : undefined} note="Switchable in one tap" tone="ai" />
        <Stat label="Orders in flight" value={inFlight} note="Sent exactly once" />
      </div>
      <div className="grid cols-3" style={{ marginTop: 16 }}>
        <div className="span-2"><ReviewQueue approveLabel="Approve" rejectLabel="Reject" compact onChange={() => (reviews.reload(), supply.reload())} /></div>
        <section className="card rise">
          <header><h2>Stock watch</h2><button className="btn ghost sm" onClick={() => go("Supply")}>Open</button></header>
          <div className="list">
            {supply.data?.stock.map((s: any) => (
              <div className="item" key={s.id} style={{ display: "block" }}>
                <div style={{ display: "flex", justifyContent: "space-between" }} className="small"><strong>{s.id}</strong><span className="muted">{s.on_hand} / {s.reorder_point}</span></div>
                <div className={`bar ${low(s) ? "low" : ""}`} style={{ marginTop: 6 }}><i style={{ width: `${Math.min(100, (s.on_hand / (s.reorder_point * 2)) * 100)}%` }} /></div>
              </div>
            ))}
          </div>
        </section>
      </div>
    </>
  );
}

function Supply() {
  const { data, error, reload } = useLoad<any>("/supply");
  const [failed, setFailed] = useState("");
  const run = (p: Promise<unknown>) => p.then(() => (setFailed(""), reload())).catch((e) => setFailed(e.message));
  return (
    <>
      <Head eyebrow="Supply" title="Stock & orders" sub="Agents check stock, get a quote and draft the order. A different person must approve it before anything is sent." />
      <Err>{error || failed}</Err>
      <div className="grid cols-2">
        {data?.stock.map((s: any) => (
          <section className="card rise" key={s.id}>
            <header>
              <div><h2>{s.id}</h2><span className="muted small">reorder below {s.reorder_point}</span></div>
              {low(s) ? <span className="badge danger"><span className="dot" /> Low</span> : <span className="badge ok"><span className="dot" /> Healthy</span>}
            </header>
            <div style={{ display: "flex", alignItems: "baseline", gap: 8 }}>
              <span className="num" style={{ fontSize: 34 }}>{s.on_hand}</span><span className="muted small">on hand · {s.on_order} on order</span>
            </div>
            <div className={`bar ${low(s) ? "low" : ""}`} style={{ margin: "12px 0 16px" }}><i style={{ width: `${Math.min(100, (s.on_hand / (s.reorder_point * 2)) * 100)}%` }} /></div>
            <button className="btn sm" disabled={!low(s)} onClick={() => run(post("/supply/replenishment", { item: s.id }))}><Icon name="Supply" size={15} /> Draft an order</button>
          </section>
        ))}
      </div>
      <section className="card rise" style={{ marginTop: 16 }}>
        <header><h2>Purchase orders</h2><span className="badge">{data?.purchase_orders.length ?? 0}</span></header>
        {data?.purchase_orders.length === 0 && <Empty>No purchase orders yet.</Empty>}
        <div className="list">
          {data?.purchase_orders.map((p: any) => (
            <div className="item" key={p.id} style={{ flexWrap: "wrap" }}>
              <span className="avatar ai"><Icon name="Supply" /></span>
              <div className="grow">
                <strong>{p.quantity.toLocaleString()} × {p.item} · {money(p.total)}</strong>
                <div className="muted small">{p.id} · {p.lead_days}-day lead time{p.confirmation && ` · ${p.confirmation}`}</div>
                <div className="muted small">Supplier note (untrusted, never acted on): “{p.supplier_note}”</div>
              </div>
              <span className={`badge ${p.status === "draft" ? "warn" : p.status === "rejected" ? "danger" : "ok"}`}>{p.status}</span>
              {p.status === "transmitted" && <button className="btn brand sm" onClick={() => run(post("/supply/receipts", { po_id: p.id }))}>Mark received</button>}
            </div>
          ))}
        </div>
      </section>
    </>
  );
}

function Fleet() {
  const { data, error, reload } = useLoad<any[]>("/fleet");
  const [failed, setFailed] = useState("");
  const toggle = (name: string, enabled: boolean) => {
    if (!enabled && !confirm(`Switch off ${name}? Workflows that need it pause until it's back on.`)) return;
    post("/fleet/flags", { name, enabled }).then(reload).catch((e) => setFailed(e.message));
  };
  const Switch = ({ name, on }: { name: string; on: boolean }) => (
    <button className="toggle" role="switch" aria-checked={on} aria-label={`${name} ${on ? "on" : "off"}`} onClick={() => toggle(name, !on)} />
  );
  return (
    <>
      <Head eyebrow="Fleet" title="Agent fleet" sub="Every agent and capability, live. Switching one off takes effect on the next call, with no deploy." />
      <Err>{error || failed}</Err>
      <div className="grid cols-3">
        {data?.map((a) => (
          <section className="card rise" key={a.agent}>
            <header>
              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <span className="avatar ai"><Icon name="Fleet" /></span>
                <div><h2>{label(a.agent.replace("_", " "))}</h2><span className={`small ${a.enabled ? "" : "muted"}`} style={{ color: a.enabled ? "var(--ok)" : undefined }}>{a.enabled ? "● Online" : "○ Off"}</span></div>
              </div>
              <Switch name={`agent:${a.agent}`} on={a.enabled} />
            </header>
            <div className="list">
              {a.capabilities.map((c: any) => (
                <div className="item small" key={c.name}><span className="grow mono">{c.name}</span><Switch name={c.name} on={c.enabled} /></div>
              ))}
            </div>
          </section>
        ))}
      </div>
    </>
  );
}

function Audit() {
  const { data, error } = useLoad<any[]>("/audit?limit=200");
  return (
    <>
      <Head eyebrow="Audit" title="Every action, on the record" sub="Who did what, and when. Agent actions carry the model and prompt version. No patient details are ever logged." />
      <section className="card rise">
        <Err>{error}</Err>
        <div className="table-wrap">
          <table>
            <thead><tr><th className="label">When</th><th className="label">Actor</th><th className="label">Action</th><th className="label">Resource</th><th className="label">Version</th></tr></thead>
            <tbody className="mono">
              {data?.map((e) => (
                <tr key={e.id}>
                  <td className="muted">{ago(e.at)}</td>
                  <td>{e.actor.startsWith("agent:") ? <span className="badge ai">{e.actor}</span> : e.actor}</td>
                  <td>{e.action}{!e.ok && <span className="badge danger" style={{ marginLeft: 6 }}>blocked</span>}</td>
                  <td className="muted">{e.resource}</td>
                  <td className="muted">{e.version ?? ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

export default function Ops() {
  const reviews = useLoad<any[]>("/reviews");
  return (
    <Shell role="ops" tabs={["Overview", "Reviews", "Supply", "Fleet", "Audit", "Messages"]} counts={{ Reviews: reviews.data?.length }}>
      {(tab, go) => ({
        Overview: <Overview go={go} />,
        Reviews: <><Head eyebrow="Approvals" title="Waiting for a human" sub="You can't approve an order you requested. Large orders need two different approvers." /><ReviewQueue approveLabel="Approve" rejectLabel="Reject" onChange={reviews.reload} /></>,
        Supply: <Supply />, Fleet: <Fleet />, Audit: <Audit />, Messages: <Messages />,
      })[tab]}
    </Shell>
  );
}
