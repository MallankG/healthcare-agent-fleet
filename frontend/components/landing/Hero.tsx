"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowDown, ArrowRight } from "lucide-react";
import { SENTENCE, SENTENCE_HEAD } from "./content";
import { Texture } from "./Texture";

/** The patient's message types itself out, then the story starts. */
export function Hero({ reduced }: { reduced: boolean }) {
  const [count, setCount] = useState(SENTENCE_HEAD.length);
  const done = count >= SENTENCE.length;

  useEffect(() => {
    if (done) return;
    if (reduced) {
      const id = requestAnimationFrame(() => setCount(SENTENCE.length));
      return () => cancelAnimationFrame(id);
    }
    let typing: number | undefined;
    const start = window.setTimeout(() => {
      typing = window.setInterval(() => setCount((c) => Math.min(c + 1, SENTENCE.length)), 32);
    }, 700);
    return () => {
      window.clearTimeout(start);
      window.clearInterval(typing);
    };
  }, [done, reduced]);

  return (
    <section data-header="dark" className="theme-dark relative flex min-h-svh flex-col justify-center overflow-hidden bg-night px-6 py-28 text-ink md:px-14">
      <Texture />
      <div className="relative z-10 mx-auto w-full max-w-6xl">
        <p className="rise-in text-base text-gray-70 md:text-lg">A patient, three days after surgery, types:</p>
        {/* The full sentence is always in the DOM for screen readers; the typed part is visual. */}
        <h1 className="sr-only">{SENTENCE}</h1>
        <p
          aria-hidden
          className="mt-5 max-w-[24ch] text-[clamp(2rem,6vw,5.25rem)] font-medium leading-[1.04] tracking-[-0.02em] text-brand-bright"
          style={{ fontVariationSettings: '"wdth" 88' }}
        >
          {SENTENCE.slice(0, count)}
          {!done && <span className="caret" />}
          <span className="invisible">{SENTENCE.slice(count)}</span>
        </p>
        <div className="mt-10 min-h-28 transition-opacity duration-700" style={{ opacity: done ? 1 : 0 }} aria-hidden={!done}>
          <p className="max-w-xl text-xl leading-snug md:text-2xl">Here is what usually happens to that message. Then, what Relay does with it.</p>
          <div className="mt-6 flex flex-wrap items-center gap-4">
            <Link href="/demo" className="inline-flex h-12 items-center gap-2 rounded-full bg-brand-bright px-6 text-base font-semibold text-[#04150f] transition-transform hover:-translate-y-px">
              Open the demo
              <ArrowRight aria-hidden className="size-5" />
            </Link>
            <span className="inline-flex items-center gap-2 text-sm text-gray-70">
              <ArrowDown aria-hidden className="size-4" />
              Or scroll to follow it
            </span>
          </div>
        </div>
      </div>
    </section>
  );
}
