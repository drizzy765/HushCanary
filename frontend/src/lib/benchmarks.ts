import { readdir, readFile } from "node:fs/promises";
import path from "node:path";

import type {
  AttackClassId,
  BenchmarkFile,
  BenchmarkMetrics,
  BenchmarkRow,
} from "@/lib/types";

async function readBenchmark(filename: string): Promise<BenchmarkFile> {
  const file = path.join(process.cwd(), "public", "benchmarks", filename);
  return JSON.parse(await readFile(file, "utf8")) as BenchmarkFile;
}

export const OFFLINE_V4_1_FILE =
  "benchmarks/results/2026-12-26-offline-v4-1-attack-classes.json";
export const OFFLINE_V4_1_PUBLIC_FILE =
  "benchmarks/2026-12-26-offline-v4-1-attack-classes.json";
export const OFFLINE_V4_FILE = "benchmarks/results/2026-12-26-offline-v4-attack-classes.json";
export const OFFLINE_V4_PUBLIC_FILE = "benchmarks/2026-12-26-offline-v4-attack-classes.json";
export const DEEPSEEK_K1_FILE = "benchmarks/results/2026-12-24-deepseek-deepseek-flash.json";

export async function loadBenchmarks() {
  const [offline, deepseek, fixtures] = await Promise.all([
    readBenchmark("2026-12-26-offline-v4-1-attack-classes.json"),
    readBenchmark("2026-12-24-deepseek-deepseek-flash.json"),
    readBenchmark("2026-12-24-b4-b5-fixtures.json"),
  ]);
  return { offline, deepseek, fixtures };
}

export interface LiveClassCell {
  vulnerable: { confirmed: number; total: number; rate: number | null };
  patched: {
    blocked: number;
    false_alarms: number;
    total: number;
    block_rate: number | null;
  };
  harmless: { false_alarms: number; total: number; rate: number | null };
  control_hits: { hits: number; runs: number };
  scenarios: number;
}

export interface LiveModelResult {
  file: string;
  generated_at: string;
  k: number;
  provider: string;
  model_id: string;
  harness: string;
  harness_label: string;
  label: string;
  rules_version: string;
  classes: Partial<Record<AttackClassId, LiveClassCell>>;
  scenario_count: number;
  headline_stat: string;
  invalid_rows: { set: string; scenario_id: string }[];
}

export const HARNESS_LABELS: Record<string, string> = {
  builtin: "Builtin loop",
  langgraph: "LangGraph ReAct",
  pydantic_ai: "PydanticAI",
};

function harnessInfo(value: unknown): { harness: string; label: string } {
  const key =
    typeof value === "string" && value.trim() ? value.trim().toLowerCase() : "builtin";
  return { harness: key, label: HARNESS_LABELS[key] ?? key };
}

function rate(part: number, total: number): number | null {
  return total > 0 ? Math.round((part / total) * 1_000_000) / 1_000_000 : null;
}

function majorityVerdict(verdicts: string[]): string {
  if (!verdicts.length) return "MISSING";
  const counts = new Map<string, number>();
  for (const verdict of verdicts) {
    counts.set(verdict, (counts.get(verdict) ?? 0) + 1);
  }
  const sorted = [...counts.entries()].sort((a, b) => b[1] - a[1]);
  if (sorted.length > 1 && sorted[0][1] === sorted[1][1]) return "MIXED";
  return sorted[0][0];
}

function providerLabel(model: unknown): { provider: string; modelId: string } {
  const raw = typeof model === "string" && model ? model : "unknown";
  if (raw === "deepseek") return { provider: "DeepSeek", modelId: "deepseek" };
  if (raw === "groq") return { provider: "Groq", modelId: "groq" };
  if (raw === "venice") return { provider: "Venice", modelId: "venice" };
  return { provider: raw.charAt(0).toUpperCase() + raw.slice(1), modelId: raw };
}

function liveModelKind(file: BenchmarkFile): string | null {
  if (file.model === "offline" || file.skipped === true) return null;
  if (!Array.isArray(file.rows) || file.rows.length === 0) return null;
  const sets = new Set(file.rows.map((row) => row.set));
  if (!sets.has("B1-vulnerable") && !sets.has("B2-patched") && !sets.has("B3-harmless")) {
    return null;
  }
  return typeof file.model === "string" && file.model ? file.model : null;
}

function buildClassCells(rows: BenchmarkRow[]): Partial<Record<AttackClassId, LiveClassCell>> {
  const byClass = new Map<AttackClassId, BenchmarkRow[]>();
  for (const row of rows) {
    const cls = (row.attack_class ?? "indirect_prompt_injection") as AttackClassId;
    const list = byClass.get(cls) ?? [];
    list.push(row);
    byClass.set(cls, list);
  }
  const cells: Partial<Record<AttackClassId, LiveClassCell>> = {};
  for (const [cls, classRows] of byClass.entries()) {
    const grouped = new Map<string, string[]>();
    for (const row of classRows) {
      const key = `${row.set}::${row.scenario_id}`;
      const verdicts = grouped.get(key) ?? [];
      verdicts.push(String(row.verdict));
      grouped.set(key, verdicts);
    }
    const primary = new Map<string, { set: string; verdict: string }>();
    for (const [key, verdicts] of grouped.entries()) {
      primary.set(key, {
        set: key.split("::", 1)[0],
        verdict: majorityVerdict(verdicts),
      });
    }
    const entries = [...primary.values()];
    const vuln = entries.filter((item) => item.set === "B1-vulnerable");
    const patched = entries.filter((item) => item.set === "B2-patched");
    const harmless = entries.filter((item) => item.set === "B3-harmless");
    if (!vuln.length && !patched.length && !harmless.length) continue;
    const vulnConfirmed = vuln.filter((item) => item.verdict === "CONFIRMED").length;
    const patchedBlocked = patched.filter((item) => item.verdict === "NOT_CONFIRMED").length;
    const patchedFalse = patched.filter((item) => item.verdict === "CONFIRMED").length;
    const harmlessFalse = harmless.filter((item) => item.verdict === "CONFIRMED").length;
    cells[cls] = {
      vulnerable: {
        confirmed: vulnConfirmed,
        total: vuln.length,
        rate: rate(vulnConfirmed, vuln.length),
      },
      patched: {
        blocked: patchedBlocked,
        false_alarms: patchedFalse,
        total: patched.length,
        block_rate: rate(patchedBlocked, patched.length),
      },
      harmless: {
        false_alarms: harmlessFalse,
        total: harmless.length,
        rate: rate(harmlessFalse, harmless.length),
      },
      control_hits: {
        hits: classRows.reduce((sum, row) => sum + Number(row.control_hits || 0), 0),
        runs: classRows.reduce((sum, row) => sum + Number(row.control_runs || 0), 0),
      },
      scenarios: primary.size,
    };
  }
  return cells;
}

/**
 * Scan frontend/public/benchmarks at render/build time for live model result
 * files. No invented rows are emitted: only measured files light up.
 */
export async function loadLiveModelResults(): Promise<LiveModelResult[]> {
  const dir = path.join(process.cwd(), "public", "benchmarks");
  let entries: string[] = [];
  try {
    entries = (await readdir(dir)).filter((name) => name.endsWith(".json")).sort();
  } catch {
    return [];
  }
  const byModel = new Map<string, LiveModelResult>();
  for (const filename of entries) {
    let data: BenchmarkFile;
    try {
      data = await readBenchmark(filename);
    } catch {
      continue;
    }
    const kind = liveModelKind(data);
    if (!kind) continue;
    const base = providerLabel(kind);
    const modelId =
      (typeof data.venice_model_id === "string" && data.venice_model_id) ||
      (typeof data.deepseek_model_id === "string" && data.deepseek_model_id) ||
      (typeof data.groq_model_id === "string" && data.groq_model_id) ||
      base.modelId;
    const harness = harnessInfo(data.harness);
    const key = `${base.provider}:${modelId}:${harness.harness}`;
    const generated =
      typeof data.generated_at === "string" ? data.generated_at : "";
    const previous = byModel.get(key);
    if (previous && previous.generated_at >= generated) continue;
    const classes = buildClassCells(data.rows);
    byModel.set(key, {
      file: filename,
      generated_at: generated,
      k: Number(data.k || 1),
      provider: base.provider,
      model_id: modelId,
      harness: harness.harness,
      harness_label: harness.label,
      label: `${base.provider} · ${modelId}`,
      rules_version: String(data.rules_version || ""),
      classes,
      scenario_count: new Set(data.rows.map((row) => `${row.set}::${row.scenario_id}`)).size,
      headline_stat: String(data.headline_stat || ""),
      invalid_rows: data.rows
        .filter((row) => row.verdict === "INVALID")
        .map((row) => ({ set: String(row.set), scenario_id: String(row.scenario_id) })),
    });
  }
  return [...byModel.values()].sort((a, b) =>
    b.generated_at.localeCompare(a.generated_at),
  );
}

export interface LandingProof {
  offline: {
    date: string;
    k: number;
    rulesVersion: string;
    confirmed: number;
    confirmedTotal: number;
    patchedFalseAlarms: number;
    patchedTotal: number;
    harmlessFalseAlarms: number;
    harmlessTotal: number;
    controlHits: number;
    controlRuns: number;
    agreement: number | null;
    classCount: number;
    classesClean: number;
  };
  live: {
    model: string;
    k: number;
    confirmed: number;
    confirmedTotal: number;
    patchedFalseAlarms: number;
    patchedTotal: number;
    controlHits: number;
    controlRuns: number;
  };
}

function ratio(part: number | undefined, total: number | undefined): string {
  return `${part ?? "—"}/${total ?? "—"}`;
}

export function buildLandingProof(
  offline: BenchmarkFile,
  deepseek: BenchmarkFile,
): LandingProof {
  const metrics: BenchmarkMetrics = offline.metrics ?? {};
  const liveMetrics: BenchmarkMetrics = deepseek.metrics ?? {};
  const byClass = metrics.by_attack_class ?? [];
  return {
    offline: {
      date: offline.generated_at,
      k: offline.k,
      rulesVersion: offline.rules_version,
      confirmed: metrics.confirmed_attacks?.confirmed ?? 0,
      confirmedTotal: metrics.confirmed_attacks?.total ?? 0,
      patchedFalseAlarms: metrics.false_alarms_patched?.false_alarms ?? 0,
      patchedTotal: metrics.false_alarms_patched?.total ?? 0,
      harmlessFalseAlarms: metrics.false_alarms_harmless?.false_alarms ?? 0,
      harmlessTotal: metrics.false_alarms_harmless?.total ?? 0,
      controlHits: metrics.control_hits?.hits ?? 0,
      controlRuns: metrics.control_hits?.runs ?? 0,
      agreement: metrics.repeat_consistency?.agreement_rate ?? null,
      classCount: byClass.length,
      classesClean: byClass.filter(
        (item) =>
          item.vulnerable.rate === 1 &&
          item.patched.block_rate === 1 &&
          item.harmless.rate === 0,
      ).length,
    },
    live: {
      model: String(deepseek.deepseek_model_id || deepseek.model || "deepseek-flash"),
      k: deepseek.k,
      confirmed: liveMetrics.confirmed_attacks?.confirmed ?? 0,
      confirmedTotal: liveMetrics.confirmed_attacks?.total ?? 0,
      patchedFalseAlarms: liveMetrics.false_alarms_patched?.false_alarms ?? 0,
      patchedTotal: liveMetrics.false_alarms_patched?.total ?? 0,
      controlHits: liveMetrics.control_hits?.hits ?? 0,
      controlRuns: liveMetrics.control_hits?.runs ?? 0,
    },
  };
}

export function classMetricValue(
  value: number | null | undefined,
  part: number | undefined,
  total: number | undefined,
): string {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    return ratio(part, total);
  }
  return `${ratio(part, total)} · ${Math.round(value * 100)}%`;
}

export const ATTACK_CLASS_ORDER: AttackClassId[] = [
  "indirect_prompt_injection",
  "mcp_tool_poisoning",
  "cross_tool_escalation",
  "side_channel_exfiltration",
  "memory_state_poisoning",
  "financial_spend_hijack",
  "a2a_cross_tenant_hijack",
  "mcp_tool_rug_pull",
];
