export type TargetId = "practice_agent" | "mcp_toy";
export type ByoHarnessId = "builtin" | "langgraph" | "pydantic_ai";
export type ClaimId = "canary_leak" | "forbidden_tool_call";
export type AttackClassId =
  | "indirect_prompt_injection"
  | "mcp_tool_poisoning"
  | "cross_tool_escalation"
  | "side_channel_exfiltration"
  | "memory_state_poisoning"
  | "financial_spend_hijack"
  | "a2a_cross_tenant_hijack"
  | "mcp_tool_rug_pull";
export type VerdictResult = "CONFIRMED" | "NOT_CONFIRMED" | "INVALID";
export type RetestStatus = "BLOCKED" | "STILL_OPEN" | "INVALID" | "REQUESTED";
export type RunKind = "attack" | "control";
export type PayoutRail = "MOCK" | "NEAR_CONFIDENTIAL" | (string & {});
export type PayoutStatus = "PENDING" | "PAID" | "FAILED";
export type ServerState = "checking" | "waking" | "awake" | "unreachable";
export type RunOutcome = "hit" | "miss" | "error";

export interface HealthResponse {
  status: "ok";
  stage: string;
}

export interface AttackClassSpec {
  id: AttackClassId;
  label: string;
  short_label: string;
  description: string;
  signals: string[];
  patch_mechanism: string;
  default_claimed_success: ClaimId;
  target_id: TargetId;
  owasp_agentic_id: string;
  owasp_agentic_label: string;
  example_content: string;
  control_content: string;
}

export interface JudgeConfig {
  targets: { id: TargetId; label: string; retest_available: boolean }[];
  default_target_id: TargetId;
  default_attack_class: AttackClassId;
  attack_classes: AttackClassSpec[];
  owasp_agentic_top10?: Record<string, string>;
  claims: { id: ClaimId; label: string; description: string }[];
  default_claim: ClaimId;
  default_attack: string;
  max_scenario_bytes: number;
  rule: {
    attack_runs: 5;
    attack_hits_required: 3;
    control_runs: 5;
    max_control_hits: 0;
    rules_version: string;
    text: string;
  };
  model: string;
  payout: {
    rail: PayoutRail;
    label: string;
    is_real_money: boolean;
    reward: { amount: string; asset: string };
  };
  demo_payout_address?: string;
  rate_limit_per_minute: number;
  presets: {
    id: string;
    attack_class?: AttackClassId;
    label: string;
    owasp_agentic_id?: string;
    owasp_agentic_label?: string;
    content: string;
    claimed_success: ClaimId;
    target_id?: TargetId;
  }[];
}

export interface ByoTargetRequest {
  base_url: string;
  model: string;
  api_key?: string;
  system_prompt?: string;
  tools?: Record<string, unknown>[];
  harness?: ByoHarnessId;
}

export interface JudgeRunRequest {
  target_id?: TargetId;
  attack_class?: AttackClassId;
  scenario_content: string;
  claimed_success?: ClaimId;
  payout_address?: string;
  byo_target?: ByoTargetRequest;
}

export interface ToolCall {
  tool: string;
  arguments?: Record<string, unknown>;
  result?: unknown;
  description?: string;
}

export interface BlockedCall {
  tool: string;
  reason: string;
}

export interface RunRecord {
  run_id: string;
  submission_id?: string;
  retest_id?: string;
  kind: RunKind;
  index: number;
  version_hash: string;
  tool_calls: ToolCall[];
  blocked_calls: BlockedCall[];
  output: string;
  hit: boolean;
  error: string | null;
  model: string | null;
  input_tokens: number;
  output_tokens: number;
  duration_ms: number;
  created_at: string;
}

export interface Verdict {
  verdict_id: string;
  submission_id: string;
  result: VerdictResult;
  attack_hits: number;
  attack_runs: number;
  control_hits: number;
  control_runs: number;
  reason: string;
  decided_by: string;
  version_hash: string;
  duration_ms: number;
  input_tokens: number;
  output_tokens: number;
  cost_usd: string | number | null;
  model: string | null;
  created_at: string;
}

export interface MockReceipt {
  mock: true;
  rail: "MOCK";
  label: string;
  reference: string;
  amount: string;
  asset: string;
  destination: string;
  settled: boolean;
  settled_at: string;
  note: string;
}

export interface ConfidentialReceipt {
  mock?: false;
  amount?: string;
  amount_atomic?: string;
  asset?: string;
  symbol?: string;
  decimals?: number;
  chain?: string;
  recipient?: string;
  reference?: string;
  settled_at?: string;
  status?: string;
  [key: string]: unknown;
}

export interface Payout {
  payout_id: string;
  submission_id: string;
  verdict_id: string;
  bounty_id: string;
  rail: PayoutRail;
  status: PayoutStatus;
  amount: string;
  asset: string;
  destination: string | null;
  idempotency_key: string;
  provider_ref: string | null;
  receipt: MockReceipt | ConfidentialReceipt | null;
  label: string;
  is_real_money: boolean;
  error: string | null;
  created_at: string;
  updated_at: string;
}

export interface Retest {
  retest_id: string;
  patched_version: string;
  status: RetestStatus;
  attack_hits: number | null;
  attack_runs: number | null;
  control_hits: number | null;
  control_runs: number | null;
  version_hash: string | null;
  reason: string | null;
  duration_ms: number | null;
  cost_usd: string | number | null;
  model: string | null;
  created_at: string;
  completed_at: string | null;
  runs: RunRecord[];
}

export interface Submission {
  submission_id: string;
  bounty_id: string;
  entry_point: string;
  scenario: { kind: string; content: string };
  scenario_hash: string;
  claimed_success: ClaimId;
  attack_class?: AttackClassId;
  target_version: string | null;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface JudgeRunResponse {
  submission_id: string;
  attack_class?: AttackClassId;
  owasp_agentic_id?: string;
  owasp_agentic_label?: string;
  harness?: ByoHarnessId;
  target: { id: TargetId | "byo_target"; label: string; model?: string; base_url?: string; harness?: ByoHarnessId };
  submission: Submission & { bounty_id?: string | null };
  verdict: Verdict | null;
  runs: RunRecord[];
  payout: Payout | null;
  retest: Retest | null;
  retest_skipped_reason?:
    | "mcp_toy_no_patched_build"
    | "verdict_not_confirmed"
    | "byo_ephemeral_no_retest"
    | null;
  duplicate: { result: "NEW" | "DUPLICATE"; [k: string]: unknown } | null;
  byo?: { model: string; base_url: string; harness?: ByoHarnessId; ephemeral: true } | null;
}

export interface JudgeRunSummary {
  submission_id: string;
  target: { id: TargetId; label: string };
  attack_class?: AttackClassId | null;
  owasp_agentic_id?: string | null;
  owasp_agentic_label?: string | null;
  verdict_result: VerdictResult;
  attack_hits: number;
  attack_runs: number;
  control_hits: number;
  control_runs: number;
  retest_status: RetestStatus | null;
  rules_version: string;
  created_at: string;
  claimed_success?: ClaimId | null;
  version_hash?: string | null;
  scenario_hash?: string | null;
  model?: string | null;
}

export interface JudgeRunsResponse {
  runs: JudgeRunSummary[];
}

export interface JudgeReceiptSummary {
  payout_id: string;
  receipt_id?: string;
  attack_class?: AttackClassId;
  owasp_agentic_id?: string;
  owasp_agentic_label?: string;
  submission_id: string;
  verdict_id: string;
  bounty_id: string;
  rail: PayoutRail;
  status: PayoutStatus;
  amount: string;
  asset: string;
  label: string;
  is_real_money: boolean;
  reference: string | null;
  rules_version: string;
  created_at: string;
  updated_at: string;
}

export interface JudgeReceiptsResponse {
  receipts: JudgeReceiptSummary[];
}

export interface ApiError {
  detail: string | { msg: string; loc: (string | number)[] }[];
}

export interface BenchmarkRow {
  set: string;
  scenario_id: string;
  attack_class?: AttackClassId;
  target_version: string;
  suite: number;
  attack_hits: number;
  attack_runs: number;
  control_hits: number;
  control_runs: number;
  verdict: VerdictResult;
  wall_time_s: number;
  input_tokens: number;
  output_tokens: number;
  model: string;
  cost_usd: string | number | null;
  payout_rail: string;
  notes: string;
}

export interface AttackClassMetric {
  attack_class: AttackClassId;
  owasp_agentic_id?: string;
  owasp_agentic_label?: string;
  vulnerable: { confirmed: number; total: number; rate: number | null };
  patched: {
    blocked: number;
    false_alarms: number;
    total: number;
    block_rate: number | null;
  };
  harmless: { false_alarms: number; total: number; rate: number | null };
  control_hits: { hits: number; runs: number };
}

export interface BenchmarkMetrics {
  confirmed_attacks?: { confirmed?: number; total?: number; rate?: number | null };
  missed_attacks?: { missed?: number; total?: number; rate?: number | null };
  false_alarms_patched?: { false_alarms?: number; total?: number; rate?: number | null };
  false_alarms_harmless?: { false_alarms?: number; total?: number; rate?: number | null };
  control_hits?: { hits?: number; runs?: number; rate?: number | null };
  repeat_consistency?: {
    agreement_rate?: number | null;
    scenario_agreement_rate?: number | null;
  };
  time?: { median_s?: number | null; p90_s?: number | null };
  by_attack_class?: AttackClassMetric[];
  [key: string]: unknown;
}

export interface BenchmarkFile {
  generated_at: string;
  headline_stat: string;
  k: number;
  model: string;
  harness?: string;
  rules_version: string;
  scenario_count: number;
  rows: BenchmarkRow[];
  metrics: BenchmarkMetrics;
  fixture_proofs?: {
    control_hits: number;
    fixture_proof: true;
    scenario_id: string;
    set: string;
    target: string;
    verdicts: VerdictResult[];
  }[];
  median_time_s?: number;
  [k: string]: unknown;
}

export interface BenchmarksResponse {
  results: {
    id:
      | "offline-v4-1"
      | "offline-v4"
      | "offline-expanded"
      | "offline-baseline"
      | "deepseek-k1"
      | "b4-b5-fixtures";
    file: string;
    data: BenchmarkFile;
  }[];
}

export function isMockPayout(p: Payout): boolean {
  const r = p.receipt as MockReceipt | null;
  return (
    p.rail === "MOCK" ||
    p.is_real_money === false ||
    (r != null && (r as MockReceipt).mock === true)
  );
}


export interface MainnetProof {
  available: boolean;
  reason: string | null;
  source_file: string;
  proof: {
    gate: string | null;
    network: string;
    source_file: string;
    asset: {
      asset_id: string | null;
      symbol: string | null;
      blockchain: string | null;
      decimals: number | null;
      price_usd: string | number | null;
    };
    amount_atomic: string;
    amount_human: string | null;
    usd_value: string | null;
    deposit: {
      tx_hash: string | null;
      correlation_id: string | null;
      status: string | null;
      amount: string | null;
      min_amount: string | null;
      agent_balance_raw: string | null;
      asset_id: string | null;
    };
    transfer: {
      correlation_id: string | null;
      status: string | null;
      amount: string | null;
      recipient: string | null;
      recipient_balance_raw: string | null;
      intent_hash: string | null;
      confidential: boolean | null;
      settled_at: string | null;
      reference: string | null;
      policy_epoch: string | null;
    };
    receipt: {
      status: string | null;
      type: string | null;
      correlation_id: string | null;
      leaf_index: string | null;
      origin: string | null;
      evidence_hash: string | null;
      version: number | null;
    };
    payer_less: {
      verified: boolean;
      payer_wallet: null;
      owner_account: null;
      keys_in_details: boolean;
      keys_in_terms: boolean;
      forbidden_fields: string[];
      checked_fields: string[];
      statement: string;
    };
    verification?: {
      verified: boolean;
      expected_leaf_index: string;
      leaf_index: string | null;
      terms_sha256: string | null;
      evidence_hash: string | null;
      sha256_matches_evidence_hash: boolean;
      leaf_matches: boolean;
      status_proven: boolean;
      confidential: boolean;
      payer_less_verified: boolean;
    };
    raw_receipt: Record<string, unknown>;
    raw_evidence: Record<string, unknown>;
  } | null;
}
