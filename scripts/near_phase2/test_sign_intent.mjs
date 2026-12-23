// Offline tests for sign_intent.mjs. Uses a throwaway key and no network.
import assert from "node:assert/strict";
import { createHash, createPublicKey, randomBytes, verify } from "node:crypto";
import {
  decodeSignedDelegate,
  encodeDelegateAction,
  KeyPair,
} from "near-api-js";
import {
  signGeneratedIntent,
  signNep366Payload,
  signNep413Payload,
} from "./sign_intent.mjs";

const ED25519_SPKI_PREFIX = Buffer.from("302a300506032b6570032100", "hex");

function publicKeyObject(keyPair) {
  const raw = Buffer.from(keyPair.getPublicKey().data);
  return createPublicKey({
    key: Buffer.concat([ED25519_SPKI_PREFIX, raw]),
    format: "der",
    type: "spki",
  });
}

// Minimal Borsh encoding for the NEP-413 signed message payload.
function borshString(value) {
  const bytes = Buffer.from(value, "utf8");
  const len = Buffer.alloc(4);
  len.writeUInt32LE(bytes.length);
  return Buffer.concat([len, bytes]);
}

function nep413Digest(payload) {
  const prefix = Buffer.alloc(4);
  prefix.writeUInt32LE(2147484061);
  const nonce = Buffer.from(payload.nonce, "base64");
  const body = Buffer.concat([
    prefix,
    borshString(payload.message),
    nonce,
    borshString(payload.recipient),
    Buffer.from([0]), // callbackUrl: Option::None
  ]);
  return createHash("sha256").update(body).digest();
}

async function testNep413() {
  const keyPair = KeyPair.fromRandom("ed25519");
  const payload = {
    message: JSON.stringify({ agent: "a".repeat(64), action: "grant_issue" }),
    recipient: "api.agentsonintents.com",
    nonce: randomBytes(32).toString("base64"),
  };
  const signed = await signNep413Payload(keyPair, "owner.testnet", payload);
  assert.equal(signed.standard, "nep413");
  assert.deepEqual(signed.payload, payload);
  assert.equal(signed.public_key, keyPair.getPublicKey().toString());
  const signature = Buffer.from(signed.signature, "base64");
  assert.equal(signature.length, 64);
  assert.equal(
    verify(null, nep413Digest(payload), publicKeyObject(keyPair), signature),
    true,
    "nep413 signature must verify against the payload digest",
  );
}

async function testNep366() {
  const keyPair = KeyPair.fromRandom("ed25519");
  const payload = {
    receiverId: "outlayer.near",
    actions: [
      {
        type: "FunctionCall",
        params: {
          methodName: "create_wallet_policy",
          args: { owner: "owner.testnet", nonce: "1" },
          gas: "100000000000000",
          deposit: "0",
        },
      },
    ],
  };
  const signed = await signNep366Payload(keyPair, "owner.testnet", payload, {
    accessKeyOverride: { nonce: 5, block_height: 100 },
  });
  assert.equal(signed.standard, "nep366");
  assert.deepEqual(signed.payload, payload);
  const decoded = decodeSignedDelegate(Buffer.from(signed.signed_delegate, "base64"));
  assert.equal(decoded.delegateAction.senderId, "owner.testnet");
  assert.equal(decoded.delegateAction.receiverId, "outlayer.near");
  assert.equal(decoded.delegateAction.publicKey.toString(), keyPair.getPublicKey().toString());
  assert.equal(decoded.delegateAction.nonce, 6n);
  assert.equal(decoded.delegateAction.maxBlockHeight, 220n);
  const action = decoded.delegateAction.actions[0];
  assert.equal(action.functionCall.methodName, "create_wallet_policy");
  const digest = createHash("sha256").update(encodeDelegateAction(decoded.delegateAction)).digest();
  const signature = Buffer.from(decoded.signature.data);
  assert.equal(verify(null, digest, publicKeyObject(keyPair), signature), true);
}

async function testDispatchErrors() {
  const keyPair = KeyPair.fromRandom("ed25519");
  await assert.rejects(
    () =>
      signGeneratedIntent(
        { signer: { type: "near", account_id: "a" }, intent: { standard: "eip712", payload: {} } },
        keyPair,
      ),
    /unsupported_signing_standard/,
  );
  await assert.rejects(
    () =>
      signGeneratedIntent(
        {
          signer: { type: "near", account_id: "alice.near" },
          intent: { standard: "nep413", payload: { message: "x", recipient: "r", nonce: Buffer.alloc(32).toString("base64") } },
        },
        keyPair,
        { accountId: "bob.near" },
      ),
    /owner_account_mismatch/,
  );
}

await testNep413();
await testNep366();
await testDispatchErrors();
console.log("sign_intent tests OK");
