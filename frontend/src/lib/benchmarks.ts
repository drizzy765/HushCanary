import { readFile } from "node:fs/promises";
import path from "node:path";

import type { BenchmarkFile } from "@/lib/types";

async function readBenchmark(filename: string): Promise<BenchmarkFile> {
  const file = path.join(process.cwd(), "public", "benchmarks", filename);
  return JSON.parse(await readFile(file, "utf8")) as BenchmarkFile;
}

export async function loadBenchmarks() {
  const [offline, deepseek, fixtures] = await Promise.all([
    readBenchmark("2026-12-25-offline-expanded.json"),
    readBenchmark("2026-12-24-deepseek-deepseek-flash.json"),
    readBenchmark("2026-12-24-b4-b5-fixtures.json"),
  ]);
  return { offline, deepseek, fixtures };
}
