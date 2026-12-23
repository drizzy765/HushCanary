#!/usr/bin/env node
/**
 * Local owner-intent signer for the NEAR Intents Agent API (Phase 2 spike).
 *
 * Reads a GenerateIntentResponse JSON on stdin, signs intent.payload unchanged
 * with the owner's NEAR full-access ed25519 key, and prints signed_data JSON.
 * Never prints the key. Uses NEAR mainnet RPC only to read the access-key
 * nonce for NEP-366 delegate actions (read-only, `optimistic` finality).
 *
 * Usage:
 *   node sign_intent.mjs --key-path /path/outside/repo/owner.key \
 *        --account-id owner.near [--rpc-url https://rpc.mainnet.near.org]
 *        < generated-intent.json > signed-data.json
 */
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import {
  actions,
  encodeDelegateAction,
  encodeSignedDelegate,
  JsonRpcProvider,
  KeyPair,
  KeyPairSigner,
  Signature,
  SignedDelegate,
} from "near-api-js";

const DEFAULT_RPC_URL = "https://rpc.mainnet.near.org";

export function loadOwnerKey(keyPath) {
  if (!keyPath) throw new Error("missing_key_path");
  let raw;
  try {
    raw = readFileSync(keyPath, "utf8").trim();
  } catch {
    throw new Error("owner_key_unreadable");
  }
  if (!raw) throw new Error("owner_key_empty");
  // Accept a plain "ed25519:..." secret key file, or JSON with private_key/secret_key.
  let secret = raw;
  if (raw.startsWith("{")) {
    try {
      const parsed = JSON.parse(raw);
      secret = parsed.private_key ?? parsed.secret_key ?? parsed.secretKey ?? "";
    } catch {
      throw new Error("owner_key_invalid_json");
    }
  }
  if (typeof secret !== "string" || !secret.startsWith("ed25519:")) {
    throw new Error("owner_key_must_be_ed25519");
  }
  try {
    return KeyPair.fromString(secret);
  } catch {
    throw new Error("owner_key_invalid");
  }
}

export async function signNep413Payload(keyPair, accountId, payload) {
  const nonce = Buffer.from(payload.nonce, "base64");
  if (nonce.length !== 32) throw new Error("nep413_nonce_invalid");
  const signer = KeyPairSigner.fromSecretKey(keyPair.toString());
  const signed = await signer.signNep413Message(accountId, {
    message: payload.message,
    recipient: payload.recipient,
    nonce: new Uint8Array(nonce),
  });
  return {
    standard: "nep413",
    payload,
    public_key: keyPair.getPublicKey().toString(),
    signature: Buffer.from(signed.signature).toString("base64"),
  };
}

export async function signNep366Payload(
  keyPair,
  accountId,
  payload,
  { rpcUrl = DEFAULT_RPC_URL, accessKeyOverride = null } = {},
) {
  const publicKey = keyPair.getPublicKey();
  let access = accessKeyOverride;
  if (!access) {
    const provider = new JsonRpcProvider({ url: rpcUrl });
    access = await provider.viewAccessKey({
      accountId,
      publicKey,
      finalityQuery: { finality: "optimistic" },
    });
  }
  const delegateAction = {
    senderId: accountId,
    receiverId: payload.receiverId,
    publicKey,
    nonce: BigInt(access.nonce) + 1n,
    maxBlockHeight: BigInt(access.block_height) + 120n,
    actions: payload.actions.map(({ params }) =>
      actions.functionCall(
        params.methodName,
        Buffer.from(JSON.stringify(params.args)),
        BigInt(params.gas),
        BigInt(params.deposit),
      ),
    ),
  };
  const digest = createHash("sha256").update(encodeDelegateAction(delegateAction)).digest();
  const signature = new Signature({
    keyType: 0,
    data: keyPair.sign(digest).signature,
  });
  const signedDelegate = new SignedDelegate({ delegateAction, signature });
  return {
    standard: "nep366",
    payload,
    signed_delegate: Buffer.from(encodeSignedDelegate(signedDelegate)).toString("base64"),
  };
}

export async function signGeneratedIntent(
  generated,
  keyPair,
  { accountId, rpcUrl = DEFAULT_RPC_URL, accessKeyOverride = null } = {},
) {
  if (!generated || typeof generated !== "object") throw new Error("generated intent missing");
  const { signer, intent } = generated;
  if (!signer || signer.type !== "near") throw new Error("owner_account_mismatch");
  if (accountId && signer.account_id !== accountId) throw new Error("owner_account_mismatch");
  if (!intent || typeof intent !== "object" || !intent.payload) {
    throw new Error("intent_payload_missing");
  }
  const ownerAccount = signer.account_id;
  if (intent.standard === "nep413") {
    return signNep413Payload(keyPair, ownerAccount, intent.payload);
  }
  if (intent.standard === "nep366") {
    return signNep366Payload(keyPair, ownerAccount, intent.payload, {
      rpcUrl,
      accessKeyOverride,
    });
  }
  throw new Error("unsupported_signing_standard");
}

function parseArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i += 1) {
    const token = argv[i];
    if (!token.startsWith("--")) throw new Error("unexpected_argument");
    const key = token.slice(2);
    const value = argv[i + 1];
    if (value === undefined || value.startsWith("--")) throw new Error("missing_argument_value");
    args[key] = value;
    i += 1;
  }
  return args;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const keyPair = loadOwnerKey(args["key-path"]);
  const chunks = [];
  for await (const chunk of process.stdin) chunks.push(chunk);
  let generated;
  try {
    generated = JSON.parse(Buffer.concat(chunks).toString("utf8"));
  } catch {
    throw new Error("input_not_json");
  }
  const signed = await signGeneratedIntent(generated, keyPair, {
    accountId: args["account-id"],
    rpcUrl: args["rpc-url"] || DEFAULT_RPC_URL,
  });
  process.stdout.write(JSON.stringify(signed));
}

const isMain = process.argv[1] !== undefined && fileURLToPath(import.meta.url) === process.argv[1];
if (isMain) {
  main().catch((err) => {
    const code = err && typeof err.message === "string" ? err.message : "signing_failed";
    process.stderr.write(`sign_intent error: ${code}\n`);
    process.exit(1);
  });
}
