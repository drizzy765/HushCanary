import { readFile } from "node:fs/promises";
import path from "node:path";

export interface LandingMainnetProof {
  amountHuman: string;
  symbol: string;
  settledAt: string;
  status: string;
  leafIndex: string;
  evidenceHash: string;
  depositTx: string;
  confidential: boolean;
  payerLess: boolean;
}

function amountFromAtomic(raw: unknown, decimals: unknown): string | null {
  const value = Number(raw);
  const places = Number(decimals);
  if (!Number.isFinite(value) || !Number.isFinite(places) || places < 0) return null;
  const human = value / 10 ** places;
  if (places >= 2) return human.toFixed(2);
  return String(human);
}

function hasForbiddenKey(value: unknown): boolean {
  if (Array.isArray(value)) return value.some(hasForbiddenKey);
  if (!value || typeof value !== "object") return false;
  for (const [key, child] of Object.entries(value as Record<string, unknown>)) {
    const lowered = key.toLowerCase();
    if (
      lowered.includes("payer") ||
      lowered.includes("owner") ||
      lowered.includes("private_key") ||
      lowered.includes("secret") ||
      lowered.endsWith("_key") ||
      lowered === "key"
    ) {
      return true;
    }
    if (hasForbiddenKey(child)) return true;
  }
  return false;
}

/**
 * Read the mirrored sanitized Gate 2 evidence JSON (copied verbatim from
 * docs/evidence/phase2/summary.json) for the landing proof strip.
 */
export async function loadLandingMainnetProof(): Promise<LandingMainnetProof | null> {
  try {
    const file = path.join(
      process.cwd(),
      "public",
      "evidence",
      "phase2-summary.json",
    );
    const data = JSON.parse(await readFile(file, "utf8")) as Record<string, unknown>;
    const asset = (data.asset ?? {}) as Record<string, unknown>;
    const deposit = (data.deposit ?? {}) as Record<string, unknown>;
    const transfer = (data.transfer ?? {}) as Record<string, unknown>;
    const receipt = (transfer.receipt ?? {}) as Record<string, unknown>;
    const details = (receipt.details ?? {}) as Record<string, unknown>;
    const audit = (receipt.receipt ?? {}) as Record<string, unknown>;
    const opening = typeof audit.opening === "string" ? audit.opening : "";
    let evidenceHash = "";
    if (opening.includes("\n")) {
      try {
        const parsed = JSON.parse(opening.split("\n").slice(1).join("\n")) as Record<
          string,
          unknown
        >;
        if (typeof parsed.evidenceHash === "string") evidenceHash = parsed.evidenceHash;
      } catch {
        evidenceHash = "";
      }
    }
    const amountHuman = amountFromAtomic(
      transfer.amount ?? deposit.amount,
      asset.decimals,
    );
    if (!amountHuman || typeof asset.symbol !== "string") return null;
    let terms: unknown = {};
    if (typeof audit.terms === "string") {
      try {
        terms = JSON.parse(audit.terms);
      } catch {
        terms = {};
      }
    }
    return {
      amountHuman,
      symbol: asset.symbol,
      settledAt: typeof details.settled_at === "string" ? details.settled_at : "",
      status: typeof receipt.status === "string" ? receipt.status : "",
      leafIndex: typeof audit.leaf_index === "string" ? audit.leaf_index : "",
      evidenceHash,
      depositTx: typeof deposit.tx_hash === "string" ? deposit.tx_hash : "",
      confidential: details.confidential === true,
      payerLess: !hasForbiddenKey(details) && !hasForbiddenKey(terms),
    };
  } catch {
    return null;
  }
}
