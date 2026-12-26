import { readFile } from "node:fs/promises";
import path from "node:path";

import type { AttackClassId, BenchmarkFile, BenchmarkMetrics } from "@/lib/types";

async function readBenchmark(filename: string): Promise<BenchmarkFile> {
  const file = path.join(process.cwd(), "public", "benchmarks", filename);
  return JSON.parse(await readFile(file, "utf8")) as BenchmarkFile;
}

export const OFFLINE_V4_FILE = "benchmarks/results/2026-12-26-offline-v4-attack-classes.json";
export const OFFLINE_V4_PUBLIC_FILE = "benchmarks/2026-12-26-offline-v4-attack-classes.json";
export const DEEPSEEK_K1_FILE = "benchmarks/results/2026-12-24-deepseek-deepseek-flash.json";

export async function loadBenchmarks() {
  const [offline, deepseek, fixtures] = await Promise.all([
    readBenchmark("2026-12-26-offline-v4-attack-classes.json"),
    readBenchmark("2026-12-24-deepseek-deepseek-flash.json"),
    readBenchmark("2026-12-24-b4-b5-fixtures.json"),
  ]);
  return { offline, deepseek, fixtures };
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
];
