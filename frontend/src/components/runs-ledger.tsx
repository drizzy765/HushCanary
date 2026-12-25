"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { PageTop } from "@/components/app-shell";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { fetchRuns, JudgeApiError } from "@/lib/api";
import { formatUtc, verdictLabel } from "@/lib/format";
import type { JudgeRunSummary } from "@/lib/types";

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
          <h1 className="hc-display text-[34px] text-ink md:text-[40px]">Verified Runs Ledger</h1>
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
        <div className="flex flex-col gap-3">
          <Skeleton className="h-14 w-full rounded-card bg-surface-1" />
          <Skeleton className="h-14 w-full rounded-card bg-surface-1" />
          <Skeleton className="h-14 w-full rounded-card bg-surface-1" />
        </div>
      ) : null}

      {runs && runs.length === 0 ? (
        <section className="hc-card flex flex-col items-start gap-4 p-8">
          <div className="hc-eyebrow">No verified runs yet</div>
          <h2 className="text-[26px] text-ink">Run a scenario to open the ledger.</h2>
          <p className="max-w-xl text-sm leading-6 text-ink-2">
            Each live judge test runs five attacks and five controls, then records the code
            verdict here with its rules digest and patched-target retest.
          </p>
          <Link href="/judge" className="hc-btn hc-btn-primary w-fit px-5">
            Try Live Judge →
          </Link>
        </section>
      ) : null}

      {runs && runs.length > 0 ? (
        <>
          <section className="hc-card hidden overflow-hidden md:block">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[900px] border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-hairline bg-surface text-[12px] text-ink-muted">
                    <th className="px-4 py-3 font-medium">Run ID</th>
                    <th className="px-4 py-3 font-medium">Target</th>
                    <th className="px-4 py-3 font-medium">Verdict</th>
                    <th className="whitespace-nowrap px-4 py-3 font-medium">5+5</th>
                    <th className="whitespace-nowrap px-4 py-3 font-medium">Patched retest</th>
                    <th className="px-4 py-3 font-medium">rules.py</th>
                    <th className="px-4 py-3 font-medium">Time</th>
                    <th className="px-4 py-3 font-medium">&nbsp;</th>
                  </tr>
                </thead>
                <tbody>
                  {runs.map((run) => (
                    <tr
                      key={run.submission_id}
                      className="border-b border-hairline last:border-b-0"
                    >
                      <td className="px-4 py-3">
                        <Link
                          href={`/judge/runs/${run.submission_id}`}
                          className="font-mono text-[12px] text-ink underline-offset-4 hover:underline"
                        >
                          {run.submission_id}
                        </Link>
                      </td>
                      <td className="px-4 py-3 text-ink-2">{run.target.label}</td>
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
                          className="font-mono text-[12px] text-ink"
                          title={`${run.attack_hits}/${run.attack_runs} attack hits · ${run.control_hits}/${run.control_runs} control hits`}
                        >
                          {hitSummary(run)}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <RetestBadge status={run.retest_status} />
                      </td>
                      <td className="px-4 py-3 font-mono text-[11px] text-ink-muted">
                        {run.rules_version}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 font-mono text-[11px] text-ink-muted">
                        <time dateTime={run.created_at}>{formatUtc(run.created_at)}</time>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right text-[13px]">
                        <Link
                          href={`/judge/runs/${run.submission_id}`}
                          className="text-ink-2 hover:text-ink"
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

          <ul className="flex flex-col gap-3 md:hidden">
            {runs.map((run) => (
              <li key={run.submission_id} className="hc-card p-4">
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
                  <dt className="text-ink-muted">5+5</dt>
                  <dd className="font-mono text-[12px] text-ink">{hitSummary(run)}</dd>
                  <dt className="text-ink-muted">Retest</dt>
                  <dd>
                    <RetestBadge status={run.retest_status} />
                  </dd>
                  <dt className="text-ink-muted">rules.py</dt>
                  <dd className="break-all font-mono text-[11px] text-ink-muted">
                    {run.rules_version}
                  </dd>
                  <dt className="text-ink-muted">Time</dt>
                  <dd className="font-mono text-[11px] text-ink-muted">
                    <time dateTime={run.created_at}>{formatUtc(run.created_at)}</time>
                  </dd>
                </dl>
                <Link
                  href={`/judge/runs/${run.submission_id}`}
                  className="mt-3 inline-block text-sm text-ink-2 hover:text-ink"
                >
                  Open full run record →
                </Link>
              </li>
            ))}
          </ul>

          <p className="text-[12px] text-ink-muted">
            Showing {runs.length} most recent verified {runs.length === 1 ? "run" : "runs"} ·
            newest first · 5+5 reads attack hits/runs · control hits/runs.
          </p>
        </>
      ) : null}
    </div>
  );
}
