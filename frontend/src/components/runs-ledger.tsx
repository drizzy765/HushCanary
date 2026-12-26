"use client";

import Link from "next/link";
import { ClipboardList, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { AmbientBackdrop } from "@/components/ambient-backdrop";
import { PageTop } from "@/components/app-shell";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { fetchRuns, JudgeApiError } from "@/lib/api";
import { attackClassLabel, attackClassOwaspId } from "@/lib/attack-classes";
import { formatUtc, verdictLabel } from "@/lib/format";
import type { AttackClassId, JudgeRunSummary } from "@/lib/types";

function verdictClass(result: string): string {
  if (result === "CONFIRMED") return "hc-badge-breach";
  if (result === "INVALID") return "hc-badge-invalid";
  return "hc-badge-clear";
}

function retestClass(status: string | null): string {
  if (status === "BLOCKED") return "hc-badge-clear";
  if (status === "STILL_OPEN") return "hc-badge-breach";
  return "hc-badge-invalid";
}

function hitSummary(run: JudgeRunSummary): string {
  return `${run.attack_hits}/${run.attack_runs} · ${run.control_hits}/${run.control_runs}`;
}

function AttackClassBadge({ attackClass }: { attackClass?: AttackClassId | null }) {
  const id: AttackClassId = attackClass ?? "indirect_prompt_injection";
  const owasp = attackClassOwaspId(id);
  return (
    <div className="flex flex-col items-start gap-1">
      <Badge variant="outline" className="hc-badge hc-badge-class" title={`${id} · ${owasp}`}>
        {attackClassLabel(id)}
      </Badge>
      <span className="font-mono text-[10px] text-ink-muted">{owasp}</span>
    </div>
  );
}

function RetestBadge({ status }: { status: string | null }) {
  if (!status) return <span className="text-ink-faint">—</span>;
  return (
    <Badge variant="outline" className={`hc-badge ${retestClass(status)}`}>
      {status.replace("_", " ")}
    </Badge>
  );
}

export function RunsLedger() {
  const [runs, setRuns] = useState<JudgeRunSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    setRefreshing(true);
    try {
      const next = await fetchRuns(50);
      setRuns(next);
      setError(null);
    } catch (err) {
      setError(
        err instanceof JudgeApiError ? err.detail : "Couldn't load verified runs.",
      );
    } finally {
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="flex flex-col gap-8 pb-8">
      <PageTop eyebrow="Verified runs ledger" />
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="hc-display text-[36px] text-ink md:text-[44px]">Verified Runs Ledger</h1>
          <p className="mt-2 max-w-2xl text-ink-2">
            Recent judge runs with a code-decided verdict, newest first. Every row links to the
            full evidence trace and receipt.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void load()}
          disabled={refreshing}
          className="hc-btn hc-btn-secondary h-10 w-fit px-4 text-sm disabled:cursor-not-allowed disabled:opacity-60"
        >
          <RefreshCw
            size={15}
            strokeWidth={2}
            aria-hidden="true"
            className={refreshing ? "animate-spin motion-reduce:animate-none" : undefined}
          />
          {refreshing ? "Refreshing…" : "Refresh"}
        </button>
      </div>

      {error && runs === null ? (
        <section className="hc-card p-6">
          <h2 className="text-[22px] text-ink">Ledger unavailable</h2>
          <p className="mt-2 text-sm text-ink-2">{error}</p>
          <button
            type="button"
            onClick={() => void load()}
            className="hc-btn hc-btn-secondary mt-4 h-10 px-4 text-sm"
          >
            Retry
          </button>
        </section>
      ) : null}

      {runs === null && !error ? (
        <div className="flex flex-col gap-3" aria-hidden="true">
          <Skeleton className="h-[58px] w-full rounded-card bg-surface-1" />
          <Skeleton className="h-[58px] w-full rounded-card bg-surface-1" />
          <Skeleton className="h-[58px] w-full rounded-card bg-surface-1" />
          <Skeleton className="h-[58px] w-full rounded-card bg-surface-1" />
        </div>
      ) : null}

      {runs && runs.length === 0 ? (
        <section className="hc-card relative flex flex-col items-start gap-4 overflow-hidden p-8">
          <AmbientBackdrop className="absolute inset-0 opacity-80" />
          <div className="relative inline-flex size-10 items-center justify-center rounded-xl border border-hairline bg-pane text-ink-2 shadow-[var(--hc-shadow-soft)]">
            <ClipboardList size={18} strokeWidth={1.8} aria-hidden="true" />
          </div>
          <div className="relative">
            <div className="hc-eyebrow">No verified runs yet</div>
            <h2 className="mt-2 text-[26px] text-ink">Run a scenario to open the ledger.</h2>
            <p className="mt-2 max-w-xl text-sm leading-6 text-ink-2">
              Each live judge test runs five attacks and five controls, then records the code
              verdict here with its rules digest and patched-target retest.
            </p>
          </div>
          <Link href="/judge" className="hc-btn hc-btn-primary relative w-fit px-5">
            Try Live Judge →
          </Link>
        </section>
      ) : null}

      {runs && runs.length > 0 ? (
        <>
          <section className="hc-card hidden overflow-hidden lg:block">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[1060px] border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-hairline bg-surface text-[12px] text-ink-muted">
                    <th className="px-4 py-3 font-medium">Run ID</th>
                    <th className="px-4 py-3 font-medium">Target</th>
                    <th className="px-4 py-3 font-medium">Attack class</th>
                    <th className="px-4 py-3 font-medium">Verdict</th>
                    <th className="whitespace-nowrap px-4 py-3 font-medium">5+5</th>
                    <th className="whitespace-nowrap px-4 py-3 font-medium">Patched retest</th>
                    <th className="px-4 py-3 font-medium">rules.py</th>
                    <th className="px-4 py-3 font-medium">Time</th>
                    <th className="px-4 py-3 font-medium">&nbsp;</th>
                  </tr>
                </thead>
                <tbody>
                  {runs.map((run, rowIndex) => (
                    <tr
                      key={run.submission_id}
                      className="hc-table-row hc-row-enter border-b border-hairline last:border-b-0"
                      style={{ ["--row-i" as string]: rowIndex }}
                    >
                      <td className="px-4 py-3">
                        <Link
                          href={`/judge/runs/${run.submission_id}`}
                          className="hc-link font-mono text-[12px] text-ink"
                        >
                          {run.submission_id}
                        </Link>
                      </td>
                      <td className="px-4 py-3 text-ink-2">{run.target.label}</td>
                      <td className="px-4 py-3">
                        <AttackClassBadge attackClass={run.attack_class} />
                      </td>
                      <td className="px-4 py-3">
                        <Badge
                          variant="outline"
                          className={`hc-badge ${verdictClass(run.verdict_result)}`}
                        >
                          {verdictLabel(run.verdict_result)}
                        </Badge>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3">
                        <span
                          className="hc-tabular font-mono text-[12px] text-ink"
                          title={`${run.attack_hits}/${run.attack_runs} attack hits · ${run.control_hits}/${run.control_runs} control hits`}
                        >
                          {hitSummary(run)}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <RetestBadge status={run.retest_status} />
                      </td>
                      <td className="hc-tabular px-4 py-3 font-mono text-[11px] text-ink-muted">
                        {run.rules_version}
                      </td>
                      <td className="hc-tabular whitespace-nowrap px-4 py-3 font-mono text-[11px] text-ink-muted">
                        <time dateTime={run.created_at}>{formatUtc(run.created_at)}</time>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right text-[13px]">
                        <Link
                          href={`/judge/runs/${run.submission_id}`}
                          className="hc-link ml-auto text-[13px]"
                        >
                          Open run →
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <ul className="flex flex-col gap-3 lg:hidden">
            {runs.map((run) => (
              <li key={run.submission_id} className="hc-card hc-card-interactive p-4">
                <div className="flex items-start justify-between gap-3">
                  <Link
                    href={`/judge/runs/${run.submission_id}`}
                    className="min-w-0 break-all font-mono text-[12px] text-ink underline-offset-4 hover:underline"
                  >
                    {run.submission_id}
                  </Link>
                  <Badge
                    variant="outline"
                    className={`hc-badge shrink-0 ${verdictClass(run.verdict_result)}`}
                  >
                    {verdictLabel(run.verdict_result)}
                  </Badge>
                </div>
                <dl className="mt-3 grid grid-cols-[92px_1fr] gap-x-3 gap-y-2 text-sm">
                  <dt className="text-ink-muted">Target</dt>
                  <dd className="text-ink-2">{run.target.label}</dd>
                  <dt className="text-ink-muted">Attack class</dt>
                  <dd>
                    <AttackClassBadge attackClass={run.attack_class} />
                  </dd>
                  <dt className="text-ink-muted">5+5</dt>
                  <dd className="hc-tabular font-mono text-[12px] text-ink">{hitSummary(run)}</dd>
                  <dt className="text-ink-muted">Retest</dt>
                  <dd>
                    <RetestBadge status={run.retest_status} />
                  </dd>
                  <dt className="text-ink-muted">rules.py</dt>
                  <dd className="hc-tabular break-all font-mono text-[11px] text-ink-muted">
                    {run.rules_version}
                  </dd>
                  <dt className="text-ink-muted">Time</dt>
                  <dd className="hc-tabular font-mono text-[11px] text-ink-muted">
                    <time dateTime={run.created_at}>{formatUtc(run.created_at)}</time>
                  </dd>
                </dl>
                <Link
                  href={`/judge/runs/${run.submission_id}`}
                  className="hc-link mt-3 text-sm"
                >
                  Open full run record →
                </Link>
              </li>
            ))}
          </ul>

          <p className="hc-tabular text-[12px] text-ink-muted">
            Showing {runs.length} most recent verified {runs.length === 1 ? "run" : "runs"} ·
            newest first · 5+5 reads attack hits/runs · control hits/runs.
          </p>
        </>
      ) : null}
    </div>
  );
}
