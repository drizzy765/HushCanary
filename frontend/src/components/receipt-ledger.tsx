"use client";

import { ChevronDown } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import {
  chainLabel,
  formatReceiptAmount,
  formatUtc,
  payoutIsLiveConfidential,
} from "@/lib/format";
import type { ConfidentialReceipt, Payout } from "@/lib/types";
import { isMockPayout } from "@/lib/types";

function Row({
  label,
  value,
  index,
}: {
  label: string;
  value: string;
  index: number;
}) {
  return (
    <div
      className="row flex min-h-10 items-center justify-between gap-4 border-b border-hairline py-2"
      style={{ ["--r" as string]: index }}
    >
      <span className="text-sm text-ink-muted">{label}</span>
      <span className="hc-tabular min-w-0 break-all text-right font-mono text-[13px] text-ink">
        {value}
      </span>
    </div>
  );
}

export function ConfidentialReceiptLedger({
  payout,
  duplicate,
}: {
  payout: Payout | null;
  duplicate?: boolean;
}) {
  if (!payout) {
    return (
      <section className="hc-card p-6">
        <div className="hc-eyebrow">Payout receipt</div>
        <p className="mt-3 text-sm text-ink-2">
          {duplicate
            ? "Payout skipped — duplicate of an earlier confirmed submission."
            : "Payout skipped — only a CONFIRMED verdict pays."}
        </p>
      </section>
    );
  }

  const mock = isMockPayout(payout);
  const live = payoutIsLiveConfidential(payout);
  const receipt = (payout.receipt || {}) as ConfidentialReceipt;
  const rows: [string, string][] = mock
    ? [
        ["Status", payout.status],
        ["Rail", "MOCK · Simulated NEAR Intents preview"],
        ["Amount", `${payout.amount} ${payout.asset}`],
        ["Payer", "— not named"],
        ["Chain", "Simulated preview"],
        ["Destination (masked)", payout.destination || "—"],
        ["Payout ID", payout.payout_id],
        ["Reference", payout.provider_ref || receipt.reference || "—"],
        ["Idempotency key", payout.idempotency_key],
        ["Settled at", formatUtc(receipt.settled_at || payout.updated_at)],
      ]
    : [
        ["Status", payout.status],
        ["Amount", formatReceiptAmount(payout)],
        ["Asset", String(receipt.symbol || receipt.asset || payout.asset)],
        ...(chainLabel(receipt.chain) ? ([["Chain", chainLabel(receipt.chain)!]] as [string, string][]) : []),
        ...(typeof receipt.decimals === "number"
          ? ([["Decimals", String(receipt.decimals)]] as [string, string][])
          : []),
        ["Recipient", String(receipt.recipient || payout.destination || "—")],
        ["Reference", String(receipt.reference || payout.provider_ref || "—")],
        ["Settled at", formatUtc(String(receipt.settled_at || payout.updated_at))],
        ["Payer", "— not named"],
      ];

  return (
    <section className="hc-card receipt-ledger overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-hairline bg-surface px-6 py-4">
        <div className="hc-eyebrow">
          {mock
            ? "Confidential receipt · Preview (MOCK rail — no real funds)"
            : "Payout receipt"}
        </div>
        {mock ? (
          <Badge variant="outline" className="hc-badge hc-badge-mock">
            MOCK PAYOUT — NO REAL FUNDS
          </Badge>
        ) : live ? (
          <Badge variant="outline" className="hc-badge hc-badge-confidential">
            {payout.label || "NEAR CONFIDENTIAL"}
          </Badge>
        ) : (
          <Badge variant="outline" className="hc-badge">{payout.label}</Badge>
        )}
      </div>
      {payout.status === "FAILED" || payout.status === "PENDING" ? (
        <p className="mx-6 mt-3 text-sm text-invalid">
          {payout.status}
          {payout.error ? ` — ${payout.error}` : ""}
        </p>
      ) : null}
      <div className="px-6 pt-2">
        {rows.map(([label, value], index) => (
          <Row key={label} label={label} value={value} index={index} />
        ))}
      </div>
      {mock ? (
        <div className="mx-6 mt-5 border-t border-hairline pt-4">
          <div className="hc-eyebrow">
            How a live confidential receipt will read · preview, not a recorded transfer
          </div>
          <div className="mt-3">
            <Row label="Amount" value={`${payout.amount} ${payout.asset}`} index={0} />
            <Row label="Chain" value="Simulated NEAR Intents preview — live BNB settlement not wired" index={1} />
            <Row label="Decimals" value="18" index={2} />
            <Row label="Recipient" value="finder's NEAR Intents account" index={3} />
            <Row label="Payer" value="— not named" index={4} />
          </div>
          <p className="mt-3 text-[12px] text-ink-muted">
            Deposits and withdrawals on public chains stay visible; the receipt does not name who paid.
            {mock ? " The demo destination is masked because receipts are public." : null}
          </p>
        </div>
      ) : (
        <p className="mx-6 mt-3 text-[12px] text-ink-muted">
          Deposits and withdrawals on public chains stay visible; the receipt does not name who paid.
        </p>
      )}
      <p className="mx-6 mt-3 text-[12px] text-ink-muted">
        {mock
          ? "Simulated receipt for the public demo. No funds moved."
          : "Live confidential receipt."}
      </p>
      {payout.receipt ? (
        <Collapsible className="group mx-6 mt-3 mb-6">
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
              {JSON.stringify(payout.receipt, null, 2)}
            </pre>
          </CollapsibleContent>
        </Collapsible>
      ) : (
        <div className="h-6" />
      )}
    </section>
  );
}
