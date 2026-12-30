"use client";

import Link from "next/link";
import { Check, ChevronDown, ReceiptText, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { AmbientBackdrop } from "@/components/ambient-backdrop";
import { PageTop } from "@/components/app-shell";
import { CopyButton } from "@/components/evidence-trace";
import { ReceiptProofVerifier } from "@/components/receipt-proof-verifier";
import { Badge } from "@/components/ui/badge";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { Skeleton } from "@/components/ui/skeleton";
import { fetchMainnetProof, fetchReceipts, JudgeApiError } from "@/lib/api";
import { formatUtc } from "@/lib/format";
import type { JudgeReceiptSummary, MainnetProof } from "@/lib/types";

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


function ProofHash({ label, value }: { label: string; value: string | null | undefined }) {
  if (!value) return null;
  return (
    <div className="flex min-w-0 flex-col gap-1 border-b border-hairline py-2.5 last:border-b-0 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
      <span className="shrink-0 text-[12px] text-ink-muted">{label}</span>
      <span className="flex min-w-0 items-center gap-2">
        <span className="min-w-0 break-all font-mono text-[12px] text-ink">{value}</span>
        <CopyButton value={value} />
      </span>
    </div>
  );
}

function ProofFact({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-3 border-b border-hairline py-2 last:border-b-0">
      <span className="text-[12px] text-ink-muted">{label}</span>
      <span className="hc-tabular min-w-0 break-all text-right font-mono text-[12px] text-ink">
        {value}
      </span>
    </div>
  );
}

function MainnetProofCard({ data }: { data: MainnetProof }) {
  if (!data.available || !data.proof) return null;
  const p = data.proof;
  const symbol = p.asset.symbol ?? "USDC";
  const amountHuman = p.amount_human ?? "1.00";
  const title = `Verified NEAR Mainnet Proof ($${amountHuman} ${symbol})`;
  return (
    <section className="hc-card overflow-hidden">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-hairline bg-surface px-6 py-4">
        <div>
          <div className="hc-eyebrow">
            Real mainnet evidence · separate from the local/simulated receipts below
          </div>
          <h2 className="mt-1.5 text-[28px] text-ink">{title}</h2>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="outline" className="hc-badge hc-badge-confidential">
            NEAR MAINNET · REAL FUNDS
          </Badge>
          <Badge variant="outline" className="hc-badge hc-badge-clear">
            {p.receipt.status ?? "PROVEN"}
          </Badge>
        </div>
      </div>

      <div className="grid gap-6 p-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="min-w-0">
          <div
            className={`flex items-start gap-3 rounded-evidence border p-4 ${
              p.payer_less.verified
                ? "border-[var(--hc-clear-border)] bg-[var(--hc-clear-wash)]"
                : "border-[var(--hc-breach-border)] bg-[var(--hc-breach-wash)]"
            }`}
          >
            <Check
              size={16}
              strokeWidth={2.4}
              aria-hidden="true"
              className={`mt-0.5 shrink-0 ${p.payer_less.verified ? "text-clear" : "text-breach"}`}
            />
            <div className="min-w-0">
              <div className="text-sm font-medium text-ink">
                {p.payer_less.verified ? "Payer-less receipt" : "Payer-less check failed"}
              </div>
              <p className="mt-1 text-sm leading-6 text-ink-2">{p.payer_less.statement}</p>
              <p className="mt-1 font-mono text-[11px] text-ink-muted">
                payer wallet: none · owner account: none · keys in details:{" "}
                {p.payer_less.keys_in_details ? "yes" : "no"} · keys in terms:{" "}
                {p.payer_less.keys_in_terms ? "yes" : "no"}
              </p>
            </div>
          </div>

          <dl className="mt-4">
            <ProofFact
              label="Amount"
              value={`${amountHuman} ${symbol} · ${p.amount_atomic} atomic · ${p.asset.decimals ?? "—"} decimals`}
            />
            <ProofFact
              label="Transfer status"
              value={`${p.transfer.status ?? "—"} · receipt ${p.receipt.status ?? "—"} · confidential ${p.transfer.confidential ? "true" : "false"}`}
            />
            <ProofFact
              label="Settled"
              value={formatUtc(p.transfer.settled_at)}
            />
            <ProofFact
              label="Recipient balance (raw)"
              value={p.transfer.recipient_balance_raw ?? "—"}
            />
            <ProofFact
              label="Audit receipt"
              value={`leaf #${p.receipt.leaf_index ?? "—"} · ${p.receipt.origin ?? "—"}`}
            />
            <ProofFact label="Recipient wallet" value={p.transfer.recipient ?? "—"} />
          </dl>

          <p className="mt-4 text-[12px] leading-5 text-ink-muted">
            Read from <span className="font-mono">{p.source_file}</span>. A real NEAR mainnet
            confidential transfer — not a MOCK judge payout. The receipt names the recipient
            wallet; it carries no report hash and no payer.
          </p>
        </div>

        <div className="min-w-0">
          <div className="hc-eyebrow">Recorded identifiers</div>
          <div className="mt-2">
            <ProofHash label="Deposit tx (NEAR)" value={p.deposit.tx_hash} />
            {p.deposit.tx_hash ? (
              <a
                href={`https://explorer.near.org/transactions/${encodeURIComponent(p.deposit.tx_hash)}`}
                target="_blank"
                rel="noreferrer"
                className="hc-link mt-1 inline-block text-[12px]"
              >
                View deposit transaction on NEAR Explorer ↗
              </a>
            ) : null}
            <ProofHash
              label="Confidential transfer correlation_id"
              value={p.transfer.correlation_id}
            />
            <ProofHash label="Intent hash" value={p.transfer.intent_hash} />
            <ProofHash label="Audit evidenceHash" value={p.receipt.evidence_hash} />
            <ProofHash label="Recipient wallet account" value={p.transfer.recipient} />
          </div>

          <Collapsible className="group mt-4">
            <CollapsibleTrigger className="inline-flex min-h-10 items-center gap-1.5 rounded-lg px-2 -ml-2 font-mono text-[12px] text-ink-muted transition-colors duration-150 hover:bg-surface hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink">
              Raw receipt JSON
              <ChevronDown
                size={14}
                strokeWidth={2}
                aria-hidden="true"
                className="transition-transform duration-200 ease-out group-data-[state=open]:rotate-180"
              />
            </CollapsibleTrigger>
            <CollapsibleContent>
              <pre className="hc-evidence mt-2 max-w-full overflow-x-auto whitespace-pre-wrap break-all p-3 font-mono text-[12px] text-ink-2">
                {JSON.stringify(p.raw_receipt, null, 2)}
              </pre>
            </CollapsibleContent>
          </Collapsible>
        </div>
      </div>
    </section>
  );
}

export function ReceiptsFeed() {
  const [receipts, setReceipts] = useState<JudgeReceiptSummary[] | null>(null);
  const [mainnetProof, setMainnetProof] = useState<MainnetProof | null>(null);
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

  useEffect(() => {
    let active = true;
    void fetchMainnetProof().then((proof) => {
      if (active) setMainnetProof(proof);
    });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="flex flex-col gap-8 pb-8">
      <PageTop eyebrow="Confidential receipts ledger" />
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="hc-display text-[36px] text-ink md:text-[44px]">
            Confidential Receipts Ledger
          </h1>
          <p className="mt-2 max-w-2xl text-ink-2">
            Recent paid judge receipts, newest first. Receipts record the reward, rail, and
            recipient wallet without naming the payer.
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

      <ReceiptProofVerifier data={mainnetProof} />

      {mainnetProof?.proof ? <MainnetProofCard data={mainnetProof} /> : null}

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
          <div className="relative inline-flex size-10 items-center justify-center rounded-xl border border-hairline bg-pane text-ink-2 shadow-[var(--hc-shadow-soft)]">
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
