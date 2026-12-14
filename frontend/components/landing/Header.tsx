"use client";

import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { Wordmark } from "@/components/brand/Logo";

export type HeaderTheme = "dark" | "light";

/** Fixed bar that recolours itself to stay legible over each scene. */
export function Header({ theme, scrolled }: { theme: HeaderTheme; scrolled: boolean }) {
  const dark = theme === "dark";
  return (
    <header
      className={`${dark ? "theme-dark" : "theme-light"} ${
        scrolled ? "bg-paper/75 backdrop-blur-md" : "bg-transparent"
      } fixed inset-x-0 top-0 z-50 flex items-center justify-between px-6 py-4 text-ink transition-colors duration-300 md:px-14`}
    >
      <Link href="/" aria-label="Relay, back to the top">
        <Wordmark />
      </Link>
      <Link href="/demo" className="inline-flex h-10 items-center gap-2 rounded-full border border-gray-30 px-4 text-sm font-medium transition-colors hover:border-ink">
        Open the demo
        <ArrowRight aria-hidden className="size-4" />
      </Link>
    </header>
  );
}
