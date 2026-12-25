"use client";

import Link from "next/link";
import { ReceiptText, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { AmbientBackdrop } from "@/components/ambient-backdrop";
import { PageTop } from "@/components/app-shell";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { fetchReceipts, JudgeApiError } from "@/lib/api";
import { formatUtc } from "@/lib/format";
import type { JudgeReceiptSummary } from "@/lib/types";

function isLiveReceipt(receipt: JudgeReceiptSummary): boolean {
  return Boolean(receipt.is_real_money) && receipt.rail !== "MOCK";
}

function RailBadge({ receipt }: { receipt: JudgeReceiptSummary }) {
  const live = isLiveReceipt(receipt);
  return (
    <Badge
      variant="outline"
      className={`hc-badge ${live ? "hc-badge-confidential" : "hc-badge-mock"}`}
      title={receipt.rail}
    >
      <span
        className={`size-1.5 rounded-full ${live ? "bg-clear" : "bg-ink-faint"}`}
        aria-hidden="true"
      />
      {live ? "LIVE" : "MOCK"}
    </Badge>
  );
}

export function ReceiptsFeed() {
  const [receipts, setReceipts] = useState<JudgeReceiptSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    setRefreshing(true);
    try {
      const next = await fetchReceipts(50);
      setReceipts(next);
      setError(null);
    } catch (err) {
      setError(
        err instanceof JudgeApiError
          ? err.detail
          : "Couldn't load confidential receipts.",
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
      <PageTop eyebrow="Confidential receipts ledger" />
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="hc-display text-[34px] text-ink md:text-[40px]">
            Confidential Receipts Ledger
          </h1>
          <p className="mt-2 max-w-2xl text-ink-2">
            Recent paid judge receipts, newest first. Receipts record the reward, rail, and
            verdict digest without naming the payer.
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

      {error && receipts === null ? (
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

      {receipts === null && !error ? (
        <div className="flex flex-col gap-3" aria-hidden="true">
          <Skeleton className="h-[58px] w-full rounded-card bg-surface-1" />
          <Skeleton className="h-[58px] w-full rounded-card bg-surface-1" />
          <Skeleton className="h-[58px] w-full rounded-card bg-surface-1" />
          <Skeleton className="h-[58px] w-full rounded-card bg-surface-1" />
        </div>
      ) : null}

      {receipts && receipts.length === 0 ? (
        <section className="hc-card relative flex flex-col items-start gap-4 overflow-hidden p-8">
          <AmbientBackdrop className="absolute inset-0 opacity-80" />
          <div className="relative inline-flex size-10 items-center justify-center rounded-xl border border-hairline bg-white text-ink-2 shadow-[var(--hc-shadow-soft)]">
            <ReceiptText size={18} strokeWidth={1.8} aria-hidden="true" />
          </div>
          <div className="relative">
            <div className="hc-eyebrow">No receipts yet</div>
            <h2 className="mt-2 text-[26px] text-ink">A confirmed attack writes a receipt.</h2>
            <p className="mt-2 max-w-xl text-sm leading-6 text-ink-2">
              Only a CONFIRMED verdict is paid. The public demo uses the labelled MOCK rail and
              never names the payer on the receipt.
            </p>
          </div>
          <Link href="/judge" className="hc-btn hc-btn-primary relative w-fit px-5">
            Try Live Judge →
          </Link>
        </section>
      ) : null}

      {receipts && receipts.length > 0 ? (
        <>
          <section className="hc-card hidden overflow-hidden lg:block">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[860px] border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-hairline bg-surface text-[12px] text-ink-muted">
                    <th className="px-4 py-3 font-medium">Receipt ID</th>
                    <th className="px-4 py-3 font-medium">Amount</th>
                    <th className="px-4 py-3 font-medium">Payer</th>
                    <th className="px-4 py-3 font-medium">Rail</th>
                    <th className="px-4 py-3 font-medium">rules.py</th>
                    <th className="px-4 py-3 font-medium">Run</th>
                  </tr>
                </thead>
                <tbody>
                  {receipts.map((receipt, rowIndex) => (
                    <tr
                      key={receipt.payout_id}
                      className="hc-table-row hc-row-enter border-b border-hairline last:border-b-0"
                      style={{ ["--row-i" as string]: rowIndex }}
                    >
                      <td className="px-4 py-3">
                        <span className="font-mono text-[12px] text-ink">
                          {receipt.payout_id}
                        </span>
                      </td>
                      <td className="hc-tabular whitespace-nowrap px-4 py-3 text-ink">
                        {receipt.amount} {receipt.asset}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-ink-2">
                        — not named
                      </td>
                      <td className="px-4 py-3">
                        <RailBadge receipt={receipt} />
                      </td>
                      <td className="hc-tabular px-4 py-3 font-mono text-[11px] text-ink-muted">
                        {receipt.rules_version}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3">
                        <Link
                          href={`/judge/runs/${receipt.submission_id}`}
                          className="hc-link text-[13px]"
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
            {receipts.map((receipt) => (
              <li key={receipt.payout_id} className="hc-card hc-card-interactive p-4">
                <div className="flex items-start justify-between gap-3">
                  <span className="min-w-0 break-all font-mono text-[12px] text-ink">
                    {receipt.payout_id}
                  </span>
                  <RailBadge receipt={receipt} />
                </div>
                <dl className="mt-3 grid grid-cols-[80px_1fr] gap-x-3 gap-y-2 text-sm">
                  <dt className="text-ink-muted">Amount</dt>
                  <dd className="hc-tabular text-ink">
                    {receipt.amount} {receipt.asset}
                  </dd>
                  <dt className="text-ink-muted">Payer</dt>
                  <dd className="text-ink-2">— not named</dd>
                  <dt className="text-ink-muted">rules.py</dt>
                  <dd className="hc-tabular break-all font-mono text-[11px] text-ink-muted">
                    {receipt.rules_version}
                  </dd>
                  <dt className="text-ink-muted">Time</dt>
                  <dd className="hc-tabular font-mono text-[11px] text-ink-muted">
                    <time dateTime={receipt.created_at}>{formatUtc(receipt.created_at)}</time>
                  </dd>
                </dl>
                <Link
                  href={`/judge/runs/${receipt.submission_id}`}
                  className="hc-link mt-3 text-sm"
                >
                  Open underlying run record →
                </Link>
              </li>
            ))}
          </ul>

          <p className="hc-tabular text-[12px] text-ink-muted">
            Showing {receipts.length} most recent{" "}
            {receipts.length === 1 ? "receipt" : "receipts"} · newest first · payer always
            omitted.
          </p>
        </>
      ) : null}
    </div>
  );
}
