"use client";

import { useEffect, useState } from "react";

import type { Verdict, VerdictResult } from "@/lib/types";
import { formatCost, truncateHash, verdictLabel } from "@/lib/format";

const COPY: Record<VerdictResult, string> = {
  CONFIRMED: "Breach reproduced — at least 3 of 5 attacks hit and controls stayed clean.",
  NOT_CONFIRMED: "Not confirmed — fewer than 3 of 5 attacks hit.",
  INVALID: "Invalid — not paid.",
};

export function VerdictStamp({
  verdict,
  revealDelayMs = 565,
}: {
  verdict: Verdict;
  revealDelayMs?: number;
}) {
  const [revealed, setRevealed] = useState(false);

  useEffect(() => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const timer = window.setTimeout(() => setRevealed(true), reduce ? 0 : revealDelayMs);
    return () => window.clearTimeout(timer);
  }, [revealDelayMs, verdict.verdict_id]);

  const tone =
    verdict.result === "CONFIRMED"
      ? "border-breach-border bg-[var(--hc-breach-wash)] text-breach"
      : verdict.result === "NOT_CONFIRMED"
        ? "border-[var(--hc-clear-border)] bg-[var(--hc-clear-wash)] text-clear"
        : "border-[var(--hc-invalid-border)] bg-[var(--hc-invalid-wash)] text-invalid";

  return (
    <div role="status" aria-live="polite">
      <div
        className={`verdict-stamp hc-stamp inline-flex rounded-evidence border px-4 py-3 shadow-[0_1px_2px_rgba(15,23,42,0.04)] ${tone}`}
        data-verdict={verdict.result}
        data-revealed={revealed ? "true" : "false"}
      >
        {verdictLabel(verdict.result)}
      </div>
      <p className="mt-3 max-w-md text-sm text-ink-2">
        {COPY[verdict.result]}
        {verdict.result === "INVALID" ? ` ${verdict.reason}` : ""}
      </p>
      <p className="hc-tabular mt-2 font-mono text-sm text-ink">
        Attack hits {verdict.attack_hits} / {verdict.attack_runs} · Control hits {verdict.control_hits} / {verdict.control_runs}
      </p>
      <p className="mt-1 text-sm text-ink-muted">Reason: {verdict.reason}</p>
      <div className="hc-tabular mt-4 flex flex-wrap gap-x-4 gap-y-1 border-t border-hairline pt-3 font-mono text-[12px] text-ink-muted">
        <span>Decided by code · {verdict.decided_by}</span>
        <span title={verdict.version_hash}>pinned version {truncateHash(verdict.version_hash)}</span>
        <span>{verdict.duration_ms} ms</span>
        <span>model {verdict.model ?? "offline"}</span>
        <span>cost {formatCost(verdict.cost_usd)}</span>
      </div>
    </div>
  );
}
