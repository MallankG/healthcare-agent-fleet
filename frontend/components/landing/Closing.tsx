"use client";

import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { PRINCIPLES, ROLES } from "./content";
import { Texture } from "./Texture";

/** Scene 4. The rules the system lives by. */
export function Principles() {
  return (
    <section data-header="dark" className="theme-dark relative overflow-hidden bg-night px-6 py-28 text-ink md:px-14">
      <Texture seam />
      <div className="relative z-10 mx-auto max-w-6xl">
        <p className="text-gray-70">How it stays safe</p>
        <h2 className="mt-3 max-w-4xl text-[clamp(2.25rem,6vw,5rem)] font-semibold leading-[0.98] tracking-[-0.03em]" style={{ fontVariationSettings: '"wdth" 85' }}>
          The model proposes. <span className="text-brand-bright">Code decides.</span>
        </h2>
        <div className="mt-14 grid gap-4 md:grid-cols-3">
          {PRINCIPLES.map((p) => (
            <div key={p.n} className="rounded-3xl border border-line bg-paper/40 p-6 backdrop-blur-sm">
              <p className="tabular text-sm text-gray-70">{p.n}</p>
              <h3 className="mt-3 text-xl font-semibold tracking-[-0.01em]">{p.title}</h3>
              <p className="mt-2 text-[15px] leading-relaxed text-gray-70">{p.body}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

/** Scene 5. Pick a seat. */
export function Start() {
  return (
    <section data-header="light" className="theme-light bg-paper px-6 py-28 text-ink md:px-14">
      <div className="mx-auto max-w-6xl">
        <h2 className="max-w-3xl text-[clamp(2rem,4.6vw,3.75rem)] font-semibold leading-[1.02] tracking-[-0.025em]">Care, coordinated. Try it from any seat.</h2>
        <p className="mt-3 max-w-xl text-lg text-gray-70">Everyone in the demo is synthetic. Two weeks of activity are already loaded, so every screen has a story.</p>
        <div className="mt-10 grid gap-4 md:grid-cols-3">
          {ROLES.map((r) => (
            <Link key={r.role} href={`/demo?role=${r.role}`} className="group rounded-3xl border border-line p-6 transition-colors hover:border-ink">
              <p className="text-2xl font-semibold tracking-[-0.02em]">{r.title}</p>
              <p className="mt-2 text-[15px] text-gray-70">{r.line}</p>
              <p className="mt-5 text-sm">{r.who}</p>
              <span className="mt-6 inline-flex items-center gap-1.5 text-sm font-medium text-brand">
                Enter as {r.title.toLowerCase().replace(/s$/, "")}
                <ArrowRight aria-hidden className="size-4 transition-transform group-hover:translate-x-0.5" />
              </span>
            </Link>
          ))}
        </div>
        <p className="mt-16 text-sm text-gray-70">A portfolio project. Synthetic data only; not a medical device, and not an emergency service.</p>
      </div>
    </section>
  );
}
