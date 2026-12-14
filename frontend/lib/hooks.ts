"use client";
import { useSyncExternalStore } from "react";

// ---- Reduced motion and phone width (Trojan Connect's hooks) -----------------
function media(query: string) {
  return {
    subscribe(cb: () => void) {
      const mq = window.matchMedia(query);
      mq.addEventListener("change", cb);
      return () => mq.removeEventListener("change", cb);
    },
    get: () => window.matchMedia(query).matches,
  };
}
const reduced = media("(prefers-reduced-motion: reduce)");
const narrow = media("(max-width: 767px)");

/** True when the visitor has asked the system to reduce motion. */
export function useReducedMotion() {
  return useSyncExternalStore(reduced.subscribe, reduced.get, () => false);
}

/** True on phone widths. Used to simplify the landing choreography. */
export function useIsNarrow() {
  return useSyncExternalStore(narrow.subscribe, narrow.get, () => false);
}

// ---- Theme: light, dark, or follow the device ------------------------------
export type ThemeChoice = "light" | "dark" | "system";
const THEME_KEY = "relay.theme";
const listeners = new Set<() => void>();

function readChoice(): ThemeChoice {
  try {
    const v = localStorage.getItem(THEME_KEY);
    return v === "light" || v === "dark" ? v : "system";
  } catch {
    return "system";
  }
}

export function setTheme(choice: ThemeChoice) {
  try {
    if (choice === "system") localStorage.removeItem(THEME_KEY);
    else localStorage.setItem(THEME_KEY, choice);
  } catch {
    /* storage unavailable: the choice lasts for this page only */
  }
  if (choice === "system") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = choice;
  listeners.forEach((l) => l());
}

export function useTheme(): ThemeChoice {
  return useSyncExternalStore(
    (cb) => {
      listeners.add(cb);
      return () => listeners.delete(cb);
    },
    readChoice,
    () => "system",
  );
}

/** Inline in <head>: applies a saved choice before first paint, so there is no flash. */
export const THEME_SCRIPT = `try{var t=localStorage.getItem("${THEME_KEY}");if(t==="light"||t==="dark")document.documentElement.dataset.theme=t}catch(e){}`;
