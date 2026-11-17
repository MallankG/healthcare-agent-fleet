"use client";
import { ReactNode, useEffect, useState } from "react";
import { Session, getSession, signOut } from "../lib/api";

const TITLES = { patient: "Patient portal", clinician: "Clinician workspace", ops: "Operations command center" };

// The role check here is for navigation only. The backend enforces access on
// every request; hiding a screen is not a security control.
export function Shell({ role, tabs, children }: { role: Session["role"]; tabs: string[]; children: (tab: string) => ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [tab, setTab] = useState(tabs[0]);
  useEffect(() => {
    const s = getSession();
    if (!s || s.role !== role) window.location.href = "/";
    else setSession(s);
  }, [role]);
  if (!session) return null;
  return (
    <>
      <header className="top">
        <strong>Hygieia</strong>
        <span>{TITLES[role]}</span>
        <span className="who">{session.name}</span>
        <button className="secondary" onClick={signOut}>Sign out</button>
      </header>
      <main>
        <nav className="tabs" role="tablist" aria-label="Sections">
          {tabs.map((t) => (
            <button key={t} role="tab" aria-selected={t === tab} onClick={() => setTab(t)}>{t}</button>
          ))}
        </nav>
        {children(tab)}
      </main>
    </>
  );
}

export function Err({ children }: { children: string }) {
  return children ? <p className="error" role="alert">{children}</p> : null;
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="muted">{children}</p>;
}
