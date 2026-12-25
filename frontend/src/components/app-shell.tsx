"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";

import { ServerStatusProvider, ServerWakePill } from "@/components/server-status";
import { GITHUB_URL } from "@/lib/format";

const NAV = [
  { href: "/", index: "01", label: "Try it live", match: (path: string) => path === "/" || path.startsWith("/judge") },
  { href: "/benchmarks", index: "02", label: "Benchmarks", match: (path: string) => path.startsWith("/benchmarks") },
  { href: "/how-it-works", index: "03", label: "How it works", match: (path: string) => path.startsWith("/how-it-works") },
];

function NavLinks({
  pathname,
  onNavigate,
}: {
  pathname: string;
  onNavigate?: () => void;
}) {
  return (
    <nav className="hc-rail-nav mt-11 flex flex-col gap-1" aria-label="Primary">
      {NAV.map((item) => {
        const active = item.match(pathname);
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={active ? "page" : undefined}
            onClick={onNavigate}
          >
            <span className="font-mono text-[11px] text-ink-faint">{item.index}</span>
            {item.label}
          </Link>
        );
      })}
      <a href={GITHUB_URL} target="_blank" rel="noreferrer" onClick={onNavigate}>
        <span className="font-mono text-[11px] text-ink-faint">04</span>
        GitHub ↗
      </a>
    </nav>
  );
}

function RunLedger() {
  const rows = [
    ["attack runs", "5"],
    ["confirm at", "≥ 3 hits"],
    ["control runs", "5"],
    ["control hits", "0"],
    ["decided by", "code"],
  ];
  return (
    <div className="hc-rail-ledger">
      <div className="hc-eyebrow mb-2">Run ledger</div>
      {rows.map(([label, value]) => (
        <div
          key={label}
          className="flex justify-between border-b border-dashed border-hairline py-1.5 font-mono text-[11.5px] text-ink-rail"
        >
          <span>{label}</span>
          <b className="font-medium text-ink">{value}</b>
        </div>
      ))}
      <div className="mt-4">
        <ServerWakePill />
      </div>
    </div>
  );
}

function Brand({ size = 30 }: { size?: number }) {
  return (
    <Link href="/" className="flex items-center gap-2.5 text-ink">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src="/brand/hushcanary-mark.svg" alt="" width={size} height={size} />
      <span className="hc-brand text-[17px] font-semibold tracking-[-0.03em]">HushCanary</span>
    </Link>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [openForPath, setOpenForPath] = useState<string | null>(null);
  const open = openForPath === pathname;
  const drawerId = useId();
  const closeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpenForPath(null);
    };
    document.addEventListener("keydown", onKey);
    closeRef.current?.focus();
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  const closeMenu = () => setOpenForPath(null);

  return (
    <ServerStatusProvider>
      <div className="hc-shell">
        <aside className="hc-rail">
          <Brand />
          <NavLinks pathname={pathname} />
          <RunLedger />
        </aside>
        <div className="hc-mobilebar">
          <Brand size={26} />
          <div className="flex items-center gap-3">
            <ServerWakePill compact />
            <button
              type="button"
              className="rounded-control border border-hairline-strong px-2.5 py-1.5 text-sm text-ink"
              aria-label="Open navigation"
              aria-expanded={open}
              aria-controls={drawerId}
              onClick={() => setOpenForPath(pathname)}
            >
              Menu
            </button>
          </div>
        </div>
        {open ? (
          <div className="fixed inset-0 z-40 lg:hidden">
            <button
              type="button"
              className="absolute inset-0 bg-[#090E1A]/70"
              aria-label="Close navigation"
              onClick={closeMenu}
            />
            <div
              id={drawerId}
              role="dialog"
              aria-modal="true"
              aria-label="Navigation"
              className="absolute inset-y-0 left-0 flex w-[min(86vw,320px)] flex-col bg-rail p-6"
            >
              <div className="mb-6 flex items-center justify-between">
                <Brand size={26} />
                <button
                  ref={closeRef}
                  type="button"
                  className="text-sm text-ink-muted"
                  onClick={closeMenu}
                >
                  Close
                </button>
              </div>
              <NavLinks pathname={pathname} onNavigate={closeMenu} />
              <div className="mt-auto">
                <RunLedger />
              </div>
            </div>
          </div>
        ) : null}
        <div className="hc-main flex min-h-dvh flex-col">
          <div className="flex-1">{children}</div>
          <footer className="mt-12 flex min-h-12 flex-wrap items-center justify-between gap-3 border-t border-hairline py-4 text-[12px] text-ink-muted">
            <span>HushCanary · BNB Privacy Hackathon — NEAR Intents track</span>
            <span>Demo payouts use the MOCK rail — no real funds.</span>
            <a href={GITHUB_URL} className="hover:text-ink">
              GitHub
            </a>
          </footer>
        </div>
      </div>
    </ServerStatusProvider>
  );
}

export function PageTop({
  eyebrow,
  rules = "rules.py:11f1b0b8b9fd",
}: {
  eyebrow: string;
  rules?: string;
}) {
  return (
    <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
      <div className="hc-eyebrow">{eyebrow}</div>
      <div className="font-mono text-[12px] text-ink-muted">{rules}</div>
    </div>
  );
}
