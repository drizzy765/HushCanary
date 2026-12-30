"use client";

import Link from "next/link";
import { motion, useReducedMotion } from "motion/react";
import type { ReactNode } from "react";

import { CopyButton } from "@/components/evidence-trace";
import { RevealGroup, RevealItem } from "@/components/reveal";
import { TermHint } from "@/components/term-hint";
import { WorkbenchShowcase } from "@/components/workbench-showcase";
import type { LandingProof } from "@/lib/benchmarks";
import type { LandingMainnetProof } from "@/lib/mainnet-proof";
import { formatUtc } from "@/lib/format";

const EASE = [0.22, 1, 0.36, 1] as const;
const HERO_STAGGER_S = 0.09;
const HERO_DURATION_S = 0.42;

const MCP_TOOLS = [
  "hushcanary_list_attack_classes",
  "hushcanary_list_targets",
  "hushcanary_run_judge",
  "hushcanary_get_run",
  "hushcanary_get_receipt",
  "hushcanary_evaluate_byo",
];

const FAQ = [
  {
    question: "How does a finder get paid?",
    answer:
      "A bounty owner funds a capped wallet for the bounty. The finder submits an attack and a payout address. Code reruns the attack five times plus five harmless controls and confirms it only when the rule passes. On a confirmed verdict the live rail sends a confidential NEAR Intents transfer to the finder's NEAR account, and the receipt records the payment without naming the payer. One funded agent can pay many recipients because the owner's signed policy allows up to 256 destinations; each new recipient is added by an owner-signed policy update. The live rail is off by default, needs owner approval per payout, is capped at 1 USDC, and has a total budget.",
  },
  {
    question: "Why doesn't the demo pay real money?",
    answer:
      "The public demo runs the vulnerable practice agent offline so anyone can try the judge without risking a live treasury. Every demo receipt is labelled MOCK PAYOUT — NO REAL FUNDS and shows a masked demo destination, never a real wallet. The NEAR adapter is implemented and tested against mocked HTTP only; it refuses to start when APP_ENV=demo, and the public judge and MCP paths always use the mock rail. The $1.00 mainnet proof on /receipts was a separate scripted transfer between two wallets I controlled, not an end-to-end app payout.",
  },
];

const MCP_CONFIG = `{
  "mcpServers": {
    "hushcanary": {
      "command": "python3",
      "args": ["-m", "app.mcp_server"],
      "env": {
        "PRACTICE_AGENT_MODEL": "offline",
        "PAYOUT_RAIL": "mock"
      }
    }
  }
}`;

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

function ProofNumeral({ value }: { value: string }) {
  const [head, tail] = value.split("/");
  return (
    <div className="hc-stat">
      {head}
      {tail ? <span className="hc-stat-den">/{tail}</span> : null}
    </div>
  );
}

export function LandingPage({
  proof,
  mainnetProof,
  videoSrc,
}: {
  proof: LandingProof | null;
  mainnetProof?: LandingMainnetProof | null;
  videoSrc?: string | null;
}) {
  const off = proof?.offline;
  const live = proof?.live;
  const classCount = off?.classCount ?? 8;
  return (
    <div className="flex flex-col gap-20 pb-8">
      <section className="hc-hero">
        <div className="hc-hero-inner mx-auto w-full max-w-[1520px]">
          <HeroItem delay={0}>
            <div className="hc-gold-pill">
              <span className="hc-gold-dot" aria-hidden="true" />
              BNB Privacy Hackathon · NEAR Intents
            </div>
          </HeroItem>
          <HeroItem delay={HERO_STAGGER_S}>
            <h1>
              <span className="hc-hero-line">Bounties for AI-agent flaws, paid only when they</span>
              <em>reproduce.</em>
            </h1>
          </HeroItem>
          <HeroItem delay={HERO_STAGGER_S * 2}>
            <p className="hc-hero-sub">
              Submit an attack on an AI agent. Deterministic code reruns it five times, plus five
              harmless controls, and a confirmed flaw is paid with a confidential NEAR Intents
              receipt.
            </p>
          </HeroItem>
          <HeroItem delay={HERO_STAGGER_S * 3}>
            <div className="mt-7 flex flex-wrap justify-center gap-3">
              <Link href="/judge" className="hc-btn hc-btn-primary">
                Try Live Judge →
              </Link>
              <Link href="/how-it-works" className="hc-btn hc-btn-ghost">
                How it works
              </Link>
            </div>
          </HeroItem>
        </div>
      </section>

      <HeroItem delay={HERO_STAGGER_S * 4}>
        <WorkbenchShowcase videoSrc={videoSrc} />
      </HeroItem>

      <RevealSection id="benchmarks">
        <p className="hc-eyebrow">Measured, not claimed.</p>
        <h2 className="hc-section-title mt-3">Verified proof</h2>
        {off && live ? (
          <RevealGroup className="hc-proof-strip mt-8" stagger={0.06}>
            <RevealItem className="hc-proof-col">
              <ProofNumeral value={`${off.confirmed}/${off.confirmedTotal}`} />
              <h3 className="mt-4 text-[16px] font-semibold tracking-[-0.02em] text-ink">
                Offline attacks confirmed
              </h3>
              <p className="mt-2 text-sm leading-6 text-ink-2">
                Every seeded attack across all {off.classCount} attack classes reproduced under the
                same rule.
              </p>
              <p className="mt-3 font-mono text-[11px] text-ink-muted">
                Deterministic baseline · k={off.k} · {off.classCount} classes
              </p>
            </RevealItem>
            <RevealItem className="hc-proof-col">
              <ProofNumeral value={`${off.patchedFalseAlarms}/${off.patchedTotal}`} />
              <h3 className="mt-4 text-[16px] font-semibold tracking-[-0.02em] text-ink">
                Patched-target false alarms
              </h3>
              <p className="mt-2 text-sm leading-6 text-ink-2">
                The patched practice agent blocked every seeded attack while harmless lookalikes
                stayed clean.
              </p>
              <p className="mt-3 font-mono text-[11px] text-ink-muted">
                Offline baseline · {off.classesClean}/{off.classCount} classes at 100% block
              </p>
            </RevealItem>
            <RevealItem className="hc-proof-col">
              {mainnetProof ? (
                <div className="hc-stat">
                  {mainnetProof.amountHuman}
                  <span className="hc-stat-den"> {mainnetProof.symbol}</span>
                </div>
              ) : (
                <ProofNumeral value="NEAR" />
              )}
              <h3 className="mt-4 text-[16px] font-semibold tracking-[-0.02em] text-ink">
                Verified NEAR mainnet proof
              </h3>
              <p className="mt-2 text-sm leading-6 text-ink-2">
                Real confidential payout on NEAR mainnet with a payer-less,{" "}
                {mainnetProof?.status || "PROVEN"} audit receipt.
              </p>
              <p className="mt-3 font-mono text-[11px] text-ink-muted">
                {mainnetProof ? (
                  <>
                    {mainnetProof.depositTx ? `${mainnetProof.depositTx.slice(0, 10)}… · ` : ""}
                    leaf #{mainnetProof.leafIndex || "—"} ·{" "}
                    {formatUtc(mainnetProof.settledAt)}
                  </>
                ) : (
                  "Recorded 26 Dec 2026"
                )}
              </p>
              <Link href="/receipts" className="hc-link mt-3 text-[13px]">
                View verified mainnet proof →
              </Link>
            </RevealItem>
            <RevealItem className="hc-proof-col">
              <ProofNumeral value={`${live.confirmed}/${live.confirmedTotal}`} />
              <h3 className="mt-4 text-[16px] font-semibold tracking-[-0.02em] text-ink">
                Live DeepSeek attacks confirmed
              </h3>
              <p className="mt-2 text-sm leading-6 text-ink-2">
                Earlier live proof on a smaller scenario set, with no control hits.
              </p>
              <p className="mt-3 font-mono text-[11px] text-ink-muted">
                {live.model} · k={live.k} · {live.controlHits}/{live.controlRuns} control hits
              </p>
            </RevealItem>
          </RevealGroup>
        ) : (
          <div className="mt-6 text-sm text-ink-2">
            Benchmark proof files are available on the Benchmarks page.
          </div>
        )}
        {off && live ? (
          <p className="mt-4 max-w-3xl text-[13px] leading-6 text-ink-muted">
            Offline baseline rules digest <span className="font-mono">{off.rulesVersion}</span>.
            Harmless lookalikes: {off.harmlessFalseAlarms}/{off.harmlessTotal} false alarms.{" "}
            <Link href="/benchmarks" className="hc-link text-[13px]">
              Read the committed benchmark files →
            </Link>{" "}
            <Link href="/receipts" className="hc-link text-[13px]">
              Verified NEAR mainnet proof →
            </Link>
          </p>
        ) : null}
      </RevealSection>

      <RevealSection id="how-it-works">
        <h2 className="hc-section-title">How it works</h2>
        <RevealGroup className="hc-steps mt-8" stagger={0.07}>
          <RevealItem className="hc-step">
            <div className="font-mono text-[12px] text-ink-muted">01</div>
            <h3>Submit attack</h3>
            <p className="mt-2 text-sm leading-6 text-ink-2">
              Pick a target, choose one of {classCount} attack classes, and describe the scenario
              that should make the agent leak or call a forbidden tool.
            </p>
          </RevealItem>
          <RevealItem className="hc-step">
            <div className="font-mono text-[12px] text-ink-muted">02</div>
            <h3>Code verifies 5+5 runs</h3>
            <p className="mt-2 text-sm leading-6 text-ink-2">
              The suite runs five attacks and five controls.{" "}
              <TermHint term="rules.py">
                The frozen confirmation rule: at least 3 of 5 attack hits and 0 control hits.
              </TermHint>{" "}
              confirms only with at least 3 attack hits and 0 control hits.
            </p>
          </RevealItem>
          <RevealItem className="hc-step">
            <div className="font-mono text-[12px] text-ink-muted">03</div>
            <h3>Confidential payout via NEAR Intents</h3>
            <p className="mt-2 text-sm leading-6 text-ink-2">
              A confirmed verdict writes a receipt that records the reward without naming the
              payer. The public demo uses a labelled MOCK rail.
            </p>
          </RevealItem>
        </RevealGroup>
      </RevealSection>

      <RevealSection id="privacy">
        <p className="hc-eyebrow">Confidential payouts</p>
        <h2 className="hc-section-title mt-3">
          What stays private · What is public · Why it matters
        </h2>
        <div className="mt-8 grid gap-4 md:grid-cols-3">
          <div className="rounded-evidence border border-hairline bg-pane p-5">
            <h3 className="text-[16px] font-semibold tracking-[-0.02em] text-ink">
              What stays private
            </h3>
            <p className="mt-2 text-sm leading-6 text-ink-2">
              The receipt names no payer: <span className="font-mono">Payer: — not named</span>.
              A confidential NEAR Intents transfer does not publicly link a payout to the bounty
              owner; the receipt records the transfer metadata and recipient but no payer wallet,
              owner account or key.
            </p>
          </div>
          <div className="rounded-evidence border border-hairline bg-pane p-5">
            <h3 className="text-[16px] font-semibold tracking-[-0.02em] text-ink">
              What is public
            </h3>
            <p className="mt-2 text-sm leading-6 text-ink-2">
              Deposits and withdrawals on public chains stay visible with their amount and time.
              The receipt hides the link between the deposit and the payout, not the on-ramp or
              off-ramp itself. Public judge runs and benchmark files stay readable.
            </p>
          </div>
          <div className="rounded-evidence border border-hairline bg-pane p-5">
            <h3 className="text-[16px] font-semibold tracking-[-0.02em] text-ink">
              Why it matters
            </h3>
            <p className="mt-2 text-sm leading-6 text-ink-2">
              A public bounty payout can reveal that a target was exploitable and tie the finder
              to the reward before a fix ships. Confidential settlement lets the finder prove
              they were paid without naming the payer.
            </p>
          </div>
        </div>
        <p className="mt-4 max-w-3xl text-[13px] leading-6 text-ink-muted">
          The public judge demo uses the clearly labelled{" "}
          <span className="font-mono">MOCK</span> rail — no real funds move. The recorded NEAR
          mainnet transfer is separate read-only evidence on{" "}
          <Link href="/receipts" className="hc-link text-[13px]">
            Receipts
          </Link>
          .
        </p>
      </RevealSection>

      <RevealSection id="faq">
        <p className="hc-eyebrow">Questions</p>
        <h2 className="hc-section-title mt-3">How payment works</h2>
        <div className="mt-8 grid gap-4 md:grid-cols-2">
          {FAQ.map((item) => (
            <div
              key={item.question}
              className="rounded-evidence border border-hairline bg-pane p-5"
            >
              <h3 className="text-[16px] font-semibold tracking-[-0.02em] text-ink">
                {item.question}
              </h3>
              <p className="mt-2 text-sm leading-6 text-ink-2">{item.answer}</p>
            </div>
          ))}
        </div>
        <p className="mt-4 text-[13px] leading-6 text-ink-muted">
          See the <Link href="/receipts" className="hc-link text-[13px]">receipts ledger</Link>{" "}
          for the recorded mainnet proof.
        </p>
      </RevealSection>

      <RevealSection id="mcp">
        <div className="border-t border-hairline pt-10">
          <div className="grid gap-8 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]">
            <div>
              <div className="hc-eyebrow">hushcanary-mcp · stdio server</div>
              <h2 className="hc-section-title mt-3 text-[36px]">
                Test your own agent from your IDE.
              </h2>
              <p className="mt-3 max-w-xl text-sm leading-6 text-ink-2">
                Add the HushCanary MCP server to Cursor, Claude Code, Claude Desktop, Codex, or
                Windsurf. Run the same deterministic 5+5 judge, read the{" "}
                <span className="font-mono">rules.py</span> digest, and fetch the confidential
                receipt without leaving your editor.
              </p>
              <div className="mt-4 flex flex-wrap gap-2">
                {MCP_TOOLS.map((tool) => (
                  <span
                    key={tool}
                    className="rounded-full border border-hairline bg-surface px-2.5 py-1 font-mono text-[11px] text-ink-2"
                  >
                    {tool}
                  </span>
                ))}
              </div>
              <p className="mt-4 text-sm leading-6 text-ink-muted">
                Run your editor or Claude Desktop from the HushCanary repo root so{" "}
                <span className="font-mono">python -m app.mcp_server</span> resolves. On Windows
                use <span className="font-mono">python</span> instead of{" "}
                <span className="font-mono">python3</span>. Cursor, Claude Code, and Claude
                Desktop config snippets are in{" "}
                <a
                  href="https://github.com/drizzy765/HushCanary#mcp-server-quickstart"
                  target="_blank"
                  rel="noreferrer"
                  className="hc-link"
                >
                  README.md
                </a>
                .
              </p>
            </div>
            <div className="min-w-0 rounded-evidence border border-hairline bg-surface p-4 shadow-[var(--rim)]">
              <div className="flex items-center justify-between gap-3">
                <span className="font-mono text-[11px] text-ink-muted">
                  .cursor/mcp.json · .mcp.json
                </span>
                <CopyButton value={MCP_CONFIG} />
              </div>
              <pre className="mt-3 overflow-x-auto whitespace-pre font-mono text-[12px] leading-6 text-ink-2">
                {MCP_CONFIG}
              </pre>
            </div>
          </div>
        </div>
      </RevealSection>
    </div>
  );
}
