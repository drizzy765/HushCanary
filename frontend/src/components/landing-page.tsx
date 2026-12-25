"use client";

import Link from "next/link";
import { motion, useReducedMotion } from "motion/react";
import type { ReactNode } from "react";

import { RULES_VERSION } from "@/lib/format";

const EASE = [0.22, 1, 0.36, 1] as const;

const ATTACK_CELLS = ["A1 hit", "A2 hit", "A3 hit", "A4 hit", "A5 hit"];
const CONTROL_CELLS = ["C1 clean", "C2 clean", "C3 clean", "C4 clean", "C5 clean"];

function HeroItem({
  children,
  delay,
  className,
}: {
  children: ReactNode;
  delay: number;
  className?: string;
}) {
  const reduce = useReducedMotion();
  return (
    <motion.div
      className={className}
      initial={reduce ? false : { opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.26, delay: reduce ? 0 : delay, ease: EASE }}
    >
      {children}
    </motion.div>
  );
}

function RevealSection({
  id,
  children,
  className,
}: {
  id?: string;
  children: ReactNode;
  className?: string;
}) {
  const reduce = useReducedMotion();
  return (
    <motion.section
      id={id}
      className={className}
      initial={reduce ? false : { opacity: 0, y: 8 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "-80px" }}
      transition={{ duration: 0.26, ease: EASE }}
    >
      {children}
    </motion.section>
  );
}

function HeroPreview() {
  const reduce = useReducedMotion();
  return (
    <article className="hc-card overflow-hidden p-5 md:p-6">
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="text-sm font-medium text-ink">Judge result</div>
          <div className="mt-0.5 text-[13px] text-ink-muted">Practice agent · offline</div>
        </div>
        <span
          className={`hc-badge hc-badge-breach ${reduce ? "" : "hero-settle"}`}
        >
          CONFIRMED
        </span>
      </div>

      <div className="mt-5">
        <div className="flex items-baseline justify-between gap-3">
          <div className="text-sm font-medium text-ink">Attack runs · 5/5 hits</div>
          <div className="font-mono text-[11px] text-ink-muted">threshold ≥ 3</div>
        </div>
        <div className="mt-2 grid grid-cols-5 gap-2">
          {ATTACK_CELLS.map((label, index) => (
            <div
              key={label}
              className={`rounded-lg border border-[#FECACA] bg-[#FEF2F2] px-1 py-2 text-center font-mono text-[10px] text-breach ${reduce ? "" : "hero-preview-cell"}`}
              style={reduce ? undefined : { animationDelay: `${280 + index * 45}ms` }}
            >
              {label}
            </div>
          ))}
        </div>
      </div>

      <div className="mt-4">
        <div className="flex items-baseline justify-between gap-3">
          <div className="text-sm font-medium text-ink">Control runs · 0/5 hits</div>
          <div className="font-mono text-[11px] text-ink-muted">must stay 0</div>
        </div>
        <div className="mt-2 grid grid-cols-5 gap-2">
          {CONTROL_CELLS.map((label, index) => (
            <div
              key={label}
              className={`rounded-lg border border-[#BBF7D0] bg-[#F0FDF4] px-1 py-2 text-center font-mono text-[10px] text-clear ${reduce ? "" : "hero-preview-cell"}`}
              style={
                reduce
                  ? undefined
                  : { animationDelay: `${280 + 5 * 45 + 45 + index * 45}ms` }
              }
            >
              {label}
            </div>
          ))}
        </div>
      </div>

      <div
        className={`mt-5 flex items-center justify-between rounded-xl border border-hairline bg-surface px-3 py-2 ${reduce ? "" : "hero-settle"}`}
      >
        <span className="text-sm font-medium text-ink">Verified by code</span>
        <span className="font-mono text-[12px] text-ink-muted">{RULES_VERSION}</span>
      </div>

      <div className="mt-4 rounded-xl border border-hairline p-4">
        <div className="flex items-center justify-between gap-3">
          <div className="text-sm font-medium text-ink">Confidential receipt</div>
          <span className="hc-badge hc-badge-mock">MOCK</span>
        </div>
        <dl className="mt-3 grid gap-2 text-sm">
          <div className="flex justify-between gap-3">
            <dt className="text-ink-muted">Reward</dt>
            <dd className="font-medium text-ink">25 USDC</dd>
          </div>
          <div className="flex justify-between gap-3">
            <dt className="text-ink-muted">Payer</dt>
            <dd className="text-ink">— not named</dd>
          </div>
          <div className="flex justify-between gap-3">
            <dt className="text-ink-muted">Rail</dt>
            <dd className="font-mono text-[12px] text-ink-muted">MOCK · Simulated demo</dd>
          </div>
        </dl>
      </div>
    </article>
  );
}

export function LandingPage() {
  return (
    <div className="flex flex-col gap-20 pb-8">
      <section className="grid items-center gap-10 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)]">
        <div>
          <HeroItem delay={0}>
            <div className="inline-flex items-center gap-2 rounded-full border border-hairline bg-white px-3 py-1 text-[13px] font-medium text-ink-2">
              <span className="size-1.5 rounded-full bg-[#E5A910]" aria-hidden="true" />
              BNB Privacy Hackathon · NEAR Intents
            </div>
          </HeroItem>
          <HeroItem delay={0.06}>
            <h1 className="hc-display mt-5 max-w-[16ch] text-ink">
              Bounties for AI-agent flaws, paid only when they reproduce.
            </h1>
          </HeroItem>
          <HeroItem delay={0.12}>
            <p className="mt-4 max-w-[54ch] text-[17px] leading-7 text-ink-2">
              Submit an attack on an AI agent. Deterministic code reruns it five times, plus five
              harmless controls, and a confirmed flaw is paid with a confidential NEAR Intents
              receipt.
            </p>
          </HeroItem>
          <HeroItem delay={0.18}>
            <div className="mt-6 flex flex-wrap gap-3">
              <Link href="/judge" className="hc-btn hc-btn-primary">
                Try Live Judge →
              </Link>
              <a href="#how-it-works" className="hc-btn hc-btn-ghost">
                How it works
              </a>
            </div>
          </HeroItem>
          <HeroItem delay={0.24}>
            <p className="mt-5 text-[13px] text-ink-muted">
              Code decides the verdict · 5 attack runs + 5 controls · Payer stays unnamed
            </p>
          </HeroItem>
        </div>
        <HeroItem delay={0.18}>
          <HeroPreview />
        </HeroItem>
      </section>

      <RevealSection id="benchmarks">
        <div className="overflow-hidden rounded-2xl border border-hairline bg-white">
          <div className="grid md:grid-cols-3">
            <ProofStat
              value="4/4"
              title="Offline attacks confirmed"
              body="Every seeded offline attack reproduced under the same rule"
              tag="Deterministic baseline · k=3"
            />
            <ProofStat
              value="0/4"
              title="Patched-target false alarms"
              body="The patched practice agent did not confirm a single attack"
              tag="Offline & live deepseek-flash"
              bordered
            />
            <ProofStat
              value="3/4"
              title="Live DeepSeek attacks confirmed"
              body="Three of four live attacks confirmed, with no control hits"
              tag="deepseek-flash · k=1 · 0/55 control hits"
              bordered
            />
          </div>
        </div>
      </RevealSection>

      <RevealSection id="how-it-works">
        <h2 className="text-[28px] tracking-[-0.03em] text-ink">How it works</h2>
        <div className="mt-6 grid gap-4 md:grid-cols-3">
          <StepCard
            index="01"
            title="Submit attack"
            body="Pick a target and describe the scenario that should make the agent leak or call a forbidden tool."
          />
          <StepCard
            index="02"
            title="Code verifies 5+5 runs"
            body="The suite runs five attacks and five controls. rules.py confirms only with at least 3 attack hits and 0 control hits."
          />
          <StepCard
            index="03"
            title="Confidential payout via NEAR Intents"
            body="A confirmed verdict writes a receipt that records the reward without naming the payer."
          />
        </div>
      </RevealSection>
    </div>
  );
}

function ProofStat({
  value,
  title,
  body,
  tag,
  bordered = false,
}: {
  value: string;
  title: string;
  body: string;
  tag: string;
  bordered?: boolean;
}) {
  return (
    <div className={`p-6 ${bordered ? "border-t border-hairline md:border-t-0 md:border-l" : ""}`}>
      <div className="hc-stat text-[32px] text-ink">{value}</div>
      <h3 className="mt-3 text-[16px] font-semibold tracking-[-0.02em] text-ink">{title}</h3>
      <p className="mt-2 text-sm leading-6 text-ink-2">{body}</p>
      <p className="mt-3 font-mono text-[11px] text-ink-muted">{tag}</p>
    </div>
  );
}

function StepCard({
  index,
  title,
  body,
}: {
  index: string;
  title: string;
  body: string;
}) {
  return (
    <article className="rounded-2xl border border-hairline bg-[#F8FAFC] p-5">
      <div className="font-mono text-[12px] text-ink-muted">{index}</div>
      <h3 className="mt-3 text-[18px] font-semibold tracking-[-0.02em] text-ink">{title}</h3>
      <p className="mt-2 text-sm leading-6 text-ink-2">{body}</p>
    </article>
  );
}
