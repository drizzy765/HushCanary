"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { AnimatePresence, MotionConfig, motion, useReducedMotion } from "motion/react";
import { Menu, X } from "lucide-react";
import { useEffect, useId, useState, type ReactNode } from "react";

import { HushWingMark } from "@/components/hush-wing-mark";
import { ServerStatusProvider, ServerWakePill } from "@/components/server-status";
import { ThemeToggle } from "@/components/theme-toggle";
import { GITHUB_BLOB, GITHUB_URL, RULES_VERSION } from "@/lib/format";

const NAV = [
  { href: "/judge", label: "Live Judge", match: (path: string) => path.startsWith("/judge") },
  { href: "/benchmarks", label: "Benchmarks", match: (path: string) => path.startsWith("/benchmarks") },
  { href: "/runs", label: "Runs", match: (path: string) => path.startsWith("/runs") },
  {
    href: "/receipts",
    label: "Receipts",
    match: (path: string) => path.startsWith("/receipts"),
  },
  { href: "/how-it-works", label: "How it works", match: (path: string) => path.startsWith("/how-it-works") },
];

function Brand() {
  return (
    <Link href="/" className="group flex items-center gap-2.5 text-ink no-underline">
      <HushWingMark
        size={28}
        className="hc-wing shrink-0 transition-transform duration-200 ease-out group-hover:-rotate-3 group-hover:scale-[1.04]"
      />
      <span className="hc-brand whitespace-nowrap text-[17px] font-semibold tracking-[-0.02em]">HushCanary</span>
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
            className={stacked ? "hc-drawer-link" : undefined}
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
        className={stacked ? "hc-drawer-link" : "hc-nav-github"}
      >
        GitHub ↗
      </a>
    </nav>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [openForPath, setOpenForPath] = useState<string | null>(null);
  const [scrolled, setScrolled] = useState(false);
  const reduce = useReducedMotion();
  const open = openForPath === pathname;
  const drawerId = useId();
  const landing = pathname === "/";
  const judge = pathname.startsWith("/judge");

  useEffect(() => {
    let frame = 0;
    const update = () => {
      frame = 0;
      setScrolled(window.scrollY > 8);
    };
    const onScroll = () => {
      if (!frame) frame = window.requestAnimationFrame(update);
    };
    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      if (frame) window.cancelAnimationFrame(frame);
      window.removeEventListener("scroll", onScroll);
    };
  }, []);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpenForPath(null);
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <MotionConfig reducedMotion="user">
      <ServerStatusProvider>
        <div
          className="hc-shell"
          data-page={landing ? "landing" : "app"}
          data-surface={judge ? "judge" : "default"}
        >
          <header className="hc-nav" data-scrolled={scrolled ? "true" : "false"}>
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
                <ThemeToggle />
                <Link href="/judge" className="hc-btn hc-btn-primary hc-nav-cta h-10 px-4 text-sm">
                  Try Live Judge →
                </Link>
                <button
                  type="button"
                  className="hc-icon-btn min-[901px]:hidden"
                  aria-label={open ? "Close navigation" : "Open navigation"}
                  aria-expanded={open}
                  aria-controls={drawerId}
                  onClick={() => setOpenForPath(open ? null : pathname)}
                >
                  <span className="relative grid size-5 place-items-center">
                    <AnimatePresence initial={false} mode="popLayout">
                      <motion.span
                        key={open ? "close" : "menu"}
                        className="absolute inset-0 grid place-items-center"
                        initial={
                          reduce
                            ? false
                            : { opacity: 0, scale: 0.25, filter: "blur(4px)" }
                        }
                        animate={{ opacity: 1, scale: 1, filter: "blur(0px)" }}
                        exit={
                          reduce
                            ? { opacity: 0 }
                            : { opacity: 0, scale: 0.25, filter: "blur(4px)" }
                        }
                        transition={{ type: "spring", duration: 0.3, bounce: 0 }}
                      >
                        {open ? <X size={18} strokeWidth={2} /> : <Menu size={18} strokeWidth={2} />}
                      </motion.span>
                    </AnimatePresence>
                  </span>
                </button>
              </div>
            </div>
          </header>
          <AnimatePresence initial={false}>
            {open ? (
              <>
                <motion.button
                  key="backdrop"
                  type="button"
                  tabIndex={-1}
                  aria-label="Close navigation"
                  className="fixed inset-0 z-20 bg-ink/15 backdrop-blur-[2px] min-[901px]:hidden"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
                  onClick={() => setOpenForPath(null)}
                />
                <motion.div
                  key="drawer"
                  id={drawerId}
                  className="fixed inset-x-0 top-[var(--hc-nav-height)] z-30 max-h-[calc(100dvh-var(--hc-nav-height))] overflow-y-auto border-b border-hairline bg-[color-mix(in_srgb,var(--pane)_95%,transparent)] shadow-[var(--hc-shadow-hover)] backdrop-blur-xl min-[901px]:hidden"
                  initial={reduce ? false : { height: 0, opacity: 0, y: -8 }}
                  animate={{ height: "auto", opacity: 1, y: 0 }}
                  exit={reduce ? { opacity: 0 } : { height: 0, opacity: 0, y: -8 }}
                  transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
                >
                  <div className="px-4 pb-4 pt-3">
                    <NavLinks pathname={pathname} stacked onNavigate={() => setOpenForPath(null)} />
                    <Link
                      href="/judge"
                      className="hc-btn hc-btn-primary mt-3 w-full"
                      onClick={() => setOpenForPath(null)}
                    >
                      Try Live Judge →
                    </Link>
                  </div>
                </motion.div>
              </>
            ) : null}
          </AnimatePresence>
          <div className="hc-main">{children}</div>
          <footer className="hc-footer">
            <div className="mx-auto flex w-[min(100%-32px,1152px)] flex-wrap items-center justify-between gap-4 py-6 text-[13px] text-ink-muted">
              <Link href="/" className="flex items-center gap-2 text-ink no-underline">
                <HushWingMark size={20} />
                <span className="hc-brand font-semibold">HushCanary</span>
              </Link>
              <div className="flex flex-wrap items-center gap-4">
                <Link href="/judge" className="hc-link text-[13px]">
                  Live Judge
                </Link>
                <Link href="/benchmarks" className="hc-link text-[13px]">
                  Benchmarks
                </Link>
                <Link href="/runs" className="hc-link text-[13px]">
                  Runs
                </Link>
                <Link href="/receipts" className="hc-link text-[13px]">
                  Receipts
                </Link>
                <Link href="/how-it-works" className="hc-link text-[13px]">
                  How it works
                </Link>
                <Link href="/#mcp" className="hc-link text-[13px]">
                  MCP setup
                </Link>
                <a
                  href={GITHUB_URL}
                  target="_blank"
                  rel="noreferrer"
                  className="hc-link text-[13px]"
                >
                  GitHub ↗
                </a>
              </div>
              <span>Demo uses labelled MOCK payout rail — no real funds move.</span>
            </div>
          </footer>
        </div>
      </ServerStatusProvider>
    </MotionConfig>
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
        className="hc-link font-mono text-[12px]"
      >
        {rules}
      </a>
    </div>
  );
}
