"use client";

import { useState } from "react";
import { ScanSearch } from "lucide-react";
import { monthDay, money, post, useLoad } from "@/lib/api";
import { Page } from "@/components/layout/AppShell";
import { AgentTag, Button, Card, EmptyState, ErrorNote, ListSkeleton, Note, PageHeader, StatusPill, useToast, type Tone } from "@/components/ui/kit";

type Line = { id: string; code: string; description: string; date: string; qty: number; unit_price: number; insurance_applied: boolean };
type Finding = { line_id: string; description: string; date: string; reason: string; saving: number };
type Bill = {
  id: string;
  issued_at: string;
  status: "open" | "disputed" | "adjusted" | "upheld";
  insurance: { name: string; covers: number };
  lines: Line[];
  adjustments: { line_id: string; reason: string; saving: number }[];
  totals: { charged: number; insurance_paid: number; adjustments: number; due: number };
};
type Check = { findings: Finding[]; saving: number; bill: Bill };

const STATUS: Record<Bill["status"], [string, Tone]> = {
  open: ["Open", "neutral"],
  disputed: ["Dispute with billing staff", "attention"],
  adjusted: ["Reduced after dispute", "good"],
  upheld: ["Dispute declined", "neutral"],
};

// Bill dates are calendar days ("2026-12-03"); read them at noon so no time zone moves the day.
const day = (d: string) => monthDay(`${d}T12:00:00`);

export function BillsScreen() {
  const { data, error, loading, reload } = useLoad<Bill[]>("/bills");
  return (
    <Page wide>
      <PageHeader
        eyebrow="Bills"
        title="Your bills"
        lead="The billing agent can check any bill against the hospital's own price list and your visit record. Anything it finds goes to billing staff, who decide."
      />
      {error && <ErrorNote>{error}</ErrorNote>}
      {loading && <ListSkeleton rows={2} />}
      {data?.length === 0 && <EmptyState title="No bills" body="Statements for your visits will appear here." />}
      <div className="space-y-6">
        {data?.map((b) => <BillCard key={b.id} bill={b} onChange={reload} />)}
      </div>
    </Page>
  );
}

function BillCard({ bill, onChange }: { bill: Bill; onChange: () => void }) {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<Check | null>(null);
  const toast = useToast();
  const [status, tone] = STATUS[bill.status];
  const adjusted = new Set(bill.adjustments.map((a) => a.line_id));
  const t = bill.totals;

  const check = () => {
    setBusy(true);
    post<Check>(`/bills/${bill.id}/check`)
      .then((r) => {
        setResult(r);
        onChange();
      })
      .catch((e) => toast(e.message, "bad"))
      .finally(() => setBusy(false));
  };

  return (
    <Card className="rise-in space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-sm text-gray-70">Statement issued {monthDay(bill.issued_at)} · {bill.insurance.name}</p>
          <p className="mt-1 text-3xl font-semibold tracking-tight">{money(t.due)}</p>
          <p className="text-sm text-gray-70">you owe</p>
        </div>
        <StatusPill label={status} tone={tone} />
      </div>

      <table className="w-full text-[15px]">
        <caption className="sr-only">Charges on this bill</caption>
        <thead className="text-left text-xs uppercase tracking-wide text-gray-70">
          <tr>
            <th className="pb-2 font-medium">Date</th>
            <th className="pb-2 font-medium">Charge</th>
            <th className="pb-2 text-right font-medium">Amount</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {bill.lines.map((l) => (
            <tr key={l.id}>
              <td className="py-2.5 pr-3 align-top whitespace-nowrap">{day(l.date)}</td>
              <td className="py-2.5 pr-3">
                {l.description}
                {l.qty > 1 && ` × ${l.qty}`}
                {!l.insurance_applied && bill.insurance.covers > 0 && <span className="ml-2 text-xs text-gray-70">not sent to insurance</span>}
                {adjusted.has(l.id) && <StatusPill label="Corrected" tone="good" className="ml-2" />}
              </td>
              <td className="py-2.5 text-right tabular-nums">{money(l.unit_price * l.qty)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <dl className="grid grid-cols-2 gap-y-1 text-[15px] sm:max-w-xs sm:ml-auto">
        <dt className="text-gray-70">Charged</dt>
        <dd className="text-right tabular-nums">{money(t.charged)}</dd>
        <dt className="text-gray-70">Insurance paid</dt>
        <dd className="text-right tabular-nums">−{money(t.insurance_paid)}</dd>
        {t.adjustments > 0 && (
          <>
            <dt className="text-gray-70">Corrected</dt>
            <dd className="text-right tabular-nums">−{money(t.adjustments)}</dd>
          </>
        )}
        <dt className="font-semibold">You owe</dt>
        <dd className="text-right font-semibold tabular-nums">{money(t.due)}</dd>
      </dl>

      {result && result.findings.length === 0 && <Note tone="good">The billing agent found no errors on this bill.</Note>}
      {result && result.findings.length > 0 && <Findings findings={result.findings} saving={result.saving} />}
      {!result && bill.status === "disputed" && (
        <Note tone="attention">Billing staff are checking the possible errors on this bill. Hold off paying until they decide; you'll get a message.</Note>
      )}
      {bill.status === "adjusted" && (
        <Note tone="good">
          Billing staff corrected {bill.adjustments.length} charge{bill.adjustments.length > 1 ? "s" : ""}: {bill.adjustments.map((a) => a.reason.toLowerCase()).join("; ")}.
        </Note>
      )}
      {bill.status === "upheld" && <Note>Billing staff checked this bill and kept the charges. Message them from your inbox if you have questions.</Note>}

      {bill.status === "open" && !result && (
        <div className="flex flex-wrap items-center gap-3">
          <Button variant="primary" disabled={busy} onClick={check}>
            <ScanSearch aria-hidden className="size-4" /> {busy ? "Checking…" : "Check this bill for errors"}
          </Button>
          <AgentTag label="Billing agent" />
        </div>
      )}
    </Card>
  );
}

function Findings({ findings, saving }: { findings: Finding[]; saving: number }) {
  return (
    <div className="rounded-2xl bg-ai-soft p-4">
      <p className="font-semibold">
        Found {findings.length} possible error{findings.length > 1 ? "s" : ""} worth {money(saving)}
      </p>
      <ul className="mt-2 space-y-1 text-[15px]">
        {findings.map((f) => (
          <li key={f.line_id}>
            {day(f.date)} {f.description}: {f.reason} ({money(f.saving)})
          </li>
        ))}
      </ul>
      <p className="mt-2 text-sm text-gray-70">A dispute letter went to billing staff. Your bill changes only if they approve it.</p>
    </div>
  );
}
