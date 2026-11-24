"use client";
import { useCallback, useEffect, useState } from "react";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const KEY = "hygieia.session";

export type Session = { token: string; sub: string; role: "patient" | "clinician" | "ops"; name: string };

// sessionStorage: the token is gone when the tab closes and is never sent
// automatically, so there is no CSRF surface. Production sign-in will hand
// this module a token from the identity provider instead.
export function getSession(): Session | null {
  try {
    return JSON.parse(sessionStorage.getItem(KEY) ?? "null");
  } catch {
    return null;
  }
}

export function signOut() {
  sessionStorage.removeItem(KEY);
  window.location.href = "/";
}

export async function api<T = any>(path: string, init: RequestInit = {}): Promise<T> {
  const session = getSession();
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(session ? { Authorization: `Bearer ${session.token}` } : {}),
      ...init.headers,
    },
  });
  if (res.status === 401) signOut();
  if (res.status === 204) return undefined as T;
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof body.detail === "string" ? body.detail : `Request failed (${res.status})`);
  return body;
}

export const post = <T = any>(path: string, body?: unknown) =>
  api<T>(path, { method: "POST", body: JSON.stringify(body ?? {}) });

export async function signIn(sub: string): Promise<Session> {
  const session = await post<Session>("/dev/login", { sub });
  sessionStorage.setItem(KEY, JSON.stringify(session));
  return session;
}

export function useLoad<T = any>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const reload = useCallback(() => {
    if (!path) return;
    api<T>(path)
      .then((d) => (setData(d), setError("")))
      .catch((e) => setError(e.message));
  }, [path]);
  useEffect(reload, [reload]);
  return { data, error, reload };
}

// Times are shown on the clinic's clock, not the viewer's, so "10:00" means
// the same thing to the patient and the front desk.
const SITE_TZ = process.env.NEXT_PUBLIC_SITE_TZ ?? "America/New_York";
const fmt = (iso: string, o: Intl.DateTimeFormatOptions) => new Date(iso).toLocaleString("en-US", { timeZone: SITE_TZ, ...o });
export const when = (iso: string) =>
  fmt(iso, { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZoneName: "short" });
export const time = (iso: string) => fmt(iso, { hour: "numeric", minute: "2-digit" });
export const dayKey = (iso: string) => new Date(iso).toLocaleDateString("en-CA", { timeZone: SITE_TZ });
export const weekday = (iso: string) => fmt(iso, { weekday: "short" });
export const dayNum = (iso: string) => fmt(iso, { day: "numeric" });
export const longDate = (iso: string) => fmt(iso, { weekday: "long", month: "long", day: "numeric" });
export const ago = (iso: string) => {
  const m = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (m < 1) return "just now";
  if (m < 60) return `${m} min ago`;
  if (m < 1440) return `${Math.round(m / 60)} h ago`;
  return `${Math.round(m / 1440)} d ago`;
};
export const initials = (name: string) =>
  name.replace(/\(.*\)/, "").replace(/^Dr\.\s*/, "").split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join("").toUpperCase();
export const label = (s: string) => s.replace(/-/g, " ").replace(/^\w/, (c) => c.toUpperCase());
