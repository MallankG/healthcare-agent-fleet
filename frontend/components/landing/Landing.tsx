"use client";

import { useEffect, useRef, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import Lenis from "lenis";
import { useIsNarrow, useReducedMotion } from "@/lib/hooks";
import { Header, type HeaderTheme } from "./Header";
import { Hero } from "./Hero";
import { Problem } from "./Problem";
import { Solution } from "./Solution";
import { Principles, Start } from "./Closing";

gsap.registerPlugin(ScrollTrigger);

export function Landing() {
  const reduced = useReducedMotion();
  const narrow = useIsNarrow();
  const [theme, setTheme] = useState<HeaderTheme>("dark");
  const [scrolled, setScrolled] = useState(false);
  const root = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onScroll = () => {
      setScrolled(window.scrollY > 24);
      // The fixed header takes its colours from whichever scene is under it.
      // Read from layout, not scroll ranges: pinned scenes outlast their own height.
      const under = [...root.current!.querySelectorAll<HTMLElement>("[data-header]")].find((z) => {
        const r = z.getBoundingClientRect();
        return r.top <= 36 && r.bottom > 36;
      });
      if (under) setTheme(under.dataset.header as HeaderTheme);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  // The story only makes sense from the first line.
  useEffect(() => {
    const previous = history.scrollRestoration;
    history.scrollRestoration = "manual";
    window.scrollTo(0, 0);
    return () => {
      history.scrollRestoration = previous;
    };
  }, []);

  // Smooth scrolling drives the scrubbed scenes. Skipped for reduced motion.
  useEffect(() => {
    if (reduced) return;
    const lenis = new Lenis({ lerp: 0.11, wheelMultiplier: 0.9 });
    lenis.on("scroll", ScrollTrigger.update);
    const tick = (t: number) => lenis.raf(t * 1000);
    gsap.ticker.add(tick);
    gsap.ticker.lagSmoothing(0);
    return () => {
      gsap.ticker.remove(tick);
      lenis.destroy();
    };
  }, [reduced]);

  // Pin distances depend on text height, so measure again once fonts load.
  useEffect(() => {
    document.fonts?.ready.then(() => ScrollTrigger.refresh());
  }, []);

  return (
    <div ref={root}>
      <Header theme={theme} scrolled={scrolled} />
      <main>
        <Hero reduced={reduced} />
        <Problem reduced={reduced} narrow={narrow} />
        <Solution reduced={reduced} />
        <Principles />
        <Start />
      </main>
    </div>
  );
}
