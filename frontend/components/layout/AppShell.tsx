"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { DropdownMenu, Popover } from "radix-ui";
import {
  Bell,
  CalendarPlus,
  ClipboardCheck,
  Cpu,
  HeartPulse,
  House,
  Inbox,
  Laptop,
  Moon,
  Package,
  ScrollText,
  Sparkles,
  Sun,
  Users,
  type LucideIcon,
} from "lucide-react";
import { ago, cleanName, getSession, signOut, useLoad, type Role, type Session } from "@/lib/api";
import { setTheme, useTheme, type ThemeChoice } from "@/lib/hooks";
import { Avatar, ListSkeleton, ToastProvider } from "@/components/ui/kit";
import { Wordmark, Mark } from "@/components/brand/Logo";

type NavItem = { href: string; label: string; icon: LucideIcon };

export const NAV: Record<Role, NavItem[]> = {
  patient: [
    { href: "/patient", label: "Home", icon: House },
    { href: "/patient/book", label: "Book", icon: CalendarPlus },
    { href: "/patient/recovery", label: "Recovery", icon: HeartPulse },
    { href: "/patient/assistant", label: "Assistant", icon: Sparkles },
    { href: "/patient/inbox", label: "Inbox", icon: Inbox },
  ],
  clinician: [
    { href: "/clinician", label: "Queue", icon: ClipboardCheck },
    { href: "/clinician/patients", label: "Patients", icon: Users },
  ],
  ops: [
    { href: "/ops", label: "Home", icon: House },
    { href: "/ops/approvals", label: "Approvals", icon: ClipboardCheck },
    { href: "/ops/supply", label: "Supply", icon: Package },
    { href: "/ops/fleet", label: "Fleet", icon: Cpu },
    { href: "/ops/audit", label: "Audit", icon: ScrollText },
  ],
};

export const ROLE_LABEL: Record<Role, string> = { patient: "Patient", clinician: "Clinician", ops: "Operations" };

function isActive(pathname: string, href: string, all: NavItem[]) {
  if (pathname === href) return true;
  if (!pathname.startsWith(`${href}/`)) return false;
  // A longer sibling (e.g. /ops/supply) wins over its parent (/ops).
  return !all.some((n) => n.href !== href && n.href.startsWith(href) && pathname.startsWith(n.href));
}

/** Read the session after mount (sessionStorage is browser-only), and keep each role in its own section. */
function useSessionFor(role: Role) {
  const [session, setSession] = useState<Session | null | undefined>(undefined);
  useEffect(() => {
    const s = getSession();
    if (!s || s.role !== role) {
      window.location.replace("/demo");
      return;
    }
    const frame = requestAnimationFrame(() => setSession(s));
    return () => cancelAnimationFrame(frame);
  }, [role]);
  return session;
}

export function AppShell({ role, children }: { role: Role; children: React.ReactNode }) {
  const session = useSessionFor(role);
  if (!session) {
    return (
      <div className="mx-auto w-full max-w-3xl px-5 py-24">
        <ListSkeleton rows={4} />
      </div>
    );
  }
  return (
    <ToastProvider>
      <div className="flex min-h-dvh flex-col">
        <p className="bg-brand-soft px-4 py-1.5 text-center text-[13px] text-ink">
          Demo with synthetic people only. Not for real patient information, and not an emergency service.
        </p>
        <TopBar session={session} />
        <main className="flex-1 pb-28 md:pb-16">{children}</main>
        <MobileTabs role={session.role} />
      </div>
    </ToastProvider>
  );
}

function TopBar({ session }: { session: Session }) {
  const pathname = usePathname();
  const nav = NAV[session.role];
  return (
    <header className="sticky top-0 z-40 border-b border-line bg-paper/90 backdrop-blur">
      <div className="mx-auto grid h-16 max-w-6xl grid-cols-[auto_1fr_auto] items-center gap-4 px-5">
        <Link href={NAV[session.role][0].href} aria-label="Relay, home">
          <Wordmark className="hidden sm:inline-flex" />
          <Mark size={34} className="sm:hidden" />
        </Link>
        <nav aria-label="Sections" className="hidden justify-center gap-1 md:flex">
          {nav.map((item) => {
            const active = isActive(pathname, item.href, nav);
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={`flex h-10 items-center gap-2 rounded-full px-3.5 text-[15px] transition-colors ${
                  active ? "bg-wash font-semibold text-ink" : "text-gray-70 hover:text-ink"
                }`}
              >
                <item.icon aria-hidden className="size-4" />
                {item.label}
              </Link>
            );
          })}
        </nav>
        <span className="md:hidden" />
        <div className="flex items-center gap-1.5">
          <ThemeButton />
          <Notifications session={session} />
          <ProfileMenu session={session} />
        </div>
      </div>
    </header>
  );
}

const THEME_ICON: Record<ThemeChoice, LucideIcon> = { light: Sun, dark: Moon, system: Laptop };
const THEME_NEXT: Record<ThemeChoice, ThemeChoice> = { system: "light", light: "dark", dark: "system" };
const THEME_LABEL: Record<ThemeChoice, string> = { system: "Theme: follows your device", light: "Theme: light", dark: "Theme: dark" };

/** Cycles device → light → dark. The icon shows the current choice. */
export function ThemeButton({ className = "hover:bg-wash" }: { className?: string }) {
  const theme = useTheme();
  const Icon = THEME_ICON[theme];
  return (
    <button
      type="button"
      onClick={() => setTheme(THEME_NEXT[theme])}
      aria-label={`${THEME_LABEL[theme]}. Switch to ${THEME_NEXT[theme] === "system" ? "device setting" : THEME_NEXT[theme]}`}
      title={THEME_LABEL[theme]}
      className={`grid size-10 place-items-center rounded-full ${className}`}
    >
      <Icon className="size-[18px]" />
    </button>
  );
}

function Notifications({ session }: { session: Session }) {
  const feed = useLoad<{ id: string; body: string; at: string }[]>("/messages");
  const items = feed.data ?? [];
  const key = `relay.seen.${session.sub}`;
  const [seenAt, setSeenAt] = useState("");
  useEffect(() => {
    let saved = "";
    try {
      saved = localStorage.getItem(key) ?? "";
    } catch {
      /* storage unavailable */
    }
    const frame = requestAnimationFrame(() => setSeenAt(saved));
    return () => cancelAnimationFrame(frame);
  }, [key]);
  const unread = items.filter((n) => n.at > seenAt).length;
  const markRead = () => {
    const now = new Date().toISOString();
    setSeenAt(now);
    try {
      localStorage.setItem(key, now);
    } catch {
      /* storage unavailable */
    }
  };
  return (
    <Popover.Root onOpenChange={(open) => !open && unread > 0 && markRead()}>
      <Popover.Trigger
        aria-label={unread ? `Notifications, ${unread} unread` : "Notifications"}
        className="relative grid size-10 place-items-center rounded-full hover:bg-wash"
      >
        <Bell className="size-[18px]" />
        {unread > 0 && <span aria-hidden className="absolute right-2 top-2 size-2 rounded-full bg-brand-bright ring-2 ring-paper" />}
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content align="end" sideOffset={8} className="sheet-in z-50 max-h-[70vh] w-[min(92vw,380px)] overflow-y-auto rounded-2xl border border-line bg-paper p-2 text-ink shadow-xl">
          <p className="px-3 pb-1 pt-2 text-sm font-semibold">Notifications</p>
          {items.length === 0 ? (
            <p className="px-3 pb-3 pt-1 text-sm text-gray-70">{feed.error || "Nothing yet. Confirmations, reminders and alerts appear here."}</p>
          ) : (
            <ul>
              {items.slice(0, 12).map((n) => (
                <li key={n.id} className="flex items-start gap-2.5 rounded-xl px-3 py-2.5 hover:bg-wash">
                  <span aria-hidden className={`mt-1.5 size-2 shrink-0 rounded-full ${n.at <= seenAt ? "bg-gray-30" : "bg-brand-bright"}`} />
                  <span className="min-w-0">
                    <span className="block text-[14px] leading-snug">{n.body.split("\n\n")[0]}</span>
                    <span className="text-xs text-gray-70">{ago(n.at)}</span>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}

function ProfileMenu({ session }: { session: Session }) {
  const item = "flex cursor-pointer items-center rounded-lg px-3 py-2 text-[15px] outline-none data-[highlighted]:bg-wash";
  const name = cleanName(session.name);
  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger aria-label="Account menu" className="rounded-full">
        <Avatar name={name} />
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content align="end" sideOffset={8} className="sheet-in z-50 w-64 rounded-2xl border border-line bg-paper p-2 text-ink shadow-xl">
          <div className="px-3 pb-2 pt-1.5">
            <p className="text-[15px] font-semibold">{name}</p>
            <p className="text-sm text-gray-70">{ROLE_LABEL[session.role]} · synthetic demo person</p>
          </div>
          <DropdownMenu.Separator className="my-1 h-px bg-line" />
          <DropdownMenu.Item className={item} onSelect={() => signOut("/demo")}>
            Switch person
          </DropdownMenu.Item>
          <DropdownMenu.Item asChild>
            <Link href="/" className={item}>
              Back to the story
            </Link>
          </DropdownMenu.Item>
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}

/** Floating pill tab bar on phones. */
function MobileTabs({ role }: { role: Role }) {
  const pathname = usePathname();
  const nav = NAV[role];
  if (nav.length < 2) return null;
  return (
    <nav aria-label="Sections" className="fixed inset-x-0 bottom-4 z-40 flex justify-center px-4 md:hidden">
      <div className="flex gap-1 rounded-full border border-line bg-paper/95 p-1.5 shadow-lg backdrop-blur">
        {nav.map((item) => {
          const active = isActive(pathname, item.href, nav);
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={active ? "page" : undefined}
              className={`flex h-12 min-w-14 flex-col items-center justify-center rounded-full px-2.5 text-[11px] ${active ? "bg-wash font-semibold text-ink" : "text-gray-70"}`}
            >
              <item.icon aria-hidden className="size-[18px]" />
              {item.label}
            </Link>
          );
        })}
      </div>
    </nav>
  );
}

/** Wraps page content in the centred column. */
export function Page({ children, wide = false }: { children: React.ReactNode; wide?: boolean }) {
  return <div className={`mx-auto w-full space-y-8 px-5 py-8 md:py-12 ${wide ? "max-w-6xl" : "max-w-3xl"}`}>{children}</div>;
}
