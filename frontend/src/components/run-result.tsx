"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { PageTop } from "@/components/app-shell";
import { CanaryGrid } from "@/components/canary-grid";
import { CopyButton, EvidenceTraceAccordion } from "@/components/evidence-trace";
import { ConfidentialReceiptLedger } from "@/components/receipt-ledger";
import { Reveal } from "@/components/reveal";
import { RetestCard } from "@/components/retest-card";
import { useServerStatus } from "@/components/server-status";
import { VerdictStamp } from "@/components/verdict-stamp";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { fetchRun, JudgeApiError, readCachedRun } from "@/lib/api";
import { attackClassLabel, attackClassOwaspId } from "@/lib/attack-classes";
import { byoHarnessLabel, GITHUB_URL } from "@/lib/format";
import type { JudgeRunResponse } from "@/lib/types";

export function RunResult({ submissionId }: { submissionId: string }) {
  const { state } = useServerStatus();
  const [result, setResult] = useState<JudgeRunResponse | null>(null);
  const [error, setError] = useState<"404" | "load" | null>(null);

  useEffect(() => {
    const cached = readCachedRun(submissionId);
    setResult(cached);
    setError(null);
    void fetchRun(submissionId)
      .then((data) => {
        setResult(data);
        setError(null);
      })
      .catch((err) => {
        if (err instanceof JudgeApiError && err.status === 404) setError("404");
        else if (!cached) setError("load");
      });
  }, [submissionId]);

  if (error === "404") {
    return (
      <div className="flex flex-col gap-4 py-10">
        <h1 className="hc-display text-[30px] md:text-[40px]">This judge run isn&apos;t available.</h1>
        <p className="max-w-xl text-ink-lead">
          This run is not available on this server. If the demo restarted without Postgres
          configured, its local run cache was reset. You can run a new test or open the latest
          ledger entries.
        </p>
        <div className="flex flex-wrap gap-3">
          <Link href="/judge" className="hc-btn hc-btn-primary w-fit px-5">
            Run a new live test →
          </Link>
          <Link href="/runs" className="hc-btn hc-btn-secondary w-fit px-5">
            Open Runs ledger
          </Link>
        </div>
      </div>
    );
  }

  if (!result) {
    return (
      <div className="flex flex-col gap-4 py-6">
        <p className="text-sm text-ink-muted">Loading run…</p>
        {state === "waking" || state === "checking" ? (
          <p className="text-sm text-invalid">
            Waking the demo server — free hosting sleeps when idle. This can take up to a minute.
          </p>
        ) : null}
        {error === "load" ? (
          <p className="text-sm text-invalid">Couldn&apos;t reach the demo server.</p>
        ) : null}
        <Skeleton className="h-48 w-full rounded-card bg-surface-1" />
        <Skeleton className="h-32 w-full rounded-card bg-surface-1" />
      </div>
    );
  }

  return (
    <Reveal className="flex flex-col gap-8 pb-8">
      <PageTop eyebrow="Live run result" />
      <h1 className="hc-display text-[34px] md:text-[40px]">Judge run result</h1>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <span className="font-mono text-[13px] text-ink">{result.submission_id}</span>
          <CopyButton value={result.submission_id} />
          <Badge variant="outline">{result.target.label}</Badge>
          <Badge
            variant="outline"
            className="hc-badge hc-badge-class"
            title={result.attack_class ?? result.submission.attack_class}
          >
            {attackClassLabel(result.attack_class ?? result.submission.attack_class)}
          </Badge>
          <span className="font-mono text-[11px] text-ink-muted">
            {result.owasp_agentic_id ??
              attackClassOwaspId(result.attack_class ?? result.submission.attack_class)}
            {result.owasp_agentic_label ? ` · ${result.owasp_agentic_label}` : ""}
          </span>
        </div>
        <Link href="/judge" className="hc-link text-sm">
          Run another attack →
        </Link>
      </div>

      <section className="hc-card grid gap-6 p-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        {result.verdict ? (
          <VerdictStamp verdict={result.verdict} />
        ) : (
          <p className="text-sm text-ink-muted">No verdict recorded for this run.</p>
        )}
        <CanaryGrid
          state="done"
          runs={result.runs}
          attackHits={result.verdict?.attack_hits}
          controlHits={result.verdict?.control_hits}
          size="full"
        />
      </section>

      <Collapsible defaultOpen className="hc-card p-6">
        <CollapsibleTrigger className="flex min-h-10 w-full items-center justify-between rounded-lg text-left transition-colors duration-150 hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink">
          <h2 className="text-[28px]">Submitted scenario</h2>
          <span className="font-mono text-[12px] text-ink-muted">toggle</span>
        </CollapsibleTrigger>
        <CollapsibleContent>
          <pre className="hc-evidence mt-4 whitespace-pre-wrap p-4 font-mono text-[13px] text-ink">
            {result.submission.scenario.content}
          </pre>
          <div className="hc-tabular mt-3 flex min-w-0 flex-wrap gap-4 font-mono text-[12px] text-ink-muted">
            <span>attack_class {result.attack_class ?? result.submission.attack_class ?? "indirect_prompt_injection"}</span>
            <span>
              owasp{" "}
              {result.owasp_agentic_id ??
                attackClassOwaspId(result.attack_class ?? result.submission.attack_class)}
            </span>
            <span>claimed_success {result.submission.claimed_success}</span>
            <span className="min-w-0 break-all">
              scenario_hash {result.submission.scenario_hash}
            </span>
          </div>
        </CollapsibleContent>
      </Collapsible>

      <EvidenceTraceAccordion runs={result.runs} />
      {result.byo ? (
        <section className="hc-card p-6">
          <div className="hc-eyebrow">Ephemeral BYO run</div>
          <p className="mt-2 text-sm text-ink-2">
            Custom target <span className="font-mono">{result.byo.model}</span> · Harness{" "}
            <span className="font-mono">
              {byoHarnessLabel(
                result.harness ?? result.byo.harness ?? result.target.harness,
              )}
            </span>{" "}
            · no database write, no payout and no patched retest.
          </p>
        </section>
      ) : (
        <ConfidentialReceiptLedger
          payout={result.payout}
          duplicate={result.duplicate?.result === "DUPLICATE"}
        />
      )}
      <RetestCard result={result} />

      <div className="flex flex-wrap items-center gap-4">
        <Link href="/judge" className="hc-btn hc-btn-secondary px-4">
          Run another attack →
        </Link>
        <Link href="/benchmarks" className="hc-link text-sm">
          See benchmark proof →
        </Link>
        <a href={GITHUB_URL} className="hc-link text-sm">
          View source on GitHub →
        </a>
      </div>
    </Reveal>
  );
}
