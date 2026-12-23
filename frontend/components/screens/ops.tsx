"use client";

import Link from "next/link";
import { Cpu, PackagePlus } from "lucide-react";
import { ago, label, money, post, useLoad } from "@/lib/api";
import { Page } from "@/components/layout/AppShell";
import { AgentTag, Button, Card, EmptyState, ErrorNote, ListSkeleton, Meter, Note, PageHeader, SectionTitle, Stat, StatusPill, Switch, useToast, type Tone } from "@/components/ui/kit";
import { ReviewList, type Review } from "./shared";

type Stock = { id: string; on_hand: number; on_order: number; reorder_point: number; reorder_qty: number };
type PO = { id: string; item: string; quantity: number; total: number; status: string; lead_days: number; supplier_note: string; confirmation?: string; flags: string[]; created_at: string };
type Supply = { stock: Stock[]; purchase_orders: PO[] };
type Agent = { agent: string; enabled: boolean; capabilities: { name: string; enabled: boolean }[] };
type Audit = { id: string; at: string; actor: string; action: string; resource: string; ok: boolean; version: string | null };

const low = (s: Stock) => s.on_hand + s.on_order < s.reorder_point;
const PO_TONE: Record<string, Tone> = { draft: "attention", authorized: "info", transmitted: "good", received: "good", rejected: "bad" };

// ---- Home ---------------------------------------------------------------------

export function OpsHome() {
  const supply = useLoad<Supply>("/supply");
  const fleet = useLoad<Agent[]>("/fleet");
  const reviews = useLoad<Review[]>("/reviews");
  const caps = fleet.data?.flatMap((a) => a.capabilities.map((c) => a.enabled && c.enabled));
  const inFlight = supply.data?.purchase_orders.filter((p) => ["authorized", "transmitted"].includes(p.status)).length;
  return (
    <Page wide>
      <PageHeader eyebrow="Operations" title="Command center" lead="What the agent fleet did, what it drafted, and what is waiting for a person." />
      <div className="stagger grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat value={reviews.data?.length} label="Waiting for approval" />
        <Stat value={supply.data?.stock.filter(low).length} label="Low-stock items" />
        <Stat value={caps ? `${caps.filter(Boolean).length}/${caps.length}` : undefined} label="Agent capabilities on" />
        <Stat value={inFlight} label="Orders in flight" />
      </div>
      <div className="grid gap-6 lg:grid-cols-[1.5fr_1fr]">
        <section>
          <SectionTitle action={<Link href="/ops/approvals" className="text-sm font-medium text-brand">All approvals</Link>}>Waiting for a person</SectionTitle>
          <ReviewList approve="Approve" reject="Reject" limit={3} onChange={() => (reviews.reload(), supply.reload())} />
        </section>
        <section>
          <SectionTitle action={<Link href="/ops/supply" className="text-sm font-medium text-brand">Supply</Link>}>Stock watch</SectionTitle>
          <ul className="stagger divide-y divide-line overflow-hidden rounded-2xl bg-wash">
            {supply.data?.stock.map((s) => (
              <li key={s.id} className="space-y-1.5 px-4 py-3">
                <div className="flex items-center justify-between text-sm">
                  <span className="font-medium">{s.id}</span>
                  <span className="tabular text-gray-70">{s.on_hand} / {s.reorder_point}</span>
                </div>
                <Meter value={s.on_hand / (s.reorder_point * 2)} tone={low(s) ? "bad" : "brand"} label={`${s.id} stock`} />
              </li>
            ))}
          </ul>
        </section>
      </div>
    </Page>
  );
}

export function Approvals() {
  return (
    <Page>
      <PageHeader eyebrow="Approvals" title="Waiting for a human" lead="Purchase orders and billing disputes. You can't approve an order you requested, and orders over $5,000 need two different approvers." />
      <ReviewList approve="Approve" reject="Reject" />
    </Page>
  );
}

// ---- Supply -------------------------------------------------------------------

export function SupplyScreen() {
  const { data, error, reload, loading } = useLoad<Supply>("/supply");
  const toast = useToast();
  const run = (p: Promise<any>, done: (r: any) => string) =>
    p.then((r) => (toast(done(r)), reload())).catch((e) => toast(e.message, "bad"));
  return (
    <Page wide>
      <PageHeader eyebrow="Supply" title="Stock and orders" lead="Agents check stock, get a quote and draft the order. A different person approves it before anything is sent." />
      {error && <ErrorNote>{error}</ErrorNote>}
      {loading ? (
        <ListSkeleton rows={4} />
      ) : (
        <>
          <ul className="stagger grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {data?.stock.map((s) => (
              <li key={s.id} className="flex flex-col gap-3 rounded-3xl border border-line p-4">
                <div className="flex items-start justify-between gap-2">
                  <p className="font-semibold">{s.id}</p>
                  <StatusPill label={low(s) ? "Low" : "Healthy"} tone={low(s) ? "bad" : "good"} />
                </div>
                <p className="tabular text-3xl font-semibold tracking-[-0.02em]">{s.on_hand}<span className="ml-1.5 text-sm font-normal text-gray-70">on hand</span></p>
                <Meter value={s.on_hand / (s.reorder_point * 2)} tone={low(s) ? "bad" : "brand"} label={`${s.id} stock`} />
                <p className="text-xs text-gray-70">Reorder below {s.reorder_point}{s.on_order ? ` · ${s.on_order} on order` : ""}</p>
                <Button size="sm" disabled={!low(s)} onClick={() => run(post("/supply/replenishment", { item: s.id }), (r) => (r.case?.po_id ? `Order drafted for ${s.id}, waiting for approval` : `${s.id} is already being handled`))}>
                  <PackagePlus aria-hidden className="size-4" /> Draft an order
                </Button>
              </li>
            ))}
          </ul>
          <section>
            <SectionTitle>Purchase orders</SectionTitle>
            {data?.purchase_orders.length === 0 ? (
              <EmptyState title="No orders yet" body="Draft one from a low-stock item above." />
            ) : (
              <ul className="stagger divide-y divide-line overflow-hidden rounded-3xl border border-line">
                {data?.purchase_orders.map((p) => (
                  <li key={p.id} className="flex flex-wrap items-center gap-4 px-5 py-4">
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="font-semibold">{p.quantity.toLocaleString()} × {p.item}</p>
                        <AgentTag label="Drafted by agent" />
                      </div>
                      <p className="text-sm text-gray-70">{money(p.total)} · {p.lead_days}-day lead time · {p.id}{p.confirmation ? ` · ${p.confirmation}` : ""}</p>
                      <p className="mt-1 text-xs text-gray-70">Supplier note (untrusted, never acted on): “{p.supplier_note}”</p>
                    </div>
                    <StatusPill label={label(p.status)} tone={PO_TONE[p.status] ?? "neutral"} />
                    {p.status === "transmitted" && (
                      <Button size="sm" variant="primary" onClick={() => run(post("/supply/receipts", { po_id: p.id }), () => `${p.item} received`)}>Mark received</Button>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
    </Page>
  );
}

// ---- Fleet --------------------------------------------------------------------

export function FleetScreen() {
  const { data, error, reload, loading } = useLoad<Agent[]>("/fleet");
  const toast = useToast();
  const flip = (name: string, enabled: boolean) =>
    post("/fleet/flags", { name, enabled })
      .then(() => (toast(`${name.replace("agent:", "")} switched ${enabled ? "on" : "off"}`), reload()))
      .catch((e) => toast(e.message, "bad"));
  return (
    <Page wide>
      <PageHeader eyebrow="Fleet" title="Agent fleet" lead="Every agent and what it can do. Switching one off takes effect on the next call, with no deploy." />
      {error && <ErrorNote>{error}</ErrorNote>}
      {loading ? (
        <ListSkeleton rows={3} />
      ) : (
        <div className="stagger grid gap-4 md:grid-cols-3">
          {data?.map((a) => (
            <Card key={a.agent}>
              <div className="flex items-center gap-3">
                <span aria-hidden className={`grid size-10 place-items-center rounded-full ${a.enabled ? "bg-ai-soft text-ai" : "bg-wash text-gray-70"}`}>
                  <Cpu className="size-5" />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="font-semibold">{label(a.agent.replace("_", " "))}</p>
                  <StatusPill label={a.enabled ? "Online" : "Off"} tone={a.enabled ? "good" : "neutral"} />
                </div>
                <Switch on={a.enabled} onChange={(v) => flip(`agent:${a.agent}`, v)} label={`${a.agent} agent`} />
              </div>
              <ul className="mt-4 divide-y divide-line rounded-2xl bg-wash">
                {a.capabilities.map((c) => (
                  <li key={c.name} className="flex items-center gap-3 px-4 py-2.5">
                    <span className="flex-1 font-mono text-[13px]">{c.name}</span>
                    <Switch on={c.enabled} onChange={(v) => flip(c.name, v)} label={c.name} />
                  </li>
                ))}
              </ul>
            </Card>
          ))}
        </div>
      )}
      <Note tone="ai">The booking assistant runs separately and only ever acts for the patient who is signed in. Patients can always book without it, from the Book page.</Note>
    </Page>
  );
}

// ---- Audit --------------------------------------------------------------------

export function AuditScreen() {
  const { data, error, loading } = useLoad<Audit[]>("/audit?limit=200");
  return (
    <Page wide>
      <PageHeader eyebrow="Audit" title="Every action, on the record" lead="Who did what, and when. Agent actions carry the model and prompt version. No patient details are ever logged." />
      {error && <ErrorNote>{error}</ErrorNote>}
      {loading ? (
        <ListSkeleton rows={6} />
      ) : (
        <div className="overflow-x-auto rounded-3xl border border-line">
          <table className="w-full text-left text-sm">
            <thead className="bg-wash text-gray-70">
              <tr>
                {["When", "Who", "Action", "Record", "Version"].map((h) => (
                  <th key={h} className="whitespace-nowrap px-4 py-2.5 font-medium">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data?.map((e) => (
                <tr key={e.id} className="rise-in">
                  <td className="whitespace-nowrap px-4 py-2.5 text-gray-70">{ago(e.at)}</td>
                  <td className="whitespace-nowrap px-4 py-2.5">{e.actor.startsWith("agent:") ? <AgentTag label={e.actor.replace("agent:", "")} /> : e.actor}</td>
                  <td className="whitespace-nowrap px-4 py-2.5 font-mono text-[13px]">
                    {e.action}
                    {!e.ok && <StatusPill label="Blocked" tone="bad" className="ml-2" />}
                  </td>
                  <td className="whitespace-nowrap px-4 py-2.5 font-mono text-[13px] text-gray-70">{e.resource}</td>
                  <td className="whitespace-nowrap px-4 py-2.5 font-mono text-[13px] text-gray-70">{e.version ?? ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Page>
  );
}
