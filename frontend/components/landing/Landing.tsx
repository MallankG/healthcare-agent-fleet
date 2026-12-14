"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { useGSAP } from "@gsap/react";
import Lenis from "lenis";
import { useIsNarrow, useReducedMotion } from "@/lib/hooks";
import { Header, type HeaderTheme } from "./Header";
import { Hero } from "./Hero";
import { Problem } from "./Problem";
import { Solution } from "./Solution";
import { Principles, Start } from "./Closing";

gsap.registerPlugin(ScrollTrigger, useGSAP);

export function Landing() {
  const reduced = useReducedMotion();
  const narrow = useIsNarrow();
  const [theme, setTheme] = useState<HeaderTheme>("dark");
  const [scrolled, setScrolled] = useState(false);
  const root = useRef<HTMLDivElement>(null);

  const setThemeStable = useCallback((next: HeaderTheme) => setTheme((prev) => (prev === next ? prev : next)), []);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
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

  // The fixed header takes its colours from whichever scene is under it.
  useGSAP(
    () => {
      gsap.utils.toArray<HTMLElement>("[data-header]", root.current).forEach((zone) => {
        ScrollTrigger.create({
          trigger: zone,
          start: "top 36px",
          end: "bottom 36px",
          onToggle: (self) => {
            if (self.isActive) setThemeStable(zone.dataset.header as HeaderTheme);
          },
        });
      });
      document.fonts?.ready.then(() => ScrollTrigger.refresh());
    },
    { scope: root, dependencies: [reduced, narrow], revertOnUpdate: true },
  );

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
