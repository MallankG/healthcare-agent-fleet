"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowRight, CalendarPlus, Clock, MapPin, Stethoscope } from "lucide-react";
import { ago, cleanName, dayKey, dayNum, del, getSession, label, longDate, monthDay, post, time, until, useLoad, weekday, when } from "@/lib/api";
import { Page } from "@/components/layout/AppShell";
import {
  Button,
  Card,
  Chips,
  EmptyState,
  ErrorNote,
  Field,
  ListSkeleton,
  Meter,
  Note,
  PageHeader,
  Row,
  Rows,
  SectionTitle,
  Sheet,
  StatusPill,
  buttonClass,
  inputClass,
  useToast,
  type Tone,
} from "@/components/ui/kit";
import { Chat } from "@/components/chat/Chat";

type Appointment = { id: string; service: string; location: string; start: string; status: string; slot_id: string };
type Slot = { id: string; service: string; location: string; practitioner: string; start: string };
type Service = { id: string; requires_referral: boolean };
type Day = { day: number; opens: string; status: "answered" | "missed" | "due" | "upcoming" };
type Adherence = { answered: number; missed: number; total: number; rate: number | null; escalations: number; last_checkin_at: string | null; next: Day | null };
type Episode = { id: string; plan_id: string; status: string; started_at: string; timeline: Day[]; adherence: Adherence };
type CheckIn = { id: string; at: string; answers: { pain: number; fever: boolean; note?: string }; escalated: boolean; episode_id: string };
type Recovery = { episodes: Episode[]; checkins: CheckIn[] };
type Message = { id: string; body: string; at: string };

const firstName = () => cleanName(getSession()?.name ?? "").split(" ")[0];

// ---- Home --------------------------------------------------------------------

export function PatientHome() {
  const appts = useLoad<Appointment[]>("/appointments");
  const rec = useLoad<Recovery>("/recovery");
  const msgs = useLoad<Message[]>("/messages");
  const upcoming = (appts.data ?? []).filter((a) => a.status === "booked");
  const next = upcoming[0];
  const active = rec.data?.episodes.find((e) => e.status === "active");

  return (
    <Page wide>
      <PageHeader
        eyebrow="Your care"
        title={`Hi, ${firstName()}`}
        lead="Your visits, your recovery plan, and what the team has sent you."
        action={
          <Link href="/patient/book" className={buttonClass("primary")}>
            <CalendarPlus aria-hidden className="size-4" /> Book a visit
          </Link>
        }
      />
      <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <Card className="rise-in">
          <SectionTitle action={next && <StatusPill label={`Starts ${until(next.start)}`} tone="good" />}>Next visit</SectionTitle>
          {appts.loading ? (
            <ListSkeleton rows={1} />
          ) : next ? (
            <>
              <p className="text-[clamp(1.5rem,3vw,2rem)] font-semibold leading-tight tracking-[-0.02em]">{longDate(next.start)}</p>
              <Rows className="mt-4">
                <Row label="Time">{time(next.start)}</Row>
                <Row label="Service">{label(next.service)}</Row>
                <Row label="Where">{next.location}</Row>
              </Rows>
              <div className="mt-4 flex flex-wrap gap-2">
                <Link href={`/patient/book?move=${next.id}&service=${next.service}`} className={buttonClass("secondary")}>
                  Move it
                </Link>
                <Link href="/patient/assistant" className={buttonClass("ghost")}>
                  Ask the assistant
                </Link>
              </div>
            </>
          ) : (
            <EmptyState title="Nothing booked" body="Pick a time yourself, or tell the assistant what you need." action={<Link href="/patient/book" className={buttonClass("primary")}>Find a time</Link>} />
          )}
        </Card>

        <Card className="rise-in">
          <SectionTitle action={active && <Link href="/patient/recovery" className="text-sm font-medium text-brand">Check in</Link>}>Recovery</SectionTitle>
          {rec.loading ? (
            <ListSkeleton rows={1} />
          ) : active ? (
            <RecoverySummary episode={active} />
          ) : (
            <p className="text-[15px] text-gray-70">No active recovery plan. Your care team starts one after a procedure.</p>
          )}
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <section>
          <SectionTitle>Upcoming</SectionTitle>
          {appts.error && <ErrorNote>{appts.error}</ErrorNote>}
          {upcoming.length === 0 && !appts.loading ? (
            <p className="text-[15px] text-gray-70">No upcoming visits.</p>
          ) : (
            <ul className="stagger divide-y divide-line overflow-hidden rounded-2xl bg-wash">
              {upcoming.map((a) => (
                <AppointmentRow key={a.id} appt={a} onChange={appts.reload} />
              ))}
            </ul>
          )}
        </section>
        <section>
          <SectionTitle action={<Link href="/patient/inbox" className="text-sm font-medium text-brand">All messages</Link>}>Latest messages</SectionTitle>
          <ul className="stagger divide-y divide-line overflow-hidden rounded-2xl bg-wash">
            {(msgs.data ?? []).slice(0, 4).map((m) => (
              <li key={m.id} className="px-4 py-3">
                <p className="text-[15px] leading-snug">{m.body.split("\n\n")[0]}</p>
                <p className="mt-0.5 text-xs text-gray-70">{ago(m.at)}</p>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </Page>
  );
}

function RecoverySummary({ episode }: { episode: Episode }) {
  const a = episode.adherence;
  return (
    <div className="space-y-4">
      <div>
        <p className="font-semibold">{label(episode.plan_id)}</p>
        <p className="text-sm text-gray-70">
          {a.answered} of {a.total} check-ins answered{a.missed ? ` · ${a.missed} missed` : ""}
        </p>
      </div>
      <Meter value={a.answered / Math.max(1, a.total)} label="Check-ins answered" />
      <Timeline days={episode.timeline} compact />
      {a.next && <p className="text-sm text-gray-70">Next: day {a.next.day}, {a.next.status === "due" ? "open now" : monthDay(a.next.opens)}</p>}
    </div>
  );
}

function AppointmentRow({ appt, onChange }: { appt: Appointment; onChange: () => void }) {
  const toast = useToast();
  const [confirm, setConfirm] = useState(false);
  const cancel = () =>
    del(`/appointments/${appt.id}`)
      .then(() => {
        toast("Appointment cancelled");
        setConfirm(false);
        onChange();
      })
      .catch((e) => toast(e.message, "bad"));
  return (
    <li className="flex items-center gap-4 px-4 py-3">
      <div className="grid w-12 shrink-0 place-items-center rounded-xl bg-paper py-1.5 text-center">
        <span className="text-[11px] text-gray-70">{weekday(appt.start)}</span>
        <span className="tabular text-lg font-semibold leading-none">{dayNum(appt.start)}</span>
      </div>
      <div className="min-w-0 flex-1">
        <p className="font-medium">{label(appt.service)}</p>
        <p className="text-sm text-gray-70">
          {time(appt.start)} · {appt.location}
        </p>
      </div>
      {confirm ? (
        <div className="flex gap-1.5">
          <Button size="sm" variant="ghost" onClick={() => setConfirm(false)}>Keep</Button>
          <Button size="sm" variant="danger" onClick={cancel}>Cancel visit</Button>
        </div>
      ) : (
        <div className="flex gap-1.5">
          <Link href={`/patient/book?move=${appt.id}&service=${appt.service}`} className={buttonClass("ghost", "sm")}>Move</Link>
          <Button size="sm" variant="ghost" onClick={() => setConfirm(true)}>Cancel</Button>
        </div>
      )}
    </li>
  );
}

// ---- Book ----------------------------------------------------------------------

export function Book() {
  const params = useSearchParams();
  const router = useRouter();
  const moving = params.get("move");
  const [service, setService] = useState(params.get("service") ?? "");
  const slots = useLoad<Slot[]>(`/slots${service ? `?service=${service}` : ""}`);
  const services = useLoad<Service[]>("/services");
  const referrals = useLoad<{ service: string }[]>("/referrals");
  const [day, setDay] = useState("");
  const [picked, setPicked] = useState<Slot | null>(null);
  const [busy, setBusy] = useState(false);
  const toast = useToast();

  const referred = new Set((referrals.data ?? []).map((r) => r.service));
  const needsReferral = (s: string) => !!services.data?.find((x) => x.id === s)?.requires_referral && !referred.has(s);
  const blocked = service !== "" && needsReferral(service);
  const days = useMemo(() => [...new Set((slots.data ?? []).map((s) => dayKey(s.start)))].slice(0, 7), [slots.data]);
  const activeDay = days.includes(day) ? day : days[0];
  const shown = (slots.data ?? []).filter((s) => dayKey(s.start) === activeDay);

  const confirm = () => {
    if (!picked) return;
    setBusy(true);
    const req = moving ? post(`/appointments/${moving}/reschedule`, { slot_id: picked.id }) : post("/appointments", { slot_id: picked.id });
    req
      .then(() => {
        toast(moving ? `Moved to ${when(picked.start)}` : `Booked ${label(picked.service)}, ${when(picked.start)}`);
        setPicked(null);
        router.push("/patient");
      })
      .catch((e) => {
        toast(e.message, "bad");
        slots.reload();
      })
      .finally(() => setBusy(false));
  };
  const waitlist = () =>
    post("/waitlist", { service })
      .then(() => toast(`You're on the ${label(service)} waitlist`))
      .catch((e) => toast(e.message, "bad"));

  const options = [{ id: "", label: "All services" }, ...(services.data ?? []).map((s) => ({ id: s.id, label: label(s.id), note: needsReferral(s.id) ? "referral" : undefined }))];

  return (
    <Page wide>
      <PageHeader
        eyebrow={moving ? "Move a visit" : "Book"}
        title={moving ? "Pick a new time" : "Find a time"}
        lead="Every time shown is free right now. Two people can never get the same slot."
      />
      <div className="space-y-4">
        <Chips label="Service" options={options} value={service} onChange={(s) => (setService(s), setDay(""))} />
        {blocked ? (
          <Note tone="attention">
            {label(service)} needs a referral from your care team before you can book it. Ask them at your next visit, or message them from the assistant.
          </Note>
        ) : (
          <div role="tablist" aria-label="Day" className="flex gap-2 overflow-x-auto pb-1">
            {days.map((d) => {
              const iso = slots.data!.find((s) => dayKey(s.start) === d)!.start;
              const active = d === activeDay;
              return (
                <button
                  key={d}
                  role="tab"
                  aria-selected={active}
                  type="button"
                  onClick={() => setDay(d)}
                  className={`flex w-16 shrink-0 flex-col items-center rounded-2xl border py-2 transition-colors ${active ? "border-ink bg-ink text-paper" : "border-line hover:border-gray-70"}`}
                >
                  <span className={`text-xs ${active ? "text-paper/70" : "text-gray-70"}`}>{weekday(iso)}</span>
                  <span className="tabular text-xl font-semibold leading-tight">{dayNum(iso)}</span>
                </button>
              );
            })}
          </div>
        )}
      </div>

      {slots.error && <ErrorNote>{slots.error}</ErrorNote>}
      {!blocked &&
        (slots.loading ? (
          <ListSkeleton rows={3} />
        ) : shown.length === 0 ? (
          <EmptyState
            title="No free times"
            body={service ? "Nothing is open for this service right now. Join the waitlist and we'll message you when a time opens." : "Try another service."}
            action={service ? <Button variant="primary" onClick={waitlist}>Join the waitlist</Button> : undefined}
          />
        ) : (
          <ul className="stagger grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {shown.map((s) => {
              const locked = needsReferral(s.service);
              return (
                <li key={s.id} className="flex flex-col gap-3 rounded-3xl border border-line p-4">
                  <div className="flex items-start justify-between gap-2">
                    <p className="tabular text-2xl font-semibold tracking-[-0.02em]">{time(s.start)}</p>
                    <StatusPill label={label(s.service)} tone={locked ? "attention" : "good"} />
                  </div>
                  <div className="space-y-1 text-sm text-gray-70">
                    <p className="flex items-center gap-2"><Stethoscope aria-hidden className="size-4" />{cleanName(s.practitioner)}</p>
                    <p className="flex items-center gap-2"><MapPin aria-hidden className="size-4" />{s.location}</p>
                  </div>
                  <Button variant={locked ? "secondary" : "primary"} disabled={locked} onClick={() => setPicked(s)}>
                    {locked ? "Needs a referral" : moving ? "Move here" : "Book this time"}
                  </Button>
                </li>
              );
            })}
          </ul>
        ))}
      {service && !blocked && shown.length > 0 && (
        <p className="text-sm text-gray-70">
          None of these work? <button type="button" onClick={waitlist} className="font-medium text-brand underline-offset-2 hover:underline">Join the {label(service)} waitlist</button>
        </p>
      )}

      <Sheet open={!!picked} onOpenChange={(o) => !o && setPicked(null)} title={moving ? "Move your visit here?" : "Book this time?"} description="You can change or cancel it later.">
        {picked && (
          <div className="space-y-5">
            <Rows>
              <Row label="When">{when(picked.start)}</Row>
              <Row label="Service">{label(picked.service)}</Row>
              <Row label="With">{cleanName(picked.practitioner)}</Row>
              <Row label="Where">{picked.location}</Row>
            </Rows>
            <p className="text-sm text-gray-70">We'll send a confirmation, and a reminder the day before.</p>
            <Button variant="primary" size="lg" className="w-full" disabled={busy} onClick={confirm}>
              {busy ? "Booking…" : moving ? "Move my visit" : "Confirm booking"}
            </Button>
          </div>
        )}
      </Sheet>
    </Page>
  );
}

// ---- Recovery ----------------------------------------------------------------------

const DAY_TONE: Record<Day["status"], { tone: Tone; text: string }> = {
  answered: { tone: "good", text: "Answered" },
  missed: { tone: "bad", text: "Missed" },
  due: { tone: "attention", text: "Open now" },
  upcoming: { tone: "neutral", text: "Upcoming" },
};

export function Timeline({ days, compact = false }: { days: Day[]; compact?: boolean }) {
  if (compact) {
    return (
      <ol aria-label="Daily check-ins" className="flex gap-1.5">
        {days.map((d) => (
          <li key={d.day} title={`Day ${d.day}: ${DAY_TONE[d.status].text}`} className={`h-2 flex-1 rounded-full ${{ answered: "bg-brand", missed: "bg-mark-red", due: "bg-mark-orange", upcoming: "bg-wash" }[d.status]}`}>
            <span className="sr-only">Day {d.day}: {DAY_TONE[d.status].text}</span>
          </li>
        ))}
      </ol>
    );
  }
  return (
    <ol className="stagger divide-y divide-line overflow-hidden rounded-2xl bg-wash">
      {days.map((d) => (
        <li key={d.day} className="flex items-center gap-3 px-4 py-2.5">
          <span className="tabular w-14 shrink-0 font-medium">Day {d.day}</span>
          <span className="flex-1 text-sm text-gray-70">{monthDay(d.opens)}</span>
          <StatusPill label={DAY_TONE[d.status].text} tone={DAY_TONE[d.status].tone} />
        </li>
      ))}
    </ol>
  );
}

export function RecoveryScreen() {
  const { data, error, reload, loading } = useLoad<Recovery>("/recovery");
  const [pain, setPain] = useState(3);
  const [fever, setFever] = useState(false);
  const [note, setNote] = useState("");
  const [result, setResult] = useState<{ text: string; escalated: boolean } | null>(null);
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  const episode = data?.episodes.find((e) => e.status === "active") ?? data?.episodes[0];
  const active = episode?.status === "active";
  const mine = (data?.checkins ?? []).filter((c) => c.episode_id === episode?.id);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    post<{ escalated: boolean; message: string }>("/recovery/checkins", { pain, fever, note })
      .then((r) => {
        setResult({ text: r.message, escalated: r.escalated });
        setNote("");
        reload();
      })
      .catch((err) => toast(err.message, "bad"))
      .finally(() => setBusy(false));
  };

  return (
    <Page wide>
      <PageHeader eyebrow="Recovery" title="How are you feeling today?" lead="A minute a day. Your care team sees anything that needs attention, straight away." />
      {error && <ErrorNote>{error}</ErrorNote>}
      {loading && <ListSkeleton rows={3} />}
      {data && !episode && <EmptyState title="No recovery plan" body="Your care team starts one after a procedure. If you're worried about your recovery, contact them directly." />}
      {episode && (
        <div className="grid gap-6 lg:grid-cols-[1.3fr_1fr]">
          <div className="space-y-6">
            {active ? (
              <Card className="rise-in">
                <form onSubmit={submit} className="space-y-6">
                  <div>
                    <div className="flex items-baseline justify-between">
                      <span className="text-sm font-medium">Pain right now</span>
                      <span className={`tabular text-5xl font-semibold tracking-[-0.03em] ${pain >= 8 ? "text-mark-red" : ""}`}>
                        {pain}
                        <span className="text-xl text-gray-70">/10</span>
                      </span>
                    </div>
                    <input type="range" min={0} max={10} value={pain} onChange={(e) => setPain(+e.target.value)} aria-label="Pain score from 0 to 10" className="mt-3 w-full accent-[var(--brand)]" />
                    <div className="flex justify-between text-xs text-gray-70"><span>None</span><span>Worst imaginable</span></div>
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <span className="text-sm font-medium">Do you have a fever?</span>
                    <div role="group" aria-label="Fever" className="flex rounded-full bg-wash p-1">
                      {[false, true].map((v) => (
                        <button key={String(v)} type="button" aria-pressed={fever === v} onClick={() => setFever(v)} className={`h-9 rounded-full px-5 text-sm transition-colors ${fever === v ? "bg-paper font-semibold shadow-sm" : "text-gray-70"}`}>
                          {v ? "Yes" : "No"}
                        </button>
                      ))}
                    </div>
                  </div>
                  <Field label="Anything else for your care team?" hint="Optional">
                    <textarea value={note} maxLength={500} rows={2} onChange={(e) => setNote(e.target.value)} placeholder="For example: the dressing feels tight" className={`${inputClass} resize-none`} />
                  </Field>
                  <Button type="submit" variant="primary" size="lg" disabled={busy}>
                    {busy ? "Sending…" : "Send check-in"}
                  </Button>
                  {result && <Note tone={result.escalated ? "attention" : "good"}>{result.text}</Note>}
                </form>
              </Card>
            ) : (
              <Note tone="good">You finished this plan. Contact your care team if anything changes.</Note>
            )}
            <section>
              <SectionTitle>Your check-ins</SectionTitle>
              {mine.length === 0 ? (
                <p className="text-[15px] text-gray-70">No check-ins yet.</p>
              ) : (
                <ul className="stagger divide-y divide-line overflow-hidden rounded-2xl bg-wash">
                  {mine.map((c) => (
                    <li key={c.id} className="flex items-start gap-3 px-4 py-3">
                      <span className={`tabular w-12 shrink-0 text-lg font-semibold ${c.answers.pain >= 8 ? "text-mark-red" : ""}`}>{c.answers.pain}/10</span>
                      <div className="min-w-0 flex-1">
                        <p className="text-sm">Fever: {c.answers.fever ? "yes" : "no"}</p>
                        {c.answers.note && <p className="mt-0.5 font-serif text-[15px] italic">“{c.answers.note}”</p>}
                        <p className="text-xs text-gray-70">{ago(c.at)}</p>
                      </div>
                      {c.escalated && <StatusPill label="Sent to your team" tone="attention" />}
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
          <aside className="space-y-4">
            <Card className="rise-in">
              <SectionTitle action={<StatusPill label={active ? "Active" : label(episode.status)} tone={active ? "good" : "neutral"} />}>{label(episode.plan_id)}</SectionTitle>
              <Rows>
                <Row label="Started">{monthDay(episode.started_at)}</Row>
                <Row label="Answered">{episode.adherence.answered} of {episode.adherence.total}</Row>
                <Row label="Missed">{episode.adherence.missed}</Row>
                <Row label="Next">{episode.adherence.next ? `Day ${episode.adherence.next.day}` : "Plan complete"}</Row>
              </Rows>
            </Card>
            <Timeline days={episode.timeline} />
          </aside>
        </div>
      )}
    </Page>
  );
}

// ---- Assistant and inbox ------------------------------------------------------

export function AssistantScreen() {
  return (
    <Page>
      <PageHeader eyebrow="Assistant" title="Just say what you need." lead="It books with the same rules as the Book page, and it can only ever see your own appointments." />
      <Chat />
    </Page>
  );
}

export function Inbox() {
  const { data, error, loading } = useLoad<Message[]>("/messages");
  return (
    <Page>
      <PageHeader eyebrow="Inbox" title="Messages" lead="Confirmations, reminders and updates from your care team." />
      {error && <ErrorNote>{error}</ErrorNote>}
      {loading ? (
        <ListSkeleton rows={4} />
      ) : data?.length === 0 ? (
        <EmptyState title="No messages yet" body="Booking confirmations and recovery check-ins will arrive here." />
      ) : (
        <ul className="stagger space-y-2">
          {data?.map((m) => {
            const [body, ...rest] = m.body.split("\n\n");
            return (
              <li key={m.id} className="rounded-2xl bg-wash px-4 py-3.5">
                <div className="flex items-start gap-3">
                  <Clock aria-hidden className="mt-0.5 size-4 shrink-0 text-gray-70" />
                  <div className="min-w-0 flex-1">
                    <p className="text-[15px] leading-snug">{body}</p>
                    {rest.length > 0 && <p className="mt-1 text-xs text-gray-70">{rest.join(" ")}</p>}
                  </div>
                  <span className="shrink-0 text-xs text-gray-70">{ago(m.at)}</span>
                </div>
              </li>
            );
          })}
        </ul>
      )}
      <Link href="/patient/book" className="inline-flex items-center gap-1.5 text-sm font-medium text-brand">
        Book a visit <ArrowRight aria-hidden className="size-4" />
      </Link>
    </Page>
  );
}
