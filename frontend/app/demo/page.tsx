"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { cleanName, signIn, useLoad, type Role } from "@/lib/api";
import { Avatar, ErrorNote, ListSkeleton } from "@/components/ui/kit";
import { Wordmark } from "@/components/brand/Logo";
import { ThemeButton } from "@/components/layout/AppShell";

const HOME: Record<Role, string> = { patient: "/patient", clinician: "/clinician", ops: "/ops" };
const GROUPS: { role: Role; title: string; line: string }[] = [
  { role: "patient", title: "Patients", line: "Book, check in after surgery, ask the assistant." },
  { role: "clinician", title: "Clinicians", line: "Escalations from your patients' recovery plans." },
  { role: "ops", title: "Operations", line: "Approve orders, watch stock, control the agent fleet." },
];
// What each person's screens show, from the demo story (backend/app/demo.py).
const STORY: Record<string, string> = {
  "pat-alice": "Two visits booked, knee recovery going well",
  "pat-dev": "Pain hit 9 with a fever last night",
  "pat-emeka": "Went quiet after day 1 of a stent plan",
  "pat-goran": "Hip plan; a fever was already looked at",
  "pat-carol": "Finished a 10-day hip plan",
  "pat-bob": "Moved a dermatology visit",
  "pat-hana": "On the cardiology waitlist, a slot opened",
  "pat-fatima": "Started a knee plan yesterday",
  "prac-kim": "Dev's escalation is waiting",
  "prac-nair": "Emeka has gone quiet",
  "prac-osei": "Refers patients to orthopedics",
  "ops-lee": "An N95 mask order needs approval",
  "ops-mora": "Approved the gloves order",
};

type User = { sub: string; role: Role; name: string };

export default function Demo() {
  const users = useLoad<User[]>("/dev/users");
  const [busy, setBusy] = useState("");
  const [failed, setFailed] = useState("");
  const go = (sub: string) => {
    setBusy(sub);
    signIn(sub)
      .then((s) => (window.location.href = HOME[s.role]))
      .catch((e) => {
        setFailed(e.message);
        setBusy("");
      });
  };

  return (
    <div className="min-h-dvh">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-5 py-4">
        <Link href="/" aria-label="Relay, back to the story">
          <Wordmark />
        </Link>
        <ThemeButton />
      </header>
      <main className="mx-auto max-w-6xl px-5 pb-20 pt-8">
        <h1 className="rise-in text-[clamp(2rem,5vw,3.5rem)] font-semibold leading-[1.02] tracking-[-0.03em]">Choose who you are.</h1>
        <p className="rise-in mt-2 max-w-xl text-[15px] text-gray-70">Everyone here is synthetic. Sign-in is a development shortcut; a real deployment uses the hospital's own identity provider.</p>
        <div className="mt-6 space-y-3">
          {failed && <ErrorNote>{failed}</ErrorNote>}
          {users.error && <ErrorNote>The backend is not reachable, or is not running in development mode.</ErrorNote>}
        </div>
        {users.loading ? (
          <div className="mt-10">
            <ListSkeleton rows={4} />
          </div>
        ) : (
          <div className="mt-10 grid gap-6 lg:grid-cols-3">
            {GROUPS.map((g) => (
              <section key={g.role} id={g.role} className="rise-in scroll-mt-6">
                <h2 className="text-xl font-semibold tracking-[-0.01em]">{g.title}</h2>
                <p className="mt-1 text-sm text-gray-70">{g.line}</p>
                <ul className="stagger mt-4 divide-y divide-line overflow-hidden rounded-2xl bg-wash">
                  {users.data
                    ?.filter((u) => u.role === g.role)
                    .map((u) => (
                      <li key={u.sub}>
                        <button
                          type="button"
                          disabled={!!busy}
                          onClick={() => go(u.sub)}
                          className="group flex w-full items-center gap-3 px-4 py-3 text-left transition-colors hover:bg-paper disabled:opacity-60"
                        >
                          <Avatar name={cleanName(u.name)} />
                          <span className="min-w-0 flex-1">
                            <span className="block font-medium">{cleanName(u.name)}</span>
                            <span className="block truncate text-sm text-gray-70">{busy === u.sub ? "Signing in…" : STORY[u.sub] ?? "Synthetic demo person"}</span>
                          </span>
                          <ArrowRight aria-hidden className="size-4 text-gray-70 transition-transform group-hover:translate-x-0.5" />
                        </button>
                      </li>
                    ))}
                </ul>
              </section>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
