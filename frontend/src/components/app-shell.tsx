"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useId, useState, type ReactNode } from "react";

import { HushWingMark } from "@/components/hush-wing-mark";
import { ServerStatusProvider, ServerWakePill } from "@/components/server-status";
import { GITHUB_BLOB, GITHUB_URL, RULES_VERSION } from "@/lib/format";

const NAV = [
  { href: "/judge", label: "Live Judge", match: (path: string) => path.startsWith("/judge") },
  { href: "/runs", label: "Runs", match: (path: string) => path.startsWith("/runs") },
  {
    href: "/receipts",
    label: "Receipts",
    match: (path: string) => path.startsWith("/receipts"),
  },
  { href: "/benchmarks", label: "Benchmarks", match: (path: string) => path.startsWith("/benchmarks") },
  { href: "/#how-it-works", label: "How it works", match: () => false },
];

function Brand() {
  return (
    <Link href="/" className="flex items-center gap-2.5 text-ink no-underline">
      <HushWingMark size={28} className="hc-wing shrink-0" />
      <span className="hc-brand text-[17px] font-semibold tracking-[-0.03em]">HushCanary</span>
    </Link>
  );
}

function NavLinks({
  pathname,
  onNavigate,
  stacked = false,
}: {
  pathname: string;
  onNavigate?: () => void;
  stacked?: boolean;
}) {
  return (
    <nav
      className={stacked ? "flex flex-col gap-1" : "hc-nav-links"}
      aria-label="Primary"
    >
      {NAV.map((item) => {
        const active = item.match(pathname);
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={active ? "page" : undefined}
            onClick={onNavigate}
            className={stacked ? "rounded-lg px-3 py-2 text-sm font-medium text-ink-2" : undefined}
          >
            {item.label}
          </Link>
        );
      })}
      <a
        href={GITHUB_URL}
        target="_blank"
        rel="noreferrer"
        onClick={onNavigate}
        className={stacked ? "rounded-lg px-3 py-2 text-sm font-medium text-ink-2" : "hc-nav-github"}
      >
        GitHub ↗
      </a>
    </nav>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [openForPath, setOpenForPath] = useState<string | null>(null);
  const open = openForPath === pathname;
  const drawerId = useId();
  const landing = pathname === "/";
  const judge = pathname.startsWith("/judge");

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpenForPath(null);
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <ServerStatusProvider>
      <div
        className="hc-shell"
        data-page={landing ? "landing" : "app"}
        data-surface={judge ? "judge" : "default"}
      >
        <header
          className="hc-nav"
          style={{
            background: "rgba(255, 255, 255, 0.92)",
            backdropFilter: "blur(12px) saturate(1.2)",
            WebkitBackdropFilter: "blur(12px) saturate(1.2)",
            borderBottom: "1px solid var(--hairline)",
          }}
        >
          <div className="hc-nav-inner">
            <Brand />
            <NavLinks pathname={pathname} />
            <div className="hc-nav-right">
              <div className="hidden sm:block">
                <ServerWakePill />
              </div>
              <div className="sm:hidden">
                <ServerWakePill compact />
              </div>
              <Link href="/judge" className="hc-btn hc-btn-primary hc-nav-cta h-10 px-4 text-sm">
                Try Live Judge →
              </Link>
              <button
                type="button"
                className="rounded-lg border border-hairline px-2.5 py-1.5 text-sm text-ink min-[901px]:hidden"
                aria-label="Open navigation"
                aria-expanded={open}
                aria-controls={drawerId}
                onClick={() => setOpenForPath(open ? null : pathname)}
              >
                Menu
              </button>
            </div>
          </div>
        </header>
        {open ? (
          <div
            id={drawerId}
            className="border-b border-hairline bg-white px-4 py-3 min-[901px]:hidden"
          >
            <NavLinks pathname={pathname} stacked onNavigate={() => setOpenForPath(null)} />
            <Link
              href="/judge"
              className="hc-btn hc-btn-primary mt-3 w-full"
              onClick={() => setOpenForPath(null)}
            >
              Try Live Judge →
            </Link>
          </div>
        ) : null}
        <div className="hc-main">{children}</div>
        <footer className="border-t border-hairline bg-white">
          <div className="mx-auto flex w-[min(100%-32px,1180px)] flex-wrap items-center justify-between gap-4 py-6 text-[13px] text-ink-muted">
            <Link href="/" className="flex items-center gap-2 text-ink no-underline">
              <HushWingMark size={20} />
              <span className="hc-brand font-semibold">HushCanary</span>
            </Link>
            <div className="flex flex-wrap items-center gap-4">
              <Link href="/judge" className="hover:text-ink">
                Live Judge
              </Link>
              <Link href="/runs" className="hover:text-ink">
                Runs
              </Link>
              <Link href="/receipts" className="hover:text-ink">
                Receipts
              </Link>
              <Link href="/benchmarks" className="hover:text-ink">
                Benchmarks
              </Link>
              <a href={GITHUB_URL} target="_blank" rel="noreferrer" className="hover:text-ink">
                GitHub ↗
              </a>
            </div>
            <span>Demo uses labelled MOCK payout rail — no real funds move.</span>
          </div>
        </footer>
      </div>
    </ServerStatusProvider>
  );
}

export function PageTop({
  eyebrow,
  rules = RULES_VERSION,
}: {
  eyebrow: string;
  rules?: string;
}) {
  return (
    <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
      <div className="hc-eyebrow">{eyebrow}</div>
      <a
        href={`${GITHUB_BLOB}/app/verdict/rules.py`}
        target="_blank"
        rel="noreferrer"
        className="font-mono text-[12px] text-ink-muted hover:text-ink"
      >
        {rules}
      </a>
    </div>
  );
}
