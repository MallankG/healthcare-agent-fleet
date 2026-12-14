"use client";

import { useRef, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { useGSAP } from "@gsap/react";
import { Check, ShieldCheck, Sparkles, UserRoundCheck } from "lucide-react";
import { SCRIPT, STEPS, stepFor, type ScriptMessage } from "./content";

gsap.registerPlugin(ScrollTrigger, useGSAP);
const TOTAL = SCRIPT.length;

/** Scene 3. The same message, handled. Scrolling reveals the exchange one step at a time. */
export function Solution({ reduced }: { reduced: boolean }) {
  const ref = useRef<HTMLElement>(null);
  const [scrolled, setScrolled] = useState(1);
  const count = reduced ? TOTAL : scrolled;

  useGSAP(
    () => {
      if (reduced) return;
      ScrollTrigger.create({
        trigger: ref.current,
        start: "top top",
        end: "+=420%",
        pin: true,
        anticipatePin: 1,
        onUpdate: (self) => {
          const next = Math.min(TOTAL, 1 + Math.floor(self.progress * (TOTAL + 0.6)));
          setScrolled((prev) => (prev === next ? prev : next));
        },
      });
    },
    { scope: ref, dependencies: [reduced], revertOnUpdate: true },
  );

  const step = stepFor(count);
  return (
    <section
      ref={ref}
      data-header="light"
      aria-label="The same message, handled by Relay"
      className={`theme-light flex flex-col bg-paper px-6 pb-6 pt-24 text-ink md:px-14 ${reduced ? "py-24" : "h-svh overflow-hidden"}`}
    >
      <div className="mx-auto flex w-full max-w-6xl min-h-0 flex-1 flex-col">
        <div className="flex flex-wrap items-end justify-between gap-x-10 gap-y-3">
          <h2 className="max-w-2xl text-[clamp(1.6rem,3.2vw,2.6rem)] font-semibold leading-[1.05] tracking-[-0.02em]">
            The same message, with Relay holding the thread.
          </h2>
          <p className="flex items-baseline gap-2 text-gray-70">
            <span className="tabular text-4xl font-bold leading-none text-brand">{count >= 4 ? "1" : "0"}</span>
            <span className="text-sm">people pulled in, only when needed</span>
          </p>
        </div>
        <div className="mt-8 grid min-h-0 flex-1 gap-6 md:grid-cols-[1fr_300px]">
          <ol aria-live="polite" className="flex min-h-0 flex-col justify-end gap-3 overflow-hidden">
            {SCRIPT.slice(0, count).map((m, i) => (
              <Message key={i} message={m} />
            ))}
          </ol>
          <aside aria-label="Where the request is" className="hidden md:block">
            <ol className="space-y-1 rounded-3xl bg-wash p-4">
              {STEPS.map((s, i) => (
                <li key={s} className={`flex items-center gap-3 rounded-2xl px-3 py-2.5 transition-colors ${i === step ? "bg-paper font-semibold" : i < step ? "text-ink" : "text-gray-70"}`}>
                  <span aria-hidden className={`grid size-6 place-items-center rounded-full text-xs ${i < step ? "bg-brand text-on-brand" : i === step ? "bg-ink text-paper" : "border border-gray-30"}`}>
                    {i < step ? <Check className="size-3.5" strokeWidth={3} /> : i + 1}
                  </span>
                  {s}
                </li>
              ))}
            </ol>
            <p className="mt-4 px-2 text-sm text-gray-70">The agent never diagnoses and never decides. It records, applies rules a clinician set, and hands the call to a person.</p>
          </aside>
        </div>
      </div>
    </section>
  );
}

function Message({ message }: { message: ScriptMessage }) {
  if (message.kind === "patient") {
    return (
      <li className="bubble-in ml-auto max-w-[80%]" style={{ "--bubble-origin": "bottom right" } as React.CSSProperties}>
        <p className="rounded-[22px] rounded-br-md bg-ink px-4 py-3 text-[15px] leading-snug text-paper">{message.text}</p>
        <p className="mt-1 text-right text-xs text-gray-70">{message.meta}</p>
      </li>
    );
  }
  if (message.kind === "system" || message.kind === "done") {
    return (
      <li className="rise-in flex items-center justify-center gap-2 py-1 text-center text-[13px] text-gray-70">
        {message.kind === "done" ? <ShieldCheck aria-hidden className="size-4 text-brand" /> : null}
        {message.text}
      </li>
    );
  }
  if (message.kind === "review") {
    return (
      <li className="bubble-in max-w-[85%] rounded-3xl border border-line p-4">
        <p className="flex items-center gap-2 text-xs font-medium text-gray-70">
          <span aria-hidden className="size-1.5 rounded-full bg-mark-red" />
          Clinical escalation · {message.meta}
        </p>
        <p className="mt-1.5 text-[15px] font-semibold">{message.text}</p>
      </li>
    );
  }
  if (message.kind === "clinician") {
    return (
      <li className="bubble-in flex max-w-[85%] items-start gap-2.5">
        <span aria-hidden className="grid size-8 shrink-0 place-items-center rounded-full bg-brand-soft text-brand">
          <UserRoundCheck className="size-4" />
        </span>
        <div>
          <p className="rounded-[22px] rounded-tl-md bg-wash px-4 py-3 font-serif text-[15px] leading-snug">{message.text}</p>
          <p className="mt-1 text-xs text-gray-70">{message.meta}, a human</p>
        </div>
      </li>
    );
  }
  return (
    <li className="bubble-in flex max-w-[85%] items-start gap-2.5">
      <span aria-hidden className="grid size-8 shrink-0 place-items-center rounded-full bg-ai-soft text-ai">
        <Sparkles className="size-4" />
      </span>
      <div>
        <p className="rounded-[22px] rounded-tl-md bg-ai-soft px-4 py-3 text-[15px] leading-snug">{message.text}</p>
        <p className="mt-1 text-xs text-gray-70">{message.meta}</p>
      </div>
    </li>
  );
}
