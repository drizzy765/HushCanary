export const RECEIPT_LEAF_INDEX = "22216";
export const RECEIPT_ORIGIN = "api.agentsonintents.com/log";
export const RECEIPT_EVIDENCE_HASH =
  "6e54e5ef7750fe33091ee8ca9af25a9f5828e21d5a69ee53906bafc1e69947f5";

const FORBIDDEN_KEY_MARKERS = [
  "payer",
  "owner",
  "private_key",
  "secret",
  "signing_key",
  "seed",
  "mnemonic",
];

export interface ReceiptProofInput {
  terms: string | null;
  evidenceHash: string | null;
  leafIndex: string | null;
  origin: string | null;
  receiptStatus: string | null;
  transferStatus: string | null;
  depositStatus: string | null;
  confidential: boolean;
  payerLess: boolean;
  depositTx: string | null;
  amountHuman: string | null;
  symbol: string | null;
  intentHash: string | null;
  settledAt: string | null;
  correlationId: string | null;
}

export interface ReceiptProofCheck {
  id: string;
  label: string;
  detail: string;
  ok: boolean;
}

export interface ReceiptProofVerification {
  verified: boolean;
  computedHash: string;
  expectedHash: string;
  checks: ReceiptProofCheck[];
}

type JsonRecord = Record<string, unknown>;

function asRecord(value: unknown): JsonRecord | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  return value as JsonRecord;
}

function asString(value: unknown): string | null {
  return typeof value === "string" && value.length > 0 ? value : null;
}

function evidenceHashFromOpening(opening: string | null): string | null {
  if (!opening) return null;
  const newline = opening.indexOf("\n");
  if (newline < 0) return null;
  try {
    const parsed = JSON.parse(opening.slice(newline + 1)) as unknown;
    const record = asRecord(parsed);
    return record ? asString(record.evidenceHash) : null;
  } catch {
    return null;
  }
}

function hasForbiddenKey(value: unknown): boolean {
  if (Array.isArray(value)) return value.some(hasForbiddenKey);
  const record = asRecord(value);
  if (!record) return false;
  for (const [key, child] of Object.entries(record)) {
    const lowered = key.toLowerCase();
    if (
      FORBIDDEN_KEY_MARKERS.some((marker) => lowered.includes(marker)) ||
      lowered.endsWith("_key") ||
      lowered === "key"
    ) {
      return true;
    }
    if (hasForbiddenKey(child)) return true;
  }
  return false;
}

function formatAmount(raw: unknown, decimals: unknown): string | null {
  if (raw === null || raw === undefined || raw === "") return null;
  const value = Number(raw);
  const places = Number(decimals);
  if (!Number.isFinite(value) || !Number.isFinite(places) || places < 0) return null;
  const human = value / 10 ** places;
  if (places >= 2) return human.toFixed(2);
  return String(human);
}

export function receiptProofInputFromSummary(raw: unknown): ReceiptProofInput | null {
  const data = asRecord(raw);
  if (!data) return null;
  const asset = asRecord(data.asset);
  const deposit = asRecord(data.deposit);
  const transfer = asRecord(data.transfer);
  const receipt = asRecord(transfer?.receipt);
  const details = asRecord(receipt?.details);
  const audit = asRecord(receipt?.receipt);
  if (!asset || !deposit || !transfer || !receipt || !details || !audit) return null;

  const terms = asString(audit.terms);
  let termsPayload: unknown = null;
  if (terms) {
    try {
      termsPayload = JSON.parse(terms);
    } catch {
      termsPayload = null;
    }
  }
  const payerLess =
    termsPayload !== null && !hasForbiddenKey(details) && !hasForbiddenKey(termsPayload);

  return {
    terms,
    evidenceHash: evidenceHashFromOpening(asString(audit.opening)),
    leafIndex:
      asString(audit.leaf_index) ??
      (audit.leaf_index != null ? String(audit.leaf_index) : null),
    origin: asString(audit.origin),
    receiptStatus: asString(receipt.status),
    transferStatus: asString(transfer.status),
    depositStatus: asString(deposit.status),
    confidential: details.confidential === true,
    payerLess,
    depositTx: asString(deposit.tx_hash),
    amountHuman: formatAmount(transfer.amount ?? deposit.amount, asset.decimals),
    symbol: asString(asset.symbol),
    intentHash: asString(details.intent_hash),
    settledAt: asString(details.settled_at),
    correlationId: asString(receipt.correlation_id) ?? asString(transfer.correlation_id),
  };
}

async function sha256Hex(text: string): Promise<string> {
  if (!globalThis.crypto?.subtle) {
    throw new Error("Web Crypto SHA-256 is unavailable in this browser.");
  }
  const digest = await globalThis.crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(text),
  );
  return Array.from(new Uint8Array(digest))
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
}

export async function verifyReceiptProof(
  input: ReceiptProofInput,
): Promise<ReceiptProofVerification> {
  const computedHash = input.terms ? await sha256Hex(input.terms) : "";
  const expectedHash = RECEIPT_EVIDENCE_HASH;
  const hashMatches = Boolean(
    computedHash &&
      input.evidenceHash &&
      computedHash === input.evidenceHash &&
      computedHash === expectedHash,
  );
  const leafMatches =
    input.leafIndex === RECEIPT_LEAF_INDEX && input.origin === RECEIPT_ORIGIN;
  const settlementMatches = Boolean(
    input.receiptStatus === "PROVEN" &&
      input.transferStatus === "SUCCESS" &&
      input.confidential &&
      input.amountHuman === "1.00" &&
      input.symbol === "USDC",
  );
  const hasDepositTx = Boolean(input.depositTx);

  const checks: ReceiptProofCheck[] = [
    {
      id: "sha256",
      label: "SHA-256 of committed receipt terms matches audit evidenceHash",
      detail: computedHash
        ? `SHA-256(committed terms) = ${computedHash}`
        : "No committed terms payload was found to hash.",
      ok: hashMatches,
    },
    {
      id: "receipt",
      label: `Mainnet NEAR Intents receipt #${RECEIPT_LEAF_INDEX}`,
      detail: `leaf #${input.leafIndex ?? "—"} · ${input.origin ?? "origin missing"}`,
      ok: leafMatches,
    },
    {
      id: "settlement",
      label: "PROVEN confidential settlement",
      detail: `receipt ${input.receiptStatus ?? "—"} · transfer ${
        input.transferStatus ?? "—"
      } · confidential ${input.confidential ? "true" : "false"} · ${
        input.amountHuman ?? "—"
      } ${input.symbol ?? ""}`.trim(),
      ok: settlementMatches,
    },
    {
      id: "payer_less",
      label: "Payer-less receipt",
      detail: input.payerLess
        ? "No payer, owner, or key fields in details or terms."
        : "Forbidden payer/owner/key field present or terms unparseable.",
      ok: input.payerLess,
    },
    {
      id: "deposit",
      label: "Explorer-verifiable deposit transaction",
      detail: input.depositTx
        ? `${input.depositTx.slice(0, 12)}…${input.depositTx.slice(-8)}`
        : "Deposit transaction hash missing.",
      ok: hasDepositTx,
    },
  ];

  return {
    verified: checks.every((check) => check.ok),
    computedHash,
    expectedHash,
    checks,
  };
}
