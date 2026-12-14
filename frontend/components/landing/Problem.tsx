"use client";

import { useRef, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { useGSAP } from "@gsap/react";
import { CRACKS, LANES } from "./content";
import { Texture } from "./Texture";

gsap.registerPlugin(ScrollTrigger, useGSAP);

/**
 * Scene 2. Today's version: as you scroll, the things nobody owns pile up in
 * three places. Pinned on desktop; on phones and with reduced motion the full
 * pile is shown at once.
 */
export function Problem({ reduced, narrow }: { reduced: boolean; narrow: boolean }) {
  const ref = useRef<HTMLElement>(null);
  const [scrolled, setScrolled] = useState(0);
  const still = reduced || narrow;
  const count = still ? CRACKS.length : scrolled;

  useGSAP(
    () => {
      if (still) return;
      ScrollTrigger.create({
        trigger: ref.current,
        start: "top top",
        end: "+=220%",
        pin: true,
        anticipatePin: 1,
        onUpdate: (self) => {
          const next = Math.min(CRACKS.length, Math.floor(self.progress * (CRACKS.length + 0.8)));
          setScrolled((prev) => (prev === next ? prev : next));
        },
      });
    },
    { scope: ref, dependencies: [still], revertOnUpdate: true },
  );

  return (
    <section
      ref={ref}
      data-header="dark"
      aria-label="What happens today"
      className={`theme-dark relative overflow-hidden bg-night px-6 text-ink md:px-14 ${still ? "py-24" : "flex h-svh flex-col justify-center py-20"}`}
    >
      <Texture variant="quiet" seam />
      <div className="relative z-10 mx-auto w-full max-w-6xl">
        <div className="flex flex-wrap items-end justify-between gap-x-10 gap-y-4">
          <h2 className="max-w-2xl text-[clamp(1.75rem,3.6vw,3rem)] font-semibold leading-[1.04] tracking-[-0.02em]">
            Today, it falls between the cracks.
          </h2>
          <p className="flex items-baseline gap-2 text-gray-70" aria-live="polite">
            <span className="tabular text-5xl font-bold leading-none text-mark-red">{count}</span>
            <span className="text-sm">things nobody owns</span>
          </p>
        </div>
        <div className="mt-10 grid gap-4 md:grid-cols-3">
          {LANES.map((lane, i) => (
            <div key={lane} className="rounded-3xl border border-line bg-paper/40 p-4 backdrop-blur-sm">
              <p className="px-1 pb-3 text-sm font-medium text-gray-70">{lane}</p>
              <ul className="min-h-[15rem] space-y-2.5">
                {CRACKS.map((c, idx) =>
                  c.lane === i && idx < count ? (
                    <li
                      key={c.title}
                      className="bubble-in rounded-2xl border border-line bg-wash px-4 py-3"
                      style={{ rotate: `${((idx * 37) % 5) - 2}deg` } as React.CSSProperties}
                    >
                      <p className="font-medium">{c.title}</p>
                      <p className="text-sm text-gray-70">{c.meta}</p>
                    </li>
                  ) : null,
                )}
              </ul>
            </div>
          ))}
        </div>
        <p className="mt-8 max-w-xl text-lg text-gray-70">Nobody here is careless. The work is just spread across phones, inboxes and memory, with no one holding the thread.</p>
      </div>
    </section>
  );
}
