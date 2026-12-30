"use client";

import { Check, ExternalLink, Loader2, ShieldCheck, X } from "lucide-react";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import {
  RECEIPT_EVIDENCE_HASH,
  RECEIPT_LEAF_INDEX,
  RECEIPT_ORIGIN,
  receiptProofInputFromSummary,
  verifyReceiptProof,
  type ReceiptProofInput,
  type ReceiptProofVerification,
} from "@/lib/receipt-proof";
import type { MainnetProof } from "@/lib/types";

type Phase = "idle" | "verifying" | "done" | "error";

export function ReceiptProofVerifier({ data }: { data: MainnetProof | null }) {
  const [phase, setPhase] = useState<Phase>("idle");
  const [result, setResult] = useState<ReceiptProofVerification | null>(null);
  const [proofInput, setProofInput] = useState<ReceiptProofInput | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleVerify() {
    setPhase("verifying");
    setError(null);
    try {
      let rawEvidence: unknown = data?.proof?.raw_evidence ?? null;
      if (!rawEvidence) {
        const response = await fetch("/evidence/phase2-summary.json", { cache: "no-store" });
        if (!response.ok) {
          throw new Error(`Evidence file returned HTTP ${response.status}.`);
        }
        rawEvidence = await response.json();
      }
      const parsed = receiptProofInputFromSummary(rawEvidence);
      if (!parsed) throw new Error("Phase 2 evidence payload is incomplete.");
      setProofInput(parsed);
      const verification = await verifyReceiptProof(parsed);
      setResult(verification);
      setPhase("done");
    } catch (err) {
      setResult(null);
      setError(err instanceof Error ? err.message : "Could not verify the receipt proof.");
      setPhase("error");
    }
  }

  const depositTx = proofInput?.depositTx ?? data?.proof?.deposit.tx_hash ?? null;
  const explorerHref = depositTx
    ? `https://explorer.near.org/transactions/${encodeURIComponent(depositTx)}`
    : null;
  const verified = result?.verified === true;

  return (
    <section className="hc-card overflow-hidden">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-hairline bg-surface px-6 py-4">
        <div>
          <div className="hc-eyebrow">
            One-click cryptographic check · audit leaf #{RECEIPT_LEAF_INDEX}
          </div>
          <h2 className="mt-1.5 text-[28px] text-ink">Verify Receipt Proof</h2>
        </div>
        <Badge variant="outline" className="hc-badge hc-badge-clear">
          Browser SHA-256
        </Badge>
      </div>

      <div className="grid gap-6 p-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="min-w-0">
          <p className="text-sm leading-6 text-ink-2">
            Recomputes SHA-256 over the receipt&apos;s committed terms payload and compares it with
            the audit leaf&apos;s <span className="font-mono">evidenceHash</span> for mainnet NEAR
            Intents receipt <span className="font-mono">#{RECEIPT_LEAF_INDEX}</span>. The same click
            checks the PROVEN confidential settlement, the payer-less fields, and the
            explorer-verifiable deposit transaction. The receipt records the recipient wallet and
            carries no report hash.
          </p>
          <ul className="mt-4 space-y-1 font-mono text-[11px] text-ink-muted">
            <li>
              expected leaf: #{RECEIPT_LEAF_INDEX} · origin {RECEIPT_ORIGIN}
            </li>
            <li className="break-all">expected evidenceHash: {RECEIPT_EVIDENCE_HASH}</li>
          </ul>
          <div className="mt-5 flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={() => void handleVerify()}
              disabled={phase === "verifying"}
              className="hc-btn hc-btn-primary h-10 px-4 text-sm disabled:cursor-not-allowed disabled:opacity-60"
            >
              {phase === "verifying" ? (
                <Loader2
                  size={15}
                  aria-hidden="true"
                  className="animate-spin motion-reduce:animate-none"
                />
              ) : (
                <ShieldCheck size={15} aria-hidden="true" />
              )}
              {phase === "verifying"
                ? "Verifying…"
                : phase === "done" || phase === "error"
                  ? "Verify Again"
                  : "Verify Receipt Proof"}
            </button>
            {explorerHref ? (
              <a
                href={explorerHref}
                target="_blank"
                rel="noreferrer"
                className="hc-link inline-flex items-center gap-1.5 text-[13px]"
              >
                View explorer proof
                <ExternalLink size={13} aria-hidden="true" />
              </a>
            ) : null}
          </div>
          {error ? (
            <p role="alert" className="mt-3 text-sm text-breach">
              {error}
            </p>
          ) : null}
        </div>

        <div className="min-w-0" aria-live="polite">
          {result ? (
            <div
              className={`rounded-evidence border p-4 ${
                verified
                  ? "border-[var(--hc-clear-border)] bg-[var(--hc-clear-wash)]"
                  : "border-[var(--hc-breach-border)] bg-[var(--hc-breach-wash)]"
              }`}
            >
              <div className="flex items-start gap-3">
                {verified ? (
                  <Check
                    size={16}
                    strokeWidth={2.4}
                    aria-hidden="true"
                    className="mt-0.5 shrink-0 text-clear"
                  />
                ) : (
                  <X
                    size={16}
                    strokeWidth={2.4}
                    aria-hidden="true"
                    className="mt-0.5 shrink-0 text-breach"
                  />
                )}
                <div className="min-w-0">
                  <div className="text-sm font-medium text-ink">
                    {verified
                      ? `Proof verified · SHA-256 matches receipt #${RECEIPT_LEAF_INDEX}`
                      : "Verification failed"}
                  </div>
                  <p className="mt-1 text-[12px] leading-5 text-ink-2">
                    {verified
                      ? "Deterministic recomputation in your browser matched the audit evidenceHash and every Gate 2 anchor."
                      : "One or more proof checks failed. Do not rely on this receipt until the payload is re-checked."}
                  </p>
                </div>
              </div>

              <ul className="mt-4 flex flex-col gap-2.5">
                {result.checks.map((check) => (
                  <li key={check.id} className="flex items-start gap-2.5">
                    {check.ok ? (
                      <Check
                        size={14}
                        strokeWidth={2.2}
                        aria-hidden="true"
                        className="mt-0.5 shrink-0 text-clear"
                      />
                    ) : (
                      <X
                        size={14}
                        strokeWidth={2.2}
                        aria-hidden="true"
                        className="mt-0.5 shrink-0 text-breach"
                      />
                    )}
                    <div className="min-w-0 flex-1">
                      <div className="text-[12px] font-medium text-ink">{check.label}</div>
                      <div className="break-all font-mono text-[11px] text-ink-muted">
                        {check.detail}
                      </div>
                    </div>
                    <span
                      className={`shrink-0 font-mono text-[10px] uppercase ${
                        check.ok ? "text-clear" : "text-breach"
                      }`}
                    >
                      {check.ok ? "match" : "fail"}
                    </span>
                  </li>
                ))}
              </ul>

              <div className="mt-4 rounded-evidence border border-hairline bg-pane p-3">
                <div className="hc-eyebrow">Recomputed SHA-256</div>
                <div className="mt-1 break-all font-mono text-[11px] text-ink">
                  {result.computedHash || "—"}
                </div>
                <div className="mt-1 font-mono text-[10px] text-ink-muted">
                  expected {result.expectedHash}
                </div>
              </div>
            </div>
          ) : (
            <div className="rounded-evidence border border-hairline bg-pane p-4 text-sm leading-6 text-ink-muted">
              Click <span className="font-medium text-ink-2">Verify Receipt Proof</span> to run the
              checks. Everything is computed locally from the committed Phase 2 evidence; no wallet
              or API key is needed.
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
