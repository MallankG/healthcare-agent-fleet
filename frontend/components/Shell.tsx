"use client";
import { ReactNode, useEffect, useState } from "react";
import { Session, getSession, initials, signOut } from "../lib/api";

const P = { fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round", strokeLinejoin: "round" } as const;
const PATHS: Record<string, ReactNode> = {
  Overview: <><rect x="3" y="3" width="7" height="9" rx="2" /><rect x="14" y="3" width="7" height="5" rx="2" /><rect x="14" y="12" width="7" height="9" rx="2" /><rect x="3" y="16" width="7" height="5" rx="2" /></>,
  Book: <><rect x="3" y="5" width="18" height="16" rx="3" /><path d="M3 10h18M8 3v4M16 3v4" /></>,
  Recovery: <path d="M3 12h4l3-7 4 14 3-7h4" />,
  Assistant: <><path d="M12 3l1.8 4.7L18.5 9.5 13.8 11.3 12 16l-1.8-4.7L5.5 9.5l4.7-1.8z" /><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z" /></>,
  Messages: <path d="M4 5h16v11H9l-5 4z" />,
  Reviews: <><path d="M9 11l2 2 4-4" /><rect x="4" y="3" width="16" height="18" rx="3" /></>,
  Patients: <><circle cx="9" cy="8" r="3.5" /><path d="M2.5 20c.8-3.5 3.4-5.5 6.5-5.5s5.7 2 6.5 5.5M16 4.5a3.5 3.5 0 010 7M18 14.8c2 .8 3.2 2.6 3.5 5.2" /></>,
  Supply: <><path d="M3 7l9-4 9 4-9 4z" /><path d="M3 7v10l9 4 9-4V7M12 11v10" /></>,
  Fleet: <><circle cx="12" cy="12" r="3" /><circle cx="4.5" cy="6" r="1.8" /><circle cx="19.5" cy="6" r="1.8" /><circle cx="12" cy="21" r="1.8" /><path d="M6 7l3.6 3M18 7l-3.6 3M12 15v4" /></>,
  Audit: <><path d="M6 3h9l4 4v14H6z" /><path d="M14 3v5h5M9 13h7M9 17h5" /></>,
  Logo: <><path d="M12 3v18M3 12h18" /><circle cx="12" cy="12" r="8.5" /></>,
  Shield: <path d="M12 3l8 3v6c0 4.5-3.4 8.2-8 9-4.6-.8-8-4.5-8-9V6z" />,
  Out: <path d="M15 4h4v16h-4M10 8l-4 4 4 4M6 12h10" />,
  Send: <path d="M4 12l16-8-6 16-2.5-6.5z" />,
};

export function Icon({ name, size = 18 }: { name: string; size?: number }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" {...P}>{PATHS[name]}</svg>;
}

const ROLE = { patient: "Patient", clinician: "Clinician", ops: "Operations" };

// The role check here is for navigation only. The backend enforces access on
// every request; hiding a screen is not a security control.
export function Shell({ role, tabs, counts = {}, children }: {
  role: Session["role"];
  tabs: string[];
  counts?: Record<string, number | undefined>;
  children: (tab: string, go: (tab: string) => void, session: Session) => ReactNode;
}) {
  const [session, setSession] = useState<Session | null>(null);
  const [tab, setTab] = useState(tabs[0]);
  useEffect(() => {
    const s = getSession();
    if (!s || s.role !== role) window.location.href = "/";
    else setSession(s);
  }, [role]);
  const go = (t: string) => { setTab(t); window.scrollTo({ top: 0 }); };
  if (!session) return null;
  return (
    <div className="app">
      <aside className="side">
        <a className="logo" href="/"><span className="mark"><Icon name="Logo" size={18} /></span><span>Hygieia</span></a>
        <nav className="nav" aria-label="Sections">
          {tabs.map((t) => (
            <button key={t} aria-current={t === tab ? "page" : undefined} onClick={() => go(t)}>
              <Icon name={t} />{t}
              {!!counts[t] && <span className="count">{counts[t]}</span>}
            </button>
          ))}
        </nav>
        <div className="me">
          <span className="avatar sm">{initials(session.name)}</span>
          <div><strong>{session.name.replace(/ ?\(.*synthetic\)/, "")}</strong><span className="muted small">{ROLE[role]}</span></div>
          <button className="btn ghost sm" onClick={signOut} aria-label="Sign out"><Icon name="Out" size={16} /></button>
        </div>
      </aside>
      <main className="content" key={tab}>{children(tab, go, session)}</main>
    </div>
  );
}

export function Head({ eyebrow, title, sub, action }: { eyebrow?: string; title: ReactNode; sub?: ReactNode; action?: ReactNode }) {
  return (
    <div className="head rise">
      <div>
        {eyebrow && <div className="label">{eyebrow}</div>}
        <h1 className="serif" style={{ marginTop: eyebrow ? 8 : 0 }}>{title}</h1>
        {sub && <p className="muted">{sub}</p>}
      </div>
      {action}
    </div>
  );
}

export function Stat({ label, value, note, tone }: { label: string; value: ReactNode; note?: ReactNode; tone?: "ok" | "warn" | "danger" | "ai" }) {
  return (
    <div className="card stat rise">
      <span className="label">{label}</span>
      <span className="num">{value ?? "–"}</span>
      {note && <span className={`trend ${tone ? `badge ${tone}` : "muted"}`} style={{ alignSelf: "flex-start" }}>{note}</span>}
    </div>
  );
}

export function Ring({ value, max, size = 92, label }: { value: number; max: number; size?: number; label?: string }) {
  const r = size / 2 - 7, c = 2 * Math.PI * r, f = max ? Math.min(1, value / max) : 0;
  return (
    <svg className="ring" width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img" aria-label={label}>
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="currentColor" strokeOpacity=".18" strokeWidth="7" />
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="currentColor" strokeWidth="7" strokeLinecap="round"
        strokeDasharray={`${c * f} ${c}`} transform={`rotate(-90 ${size / 2} ${size / 2})`} />
      <text x="50%" y="50%" textAnchor="middle" dominantBaseline="central" fill="var(--ink)" fontSize={size / 4.2} fontWeight="600">{value}/{max}</text>
    </svg>
  );
}

export function Err({ children }: { children: string }) {
  return children ? <p className="error" role="alert">{children}</p> : null;
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty">{children}</div>;
}
