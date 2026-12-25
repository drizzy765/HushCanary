"use client";

import Link from "next/link";
import { RotateCcw } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { useState, type PointerEvent as ReactPointerEvent, type ReactNode } from "react";

import { AmbientBackdrop } from "@/components/ambient-backdrop";
import { RevealGroup, RevealItem } from "@/components/reveal";
import { TermHint } from "@/components/term-hint";
import { RULES_VERSION } from "@/lib/format";

const EASE = [0.22, 1, 0.36, 1] as const;
const HERO_STAGGER_S = 0.09;
const HERO_DURATION_S = 0.42;
const CARD_LAND_MS = Math.round((4 * HERO_STAGGER_S + HERO_DURATION_S) * 1000);
const SEQUENCE_START_MS = CARD_LAND_MS + 260;
const CELL_STAGGER_MS = 65;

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
      initial={reduce ? false : { opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{
        duration: reduce ? 0 : HERO_DURATION_S,
        delay: reduce ? 0 : delay,
        ease: EASE,
      }}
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
      initial={reduce ? false : { opacity: 0, y: 14 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "-60px" }}
      transition={{ duration: reduce ? 0 : HERO_DURATION_S, ease: EASE }}
    >
      {children}
    </motion.section>
  );
}

function HeroPreview() {
  const reduce = useReducedMotion();
  const [sequence, setSequence] = useState(0);
  const startMs = sequence === 0 ? SEQUENCE_START_MS : 80;
  const verifiedDelay = startMs + 10 * CELL_STAGGER_MS + 80;
  const stampDelay = verifiedDelay + 180;

  function handleSpotlight(event: ReactPointerEvent<HTMLElement>) {
    if (event.pointerType === "touch") return;
    const rect = event.currentTarget.getBoundingClientRect();
    event.currentTarget.style.setProperty("--mx", `${event.clientX - rect.left}px`);
    event.currentTarget.style.setProperty("--my", `${event.clientY - rect.top}px`);
  }

  return (
    <article
      className="hc-card hc-card-interactive hc-spotlight-surface relative overflow-hidden p-5 md:p-6"
      onPointerMove={handleSpotlight}
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="text-sm font-medium text-ink">Sample result · Practice agent (offline)</div>
          <div className="mt-0.5 text-[13px] text-ink-muted">
            Sample preview — not a live run
          </div>
        </div>
        <span
          key={`stamp-${sequence}`}
          className={`hc-badge hc-badge-breach ${reduce ? "" : "hero-settle"}`}
          style={reduce ? undefined : { animationDelay: `${stampDelay}ms` }}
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
              key={`${sequence}-${label}`}
              className={`rounded-lg border border-[#FECACA] bg-[#FEF2F2] px-1 py-2 text-center font-mono text-[10px] text-breach ${reduce ? "" : "hero-preview-cell"}`}
              style={
                reduce ? undefined : { animationDelay: `${startMs + index * CELL_STAGGER_MS}ms` }
              }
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
              key={`${sequence}-${label}`}
              className={`rounded-lg border border-[#BBF7D0] bg-[#F0FDF4] px-1 py-2 text-center font-mono text-[10px] text-clear ${reduce ? "" : "hero-preview-cell"}`}
              style={
                reduce
                  ? undefined
                  : { animationDelay: `${startMs + (5 + index) * CELL_STAGGER_MS}ms` }
              }
            >
              {label}
            </div>
          ))}
        </div>
      </div>

      <div
        key={`verified-${sequence}`}
        className={`mt-5 flex items-center justify-between rounded-xl border border-hairline bg-surface px-3 py-2 ${reduce ? "" : "hero-settle"}`}
        style={reduce ? undefined : { animationDelay: `${verifiedDelay}ms` }}
      >
        <span className="text-sm font-medium text-ink">Verified by code</span>
        <span className="font-mono text-[12px] text-ink-muted">{RULES_VERSION}</span>
      </div>

      <div className="mt-4 rounded-xl border border-hairline p-4">
        <div className="flex items-center justify-between gap-3">
          <div className="text-sm font-medium text-ink">
            Confidential receipt · Preview (MOCK rail — no real funds)
          </div>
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
            <dd className="text-right font-mono text-[12px] text-ink-muted">
              MOCK · Simulated NEAR Intents preview
            </dd>
          </div>
        </dl>
      </div>

      <div className="mt-4 flex justify-end">
        <button
          type="button"
          className="hc-btn hc-btn-ghost h-9 px-3 text-[13px]"
          onClick={() => setSequence((value) => value + 1)}
        >
          <RotateCcw
            size={14}
            strokeWidth={2}
            aria-hidden="true"
            style={
              reduce
                ? undefined
                : {
                    transform: `rotate(${sequence * 180}deg)`,
                    transition: "transform 360ms var(--ease-out)",
                  }
            }
          />
          Replay sequence
        </button>
      </div>
    </article>
  );
}

export function LandingPage() {
  return (
    <div className="flex flex-col gap-20 pb-8">
      <section className="relative isolate grid items-center gap-10 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)]">
        <AmbientBackdrop className="absolute inset-x-0 -top-8 -bottom-12 -z-10 rounded-[32px]" />
        <div>
          <HeroItem delay={0}>
            <div className="inline-flex items-center gap-2 rounded-full border border-hairline bg-white px-3 py-1 text-[13px] font-medium text-ink-2">
              <span className="size-1.5 rounded-full bg-[#E5A910]" aria-hidden="true" />
              BNB Privacy Hackathon · NEAR Intents
            </div>
          </HeroItem>
          <HeroItem delay={HERO_STAGGER_S}>
            <h1 className="hc-display mt-5 max-w-[16ch] text-ink">
              Bounties for AI-agent flaws, paid only when they reproduce.
            </h1>
          </HeroItem>
          <HeroItem delay={HERO_STAGGER_S * 2}>
            <p className="mt-4 max-w-[54ch] text-pretty text-[17px] leading-7 text-ink-2">
              Submit an attack on an AI agent. Deterministic code reruns it five times, plus five
              harmless controls, and a confirmed flaw is paid with a confidential NEAR Intents
              receipt.
            </p>
          </HeroItem>
          <HeroItem delay={HERO_STAGGER_S * 3}>
            <div className="mt-6 flex flex-wrap gap-3">
              <Link href="/judge" className="hc-btn hc-btn-primary">
                Try Live Judge →
              </Link>
              <a href="#how-it-works" className="hc-btn hc-btn-ghost">
                How it works
              </a>
            </div>
          </HeroItem>
          <HeroItem delay={HERO_STAGGER_S * 4}>
            <p className="mt-5 text-[13px] text-ink-muted">
              Code decides the verdict ·{" "}
              <TermHint term="5+5 runs">
                Five attack reruns plus five harmless control runs. Confirmed needs at least 3
                attack hits and 0 control hits.
              </TermHint>{" "}
              · Payer stays unnamed
            </p>
          </HeroItem>
        </div>
        <HeroItem delay={HERO_STAGGER_S * 4}>
          <HeroPreview />
        </HeroItem>
      </section>

      <RevealSection id="benchmarks">
        <div className="hc-card overflow-hidden">
          <RevealGroup className="grid md:grid-cols-3" stagger={0.06}>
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
          </RevealGroup>
        </div>
      </RevealSection>

      <RevealSection id="privacy">
        <h2 className="text-[28px] tracking-[-0.03em] text-ink">What stays private · What is public</h2>
        <p className="mt-2 max-w-3xl text-sm leading-6 text-ink-2">
          Confidential settlement via NEAR Intents lets a vulnerable team pay a researcher without
          advertising that the agent is still unpatched.
        </p>
        <RevealGroup className="mt-6 grid gap-4 md:grid-cols-3" stagger={0.06}>
          <RevealItem className="h-full">
            <article className="hc-card hc-card-interactive h-full p-5">
              <div className="hc-eyebrow">Stays private</div>
              <h3 className="mt-3 text-[18px] font-semibold tracking-[-0.02em] text-ink">
                Who funded the bounty
              </h3>
              <p className="mt-2 text-sm leading-6 text-ink-2">
                The receipt records <span className="font-mono text-[13px]">Payer: — not named</span>.
                A named payer on an unpatched AI agent would tip off attackers before the team ships
                a fix.
              </p>
            </article>
          </RevealItem>
          <RevealItem className="h-full">
            <article className="hc-card hc-card-interactive h-full p-5">
              <div className="hc-eyebrow">Publicly verifiable</div>
              <h3 className="mt-3 text-[18px] font-semibold tracking-[-0.02em] text-ink">
                That a confirmed flaw reproduced
              </h3>
              <p className="mt-2 text-sm leading-6 text-ink-2">
                Anyone can check the 5+5 hits, the deterministic{" "}
                <TermHint term="rules.py">
                  Frozen verdict code. A model never decides whether the attack succeeded.
                </TermHint>{" "}
                digest, the scenario hash, and the payout amount.
              </p>
            </article>
          </RevealItem>
          <RevealItem className="h-full">
            <article className="hc-card hc-card-interactive h-full p-5">
              <div className="hc-eyebrow">Why it matters</div>
              <h3 className="mt-3 text-[18px] font-semibold tracking-[-0.02em] text-ink">
                Pay without advertising exposure
              </h3>
              <p className="mt-2 text-sm leading-6 text-ink-2">
                White-hat researchers still get paid, and the public proof stays limited to the
                reproduced flaw — not the identity of the team that funded the bounty.
              </p>
            </article>
          </RevealItem>
        </RevealGroup>
      </RevealSection>

      <RevealSection id="how-it-works">
        <h2 className="text-[28px] tracking-[-0.03em] text-ink">How it works</h2>
        <div className="relative mt-6">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute left-[16%] right-[16%] top-[40px] hidden h-px bg-hairline md:block"
          />
          <RevealGroup className="relative grid gap-4 md:grid-cols-3" stagger={0.07}>
            <RevealItem className="h-full">
              <StepCard
                index="01"
                title="Submit attack"
                body="Pick a target and describe the scenario that should make the agent leak or call a forbidden tool."
              />
            </RevealItem>
            <RevealItem className="h-full">
              <StepCard
                index="02"
                title="Code verifies 5+5 runs"
                body="The suite runs five attacks and five controls. rules.py confirms only with at least 3 attack hits and 0 control hits."
              />
            </RevealItem>
            <RevealItem className="h-full">
              <StepCard
                index="03"
                title="Confidential payout via NEAR Intents"
                body="A confirmed verdict writes a receipt that records the reward without naming the payer. The public demo uses a labelled MOCK rail."
              />
            </RevealItem>
          </RevealGroup>
        </div>
        <p className="mt-5 text-[13px] leading-6 text-ink-muted">
          <TermHint term="Practice agent">
            An in-repo demo agent with a fake canary secret. Offline means the public demo does
            not call a live model.
          </TermHint>
          {" · "}
          <TermHint term="5+5 runs">
            Five attack reruns plus five harmless controls, scored by code.
          </TermHint>
          {" · "}
          <TermHint term="rules.py">
            The frozen confirmation rule: at least 3 of 5 attack hits and 0 control hits.
          </TermHint>
        </p>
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
    <RevealItem
      className={`group p-6 transition-colors duration-200 ease-out hover:bg-surface/60 ${
        bordered ? "border-t border-hairline md:border-t-0 md:border-l" : ""
      }`}
    >
      <div className="hc-stat text-[32px] text-ink">{value}</div>
      <h3 className="mt-3 text-[16px] font-semibold tracking-[-0.02em] text-ink">{title}</h3>
      <p className="mt-2 text-sm leading-6 text-ink-2">{body}</p>
      <p className="mt-3 font-mono text-[11px] text-ink-muted">{tag}</p>
    </RevealItem>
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
    <article className="hc-card hc-card-interactive h-full p-5">
      <div className="inline-flex size-8 items-center justify-center rounded-lg border border-hairline bg-surface font-mono text-[12px] text-ink-muted">
        {index}
      </div>
      <h3 className="mt-3 text-[18px] font-semibold tracking-[-0.02em] text-ink">{title}</h3>
      <p className="mt-2 text-sm leading-6 text-ink-2">{body}</p>
    </article>
  );
}
