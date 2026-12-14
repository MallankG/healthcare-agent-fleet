"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { Dialog } from "radix-ui";
import { Check, X } from "lucide-react";

// ---- Buttons ---------------------------------------------------------------

type Variant = "primary" | "secondary" | "ghost" | "danger";

export function buttonClass(variant: Variant = "secondary", size: "sm" | "md" | "lg" = "md") {
  const base =
    "inline-flex shrink-0 items-center justify-center gap-2 rounded-full font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-45";
  const sizes = { sm: "h-8 px-3 text-[13px]", md: "h-10 px-4 text-sm", lg: "h-12 px-6 text-base" }[size];
  const variants: Record<Variant, string> = {
    primary: "bg-brand text-on-brand hover:bg-brand-hover",
    secondary: "border border-line bg-paper text-ink hover:border-gray-70",
    ghost: "text-ink hover:bg-wash",
    danger: "border border-line bg-paper text-mark-red hover:border-mark-red",
  };
  return `${base} ${sizes} ${variants[variant]}`;
}

export function Button({
  variant = "secondary",
  size = "md",
  className = "",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: "sm" | "md" | "lg" }) {
  return <button type="button" {...props} className={`${buttonClass(variant, size)} ${className}`} />;
}

// ---- Status ----------------------------------------------------------------

export type Tone = "neutral" | "progress" | "ai" | "attention" | "good" | "bad" | "info";

const MARKER: Record<Tone, string> = {
  neutral: "bg-gray-70",
  progress: "bg-gray-70 animate-pulse",
  ai: "bg-mark-violet",
  info: "bg-mark-blue",
  attention: "bg-mark-orange",
  good: "bg-mark-green",
  bad: "bg-mark-red",
};

/** Status as words, with a coloured marker. The colour is never the only signal. */
export function StatusPill({ label, tone, className = "" }: { label: string; tone: Tone; className?: string }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border border-line bg-paper px-2.5 py-0.5 text-xs font-medium text-ink ${className}`}
    >
      <span aria-hidden className={`size-1.5 rounded-full ${MARKER[tone]}`} />
      {label}
    </span>
  );
}

/** Marks something an AI agent did or drafted. */
export function AgentTag({ label = "Agent" }: { label?: string }) {
  return (
    <span className="inline-flex items-center gap-1 whitespace-nowrap rounded-full bg-ai-soft px-2 py-0.5 text-[11px] font-medium text-ai">
      <span aria-hidden>✦</span>
      {label}
    </span>
  );
}

// ---- Tabs with counts ------------------------------------------------------

export function Tabs<T extends string>({
  tabs,
  value,
  onChange,
  label,
}: {
  tabs: { id: T; label: string; count?: number }[];
  value: T;
  onChange: (id: T) => void;
  label: string;
}) {
  return (
    <div role="tablist" aria-label={label} className="flex gap-1 overflow-x-auto border-b border-line">
      {tabs.map((tab) => {
        const active = tab.id === value;
        return (
          <button
            key={tab.id}
            role="tab"
            type="button"
            aria-selected={active}
            onClick={() => onChange(tab.id)}
            className={`-mb-px flex shrink-0 items-center gap-1.5 border-b-2 px-3 py-2.5 text-[15px] transition-colors ${
              active ? "border-ink font-semibold text-ink" : "border-transparent text-gray-70 hover:text-ink"
            }`}
          >
            {tab.label}
            {tab.count !== undefined && <span className="tabular text-gray-70">{tab.count}</span>}
          </button>
        );
      })}
    </div>
  );
}

/** Pill chips for filters. */
export function Chips<T extends string>({
  options,
  value,
  onChange,
  label,
}: {
  options: { id: T; label: string; note?: string }[];
  value: T;
  onChange: (id: T) => void;
  label: string;
}) {
  return (
    <div role="group" aria-label={label} className="flex gap-2 overflow-x-auto pb-1 [scrollbar-width:none]">
      {options.map((o) => (
        <button
          key={o.id}
          type="button"
          aria-pressed={o.id === value}
          onClick={() => onChange(o.id)}
          className={`flex h-9 shrink-0 items-center gap-1.5 rounded-full border px-3.5 text-sm transition-colors ${
            o.id === value ? "border-ink bg-ink text-paper" : "border-line bg-paper hover:border-gray-70"
          }`}
        >
          {o.label}
          {o.note && <span className={o.id === value ? "text-paper/70" : "text-gray-70"}>· {o.note}</span>}
        </button>
      ))}
    </div>
  );
}

// ---- Grouped rows (Luma-style form/summary block) ---------------------------

export function Rows({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <dl className={`divide-y divide-line overflow-hidden rounded-2xl bg-wash text-[15px] ${className}`}>{children}</dl>;
}

export function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-[7rem_1fr] gap-x-3 px-4 py-2.5">
      <dt className="text-gray-70">{label}</dt>
      <dd className="min-w-0">{children}</dd>
    </div>
  );
}

// ---- Cards and lists --------------------------------------------------------

export function Card({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <section className={`rounded-3xl border border-line bg-paper p-5 ${className}`}>{children}</section>;
}

export function SectionTitle({ children, action }: { children: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div className="mb-3 flex items-center justify-between gap-3">
      <h2 className="text-lg font-semibold tracking-[-0.01em]">{children}</h2>
      {action}
    </div>
  );
}

/** A big number with a label, for the top of a dashboard. */
export function Stat({ value, label, note }: { value: React.ReactNode; label: string; note?: React.ReactNode }) {
  return (
    <div className="rounded-2xl bg-wash px-4 py-3.5">
      <p className="tabular text-3xl font-semibold leading-none tracking-[-0.02em]">{value ?? "–"}</p>
      <p className="mt-1.5 text-sm text-gray-70">{label}</p>
      {note && <div className="mt-2">{note}</div>}
    </div>
  );
}

// ---- Empty, loading, error -------------------------------------------------

export function EmptyState({ title, body, action }: { title: string; body: string; action?: React.ReactNode }) {
  return (
    <div className="rounded-2xl border border-dashed border-gray-30 px-6 py-12 text-center">
      <p className="text-lg font-semibold">{title}</p>
      <p className="mx-auto mt-1 max-w-sm text-[15px] text-gray-70">{body}</p>
      {action && <div className="mt-5 flex justify-center">{action}</div>}
    </div>
  );
}

export function ListSkeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div aria-busy="true" aria-label="Loading" className="space-y-4">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="flex gap-4">
          <div className="skeleton size-12 shrink-0 rounded-full" />
          <div className="flex-1 space-y-2 py-1">
            <div className="skeleton h-4 w-1/3" />
            <div className="skeleton h-5 w-2/3" />
          </div>
        </div>
      ))}
    </div>
  );
}

export function ErrorNote({ children }: { children: React.ReactNode }) {
  return (
    <p role="alert" className="flex items-start gap-2 rounded-xl border border-line bg-paper px-3.5 py-2.5 text-sm">
      <span aria-hidden className="mt-1.5 size-2 shrink-0 rounded-full bg-mark-red" />
      <span>{children}</span>
    </p>
  );
}

/** A note inside a page: info by default, or attention. */
export function Note({ children, tone = "neutral" }: { children: React.ReactNode; tone?: "neutral" | "attention" | "good" | "ai" }) {
  const styles = {
    neutral: "bg-wash text-ink",
    attention: "bg-wash text-ink",
    good: "bg-brand-soft text-ink",
    ai: "bg-ai-soft text-ink",
  }[tone];
  const dot = { neutral: "bg-gray-70", attention: "bg-mark-orange", good: "bg-mark-green", ai: "bg-mark-violet" }[tone];
  return (
    <p className={`flex items-start gap-2.5 rounded-2xl px-4 py-3 text-sm ${styles}`}>
      <span aria-hidden className={`mt-1.5 size-2 shrink-0 rounded-full ${dot}`} />
      <span className="min-w-0">{children}</span>
    </p>
  );
}

// ---- Page furniture --------------------------------------------------------

export function PageHeader({ title, lead, action, eyebrow }: { title: React.ReactNode; lead?: React.ReactNode; action?: React.ReactNode; eyebrow?: string }) {
  return (
    <div className="rise-in flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
      <div className="min-w-0">
        {eyebrow && <p className="mb-1.5 text-sm text-gray-70">{eyebrow}</p>}
        <h1 className="text-[clamp(1.75rem,3.4vw,2.5rem)] font-semibold leading-[1.05] tracking-[-0.025em]">{title}</h1>
        {lead && <p className="mt-2 max-w-xl text-[15px] text-gray-70">{lead}</p>}
      </div>
      {action}
    </div>
  );
}

export function initialsOf(name: string) {
  return name
    .replace(/^Dr\.\s*/, "")
    .split(/\s+/)
    .filter(Boolean)
    .map((w) => w[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();
}

export function Avatar({ name, className = "size-9 text-xs", tone = "ink" }: { name: string; className?: string; tone?: "ink" | "brand" | "ai" | "bad" }) {
  const tones = {
    ink: "bg-ink text-paper",
    brand: "bg-brand-soft text-brand",
    ai: "bg-ai-soft text-ai",
    bad: "bg-wash text-mark-red",
  }[tone];
  return (
    <span aria-hidden className={`grid shrink-0 place-items-center rounded-full font-semibold ${tones} ${className}`}>
      {initialsOf(name)}
    </span>
  );
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="text-sm font-medium">{label}</span>
      {hint && <span className="ml-2 text-sm text-gray-70">{hint}</span>}
      <div className="mt-1.5">{children}</div>
    </label>
  );
}

export const inputClass =
  "w-full rounded-xl border border-line bg-paper px-3.5 py-2.5 text-[15px] placeholder:text-gray-70 focus:border-ink focus:outline-none";

/** A thin progress bar. Value 0..1. */
export function Meter({ value, tone = "brand", label }: { value: number; tone?: "brand" | "bad" | "attention"; label: string }) {
  const color = { brand: "bg-brand", bad: "bg-mark-red", attention: "bg-mark-orange" }[tone];
  return (
    <div role="meter" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(value * 100)} className="h-1.5 w-full overflow-hidden rounded-full bg-wash">
      <div className={`h-full rounded-full ${color} transition-[width] duration-500 ease-[var(--ease-out-quint)]`} style={{ width: `${Math.max(0, Math.min(1, value)) * 100}%` }} />
    </div>
  );
}

/** On/off switch with a visible label. */
export function Switch({ on, onChange, label }: { on: boolean; onChange: (next: boolean) => void; label: string }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      aria-label={label}
      onClick={() => onChange(!on)}
      className={`relative h-6 w-11 shrink-0 rounded-full transition-colors ${on ? "bg-brand" : "bg-gray-30"}`}
    >
      <span className={`absolute left-0 top-0.5 size-5 rounded-full bg-paper shadow transition-transform duration-200 ease-[var(--ease-spring)] ${on ? "translate-x-[22px]" : "translate-x-0.5"}`} />
    </button>
  );
}

// ---- Sheet: side panel on desktop, bottom sheet on phones -------------------

export function Sheet({
  open,
  onOpenChange,
  title,
  description,
  children,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: string;
  children: React.ReactNode;
}) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/40" />
        <Dialog.Content className="sheet-in fixed inset-x-0 bottom-0 z-50 flex max-h-[88dvh] flex-col rounded-t-3xl bg-paper text-ink shadow-2xl focus:outline-none md:inset-y-3 md:left-auto md:right-3 md:max-h-none md:w-[460px] md:rounded-3xl">
          <div className="flex items-start justify-between gap-4 px-5 pb-3 pt-5">
            <div className="min-w-0">
              <Dialog.Title className="text-xl font-semibold leading-tight">{title}</Dialog.Title>
              {description ? (
                <Dialog.Description className="mt-1 text-sm text-gray-70">{description}</Dialog.Description>
              ) : (
                <Dialog.Description className="sr-only">{title}</Dialog.Description>
              )}
            </div>
            <Dialog.Close className="grid size-9 shrink-0 place-items-center rounded-full hover:bg-wash" aria-label="Close">
              <X className="size-5" />
            </Dialog.Close>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto px-5 pb-6">{children}</div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

// ---- Toast -----------------------------------------------------------------

type ToastState = { id: number; text: string; tone: "good" | "bad" } | null;
const ToastContext = createContext<(text: string, tone?: "good" | "bad") => void>(() => {});

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toast, setToast] = useState<ToastState>(null);
  const timer = useRef<number | undefined>(undefined);
  const seq = useRef(0);

  const show = useCallback((text: string, tone: "good" | "bad" = "good") => {
    window.clearTimeout(timer.current);
    seq.current += 1;
    setToast({ id: seq.current, text, tone });
    timer.current = window.setTimeout(() => setToast(null), 3600);
  }, []);
  useEffect(() => () => window.clearTimeout(timer.current), []);

  return (
    <ToastContext.Provider value={show}>
      {children}
      <div aria-live="polite" className="pointer-events-none fixed inset-x-0 top-4 z-[60] flex justify-center px-4">
        {toast && (
          <p key={toast.id} className="msg-in flex items-center gap-2 rounded-full bg-ink px-4 py-2.5 text-sm font-medium text-paper shadow-lg">
            {toast.tone === "good" ? (
              <Check aria-hidden className="size-4 text-paper" strokeWidth={3} />
            ) : (
              <span aria-hidden className="size-2 rounded-full bg-mark-red" />
            )}
            {toast.text}
          </p>
        )}
      </div>
    </ToastContext.Provider>
  );
}

export const useToast = () => useContext(ToastContext);
