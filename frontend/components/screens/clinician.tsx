"use client";

import { useState } from "react";
import { ChevronRight } from "lucide-react";
import { ago, cleanName, getSession, label, monthDay, patientName, post, useLoad } from "@/lib/api";
import { Page } from "@/components/layout/AppShell";
import { Avatar, Button, EmptyState, ErrorNote, Field, ListSkeleton, Meter, Note, PageHeader, Row, Rows, SectionTitle, Sheet, Stat, StatusPill, inputClass, useToast } from "@/components/ui/kit";
import { ReviewList, type Review } from "./shared";
import { Timeline } from "./patient";

type Adherence = { answered: number; missed: number; total: number; rate: number | null; escalations: number; last_checkin_at: string | null };
type Episode = { id: string; plan_id: string; status: string; step: number; misses: number; started_at: string; adherence: Adherence };
type Patient = { patient_id: string; episodes: Episode[] };
type Plan = { id: string; name: string; approved_by: string | null };
type Service = { id: string; requires_referral: boolean };

const active = (p: Patient) => p.episodes.find((e) => e.status === "active");

// ---- Queue --------------------------------------------------------------------

export function ClinicianQueue() {
  const patients = useLoad<Patient[]>("/clinician/patients");
  const reviews = useLoad<Review[]>("/reviews");
  const onPlans = patients.data?.filter(active).length;
  const missed = patients.data?.reduce((n, p) => n + (active(p)?.adherence.missed ?? 0), 0);
  return (
    <Page wide>
      <PageHeader
        eyebrow={`${cleanName(getSession()?.name ?? "")} · care team`}
        title="Waiting for you"
        lead="The agents watched every recovery plan. These are the patients whose answers crossed a line a clinician set."
      />
      <div className="stagger grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat value={reviews.data?.length} label="Need your decision" />
        <Stat value={patients.data?.length} label="Patients in your care" />
        <Stat value={onPlans} label="On an active plan" />
        <Stat value={missed} label="Missed check-ins" />
      </div>
      <section>
        <SectionTitle>Escalations</SectionTitle>
        <ReviewList approve="Acknowledge" reject="Dismiss" onChange={() => (reviews.reload(), patients.reload())} />
      </section>
      <Note tone="ai">Escalations come from fixed rules on each plan, not from the model guessing. Every decision is recorded with your name and the time.</Note>
    </Page>
  );
}

// ---- Patients -----------------------------------------------------------------

export function ClinicianPatients() {
  const { data, error, reload, loading } = useLoad<Patient[]>("/clinician/patients");
  const [open, setOpen] = useState<string | null>(null);
  const sorted = [...(data ?? [])].sort((a, b) => (active(b)?.adherence.escalations ?? -1) - (active(a)?.adherence.escalations ?? -1));
  return (
    <Page wide>
      <PageHeader eyebrow="Care team" title="My patients" lead="Only patients in your care appear here. The backend enforces it, not this screen." />
      {error && <ErrorNote>{error}</ErrorNote>}
      {loading ? (
        <ListSkeleton rows={4} />
      ) : sorted.length === 0 ? (
        <EmptyState title="No patients assigned" body="Patients appear here when you join their care team." />
      ) : (
        <ul className="stagger divide-y divide-line overflow-hidden rounded-3xl border border-line">
          {sorted.map((p) => {
            const ep = active(p);
            const a = ep?.adherence;
            return (
              <li key={p.patient_id}>
                <button type="button" onClick={() => setOpen(p.patient_id)} className="flex w-full items-center gap-4 px-5 py-4 text-left transition-colors hover:bg-wash">
                  <Avatar name={patientName(p.patient_id)} tone={a?.escalations ? "bad" : "brand"} className="size-11 text-sm" />
                  <div className="min-w-0 flex-1">
                    <p className="font-semibold">{patientName(p.patient_id)}</p>
                    {ep && a ? (
                      <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1.5">
                        <span className="text-sm text-gray-70">{label(ep.plan_id)}</span>
                        <div className="w-28"><Meter value={a.answered / Math.max(1, a.total)} tone={a.missed ? "attention" : "brand"} label="Check-ins answered" /></div>
                        <span className="tabular text-sm text-gray-70">{a.answered}/{a.total}</span>
                      </div>
                    ) : (
                      <p className="text-sm text-gray-70">{p.episodes.length ? `Plan ${p.episodes[0].status}` : "No recovery plan"}</p>
                    )}
                  </div>
                  <div className="hidden flex-wrap justify-end gap-1.5 sm:flex">
                    {a?.missed ? <StatusPill label={`${a.missed} missed`} tone="attention" /> : null}
                    {a?.escalations ? <StatusPill label={`${a.escalations} escalated`} tone="bad" /> : null}
                    {ep && !a?.missed && !a?.escalations && <StatusPill label="On track" tone="good" />}
                  </div>
                  <ChevronRight aria-hidden className="size-4 text-gray-70" />
                </button>
              </li>
            );
          })}
        </ul>
      )}
      <PatientSheet id={open} onClose={() => setOpen(null)} onChange={reload} patient={data?.find((p) => p.patient_id === open)} />
    </Page>
  );
}

function PatientSheet({ id, patient, onClose, onChange }: { id: string | null; patient?: Patient; onClose: () => void; onChange: () => void }) {
  const detail = useLoad<{ episodes: any[]; checkins: any[] }>(id ? `/clinician/patients/${id}/recovery` : null);
  const plans = useLoad<Plan[]>("/plans");
  const services = useLoad<Service[]>("/services");
  const [plan, setPlan] = useState("");
  const [service, setService] = useState("");
  const toast = useToast();
  const ep = detail.data?.episodes.find((e) => e.status === "active") ?? detail.data?.episodes[0];
  const run = (p: Promise<unknown>, done: string) =>
    p
      .then(() => {
        toast(done);
        detail.reload();
        onChange();
      })
      .catch((e) => toast(e.message, "bad"));
  const referable = (services.data ?? []).filter((s) => s.requires_referral);

  return (
    <Sheet open={!!id} onOpenChange={(o) => !o && onClose()} title={id ? patientName(id) : ""} description="Recovery plan, check-ins and referrals">
      {!detail.data ? (
        <ListSkeleton rows={3} />
      ) : (
        <div className="space-y-6">
          {ep ? (
            <section className="space-y-3">
              <Rows>
                <Row label="Plan">{label(ep.plan_id)}</Row>
                <Row label="Status"><StatusPill label={label(ep.status)} tone={ep.status === "active" ? "good" : "neutral"} /></Row>
                <Row label="Started">{monthDay(ep.started_at)}</Row>
                <Row label="Answered">{ep.adherence.answered} of {ep.adherence.total}{ep.adherence.rate !== null ? ` (${Math.round(ep.adherence.rate * 100)}% of closed days)` : ""}</Row>
                <Row label="Escalations">{ep.adherence.escalations}</Row>
              </Rows>
              <Timeline days={ep.timeline} compact />
              {ep.status === "active" && (
                <Button variant="danger" size="sm" onClick={() => run(post(`/clinician/episodes/${ep.id}/close`), "Plan closed")}>Close this plan</Button>
              )}
            </section>
          ) : (
            <p className="text-[15px] text-gray-70">No recovery plan yet.</p>
          )}

          {(!ep || ep.status !== "active") && (
            <section className="space-y-3">
              <SectionTitle>Start a recovery plan</SectionTitle>
              <Field label="Plan">
                <select value={plan} onChange={(e) => setPlan(e.target.value)} className={inputClass}>
                  <option value="">Choose a plan</option>
                  {plans.data?.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                </select>
              </Field>
              <Button variant="primary" disabled={!plan} onClick={() => run(post("/clinician/episodes", { patient_id: id, plan_id: plan }), "Plan started")}>Start plan</Button>
              {plans.data?.some((p) => !p.approved_by) && <p className="text-xs text-gray-70">Plans in this demo are synthetic and not clinically approved.</p>}
            </section>
          )}

          <section className="space-y-3">
            <SectionTitle>Refer</SectionTitle>
            <p className="text-sm text-gray-70">Some services can only be booked after a referral from the care team.</p>
            <div className="flex gap-2">
              <select value={service} onChange={(e) => setService(e.target.value)} className={inputClass} aria-label="Service to refer to">
                <option value="">Choose a service</option>
                {referable.map((s) => <option key={s.id} value={s.id}>{label(s.id)}</option>)}
              </select>
              <Button disabled={!service} onClick={() => run(post("/clinician/referrals", { patient_id: id, service }), `Referred to ${label(service)}`)}>Refer</Button>
            </div>
          </section>

          <section>
            <SectionTitle>Check-ins</SectionTitle>
            {detail.data.checkins.length === 0 ? (
              <p className="text-[15px] text-gray-70">None recorded yet.</p>
            ) : (
              <ul className="divide-y divide-line overflow-hidden rounded-2xl bg-wash">
                {detail.data.checkins.slice(0, 10).map((c: any) => (
                  <li key={c.id} className="flex items-start gap-3 px-4 py-3">
                    <span className={`tabular w-12 shrink-0 font-semibold ${c.answers.pain >= 8 ? "text-mark-red" : ""}`}>{c.answers.pain}/10</span>
                    <div className="min-w-0 flex-1">
                      <p className="text-sm">Fever: {c.answers.fever ? "yes" : "no"} · {ago(c.at)}</p>
                      {c.answers.note && <p className="mt-0.5 font-serif text-[15px] italic">“{c.answers.note}”</p>}
                    </div>
                    {c.escalated && <StatusPill label="Escalated" tone="bad" />}
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      )}
    </Sheet>
  );
}
