"use client";

import { useState } from "react";
import { Package, HeartPulse, Receipt } from "lucide-react";
import { ago, money, patientName, post, until, useLoad } from "@/lib/api";
import { AgentTag, Button, EmptyState, ErrorNote, ListSkeleton, StatusPill, useToast } from "@/components/ui/kit";

export type Review = {
  id: string;
  kind: "recovery_escalation" | "purchase_order" | "bill_dispute";
  patient_id: string | null;
  payload: any;
  requested_by: string;
  created_at: string;
  due_at: string;
  approvals_needed: number;
  decisions: { by: string; approve: boolean; at: string }[];
};

function describe(r: Review) {
  if (r.kind === "purchase_order") {
    const p = r.payload;
    return {
      title: `${p.quantity.toLocaleString()} × ${p.item}`,
      sub: `${money(p.total)} · ${p.on_hand} on hand`,
      kind: "Spend approval",
    };
  }
  if (r.kind === "bill_dispute") {
    const p = r.payload;
    return {
      title: `${patientName(r.patient_id ?? "")}'s bill: ${money(p.saving)} in possible errors`,
      sub: p.findings.map((f: { description: string; reason: string }) => `${f.description}: ${f.reason.toLowerCase()}`).join(" · "),
      kind: "Billing dispute",
    };
  }
  return { title: `${patientName(r.patient_id ?? "")} needs a look`, sub: r.payload.reasons.join(" · "), kind: "Clinical escalation" };
}

const past = (verb: string) => verb + (verb.endsWith("e") ? "d" : "ed");
const requester = (r: string) =>
  r === "system" ? "the scheduled stock check" : r.startsWith("patient:") ? `${patientName(r.split(":")[1])}, through the billing agent` : (r.split(":")[1] ?? r);

/** Reviews waiting for this person. Agents ask; humans decide. */
export function ReviewList({
  approve,
  reject,
  limit,
  onChange,
}: {
  approve: string;
  reject: string;
  limit?: number;
  onChange?: () => void;
}) {
  const { data, error, reload } = useLoad<Review[]>("/reviews");
  const toast = useToast();
  const [busy, setBusy] = useState("");
  const decide = (r: Review, ok: boolean) => {
    setBusy(r.id);
    post(`/reviews/${r.id}/decision`, { approve: ok })
      .then((res) => {
        const d = describe(r);
        toast(res.status === "pending" ? `Approved. ${r.approvals_needed - res.decisions.length} more approver needed.` : `${past(ok ? approve : reject)}: ${d.title}`);
        reload();
        onChange?.();
      })
      .catch((e) => toast(e.message, "bad"))
      .finally(() => setBusy(""));
  };

  if (error) return <ErrorNote>{error}</ErrorNote>;
  if (!data) return <ListSkeleton rows={2} />;
  if (data.length === 0) return <EmptyState title="Nothing is waiting" body="Agents ask for a decision when something needs a person. You will see it here." />;
  const items = limit ? data.slice(0, limit) : data;
  return (
    <ul className="stagger space-y-3">
      {items.map((r) => {
        const d = describe(r);
        const clinical = r.kind === "recovery_escalation";
        const note = r.payload.answers?.note;
        return (
          <li key={r.id} className="rounded-3xl border border-line p-5">
            <div className="flex flex-col gap-4 sm:flex-row sm:items-start">
              <span aria-hidden className={`grid size-11 shrink-0 place-items-center rounded-full ${clinical ? "bg-wash text-mark-red" : "bg-ai-soft text-ai"}`}>
                {clinical ? <HeartPulse className="size-5" /> : r.kind === "bill_dispute" ? <Receipt className="size-5" /> : <Package className="size-5" />}
              </span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <StatusPill label={d.kind} tone={clinical ? "bad" : "info"} />
                  {r.requested_by === "system" || !clinical ? <AgentTag label={clinical ? "Rule-based" : "Drafted by agent"} /> : null}
                  {r.approvals_needed > 1 && <StatusPill label={`${r.decisions.length} of ${r.approvals_needed} approvals`} tone="attention" />}
                  {r.payload.flags?.map((f: string) => <StatusPill key={f} label={f} tone="attention" />)}
                </div>
                <p className="mt-2 text-lg font-semibold leading-snug">{d.title}</p>
                <p className="text-[15px] text-gray-70">{d.sub}</p>
                {note && <p className="mt-3 rounded-2xl bg-wash px-4 py-3 font-serif text-[15px] italic">“{note}”</p>}
                <p className="mt-3 text-sm text-gray-70">
                  {clinical ? "Raised" : `Requested by ${requester(r.requested_by)}`} {ago(r.created_at)} · due {until(r.due_at)}
                </p>
              </div>
              <div className="flex gap-2 max-sm:*:flex-1 sm:self-center">
                <Button variant="secondary" disabled={!!busy} onClick={() => decide(r, false)}>
                  {reject}
                </Button>
                <Button variant="primary" disabled={!!busy} onClick={() => decide(r, true)}>
                  {approve}
                </Button>
              </div>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
