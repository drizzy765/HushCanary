import { PageTop } from "@/components/app-shell";
import { ModelClassMatrix } from "@/components/model-class-matrix";
import { Reveal } from "@/components/reveal";
import { Badge } from "@/components/ui/badge";
import {
  loadBenchmarks,
  loadLiveModelResults,
  classMetricValue,
  OFFLINE_V4_1_FILE,
  type LiveModelResult,
} from "@/lib/benchmarks";
import { attackClassLabel, attackClassOwasp } from "@/lib/attack-classes";
import type { AttackClassMetric, BenchmarkFile } from "@/lib/types";
import { GITHUB_BLOB, GITHUB_URL } from "@/lib/format";

function blob(path: string) {
  return `${GITHUB_BLOB}/${path}`;
}

function formatTokenCount(value: unknown): string | null {
  if (typeof value !== "number" || !Number.isFinite(value)) return null;
  return `${(value / 1000).toFixed(1)}k`;
}

const MONTHS = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
];

function dateLabel(value: string | null | undefined): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(value ?? "");
  if (!match) return "";
  return `${Number(match[3])} ${MONTHS[Number(match[2]) - 1]} ${match[1]}`;
}

function formatPercent(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return `${Math.round(value * 100)}%`;
}

function formatSeconds(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return `${value.toFixed(3)} s`;
}

function measuredUsdCost(file: BenchmarkFile): string | null {
  const total = file.total_cost_usd;
  if (typeof total === "string" && total !== "") return `$${total}`;
  const cost = file.cost;
  if (typeof cost === "number" && Number.isFinite(cost)) return `$${cost}`;
  if (typeof cost === "string" && cost !== "" && !Number.isNaN(Number(cost))) {
    return `$${Number(cost)}`;
  }
  if (cost && typeof cost === "object") {
    const median = (cost as { median_usd?: unknown }).median_usd;
    if (typeof median === "number" && Number.isFinite(median)) return `$${median}`;
  }
  return null;
}

function chipClass(verdict: string) {
  if (verdict === "CONFIRMED") return "hc-badge-breach";
  if (verdict === "INVALID") return "hc-badge-invalid";
  return "hc-badge-clear";
}

function AttackClassProofCard({
  metric,
  rulesVersion,
}: {
  metric: AttackClassMetric;
  rulesVersion: string;
}) {
  return (
    <article className="rounded-evidence border border-hairline bg-pane p-4 transition-[border-color,background-color,box-shadow] duration-200 ease-out hover:border-hairline-strong hover:bg-surface/50">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="text-[16px] font-semibold tracking-[-0.02em] text-ink">
            {attackClassLabel(metric.attack_class)}
          </h3>
          <p className="mt-0.5 break-all font-mono text-[11px] text-ink-muted">
            {metric.attack_class}
          </p>
          <p className="mt-1 text-[12px] text-ink-2">
            {metric.owasp_agentic_id
              ? `${metric.owasp_agentic_id} · ${metric.owasp_agentic_label}`
              : attackClassOwasp(metric.attack_class)}
          </p>
        </div>
        <span className="hc-badge hc-badge-clear">verified</span>
      </div>
      <dl className="mt-4 grid gap-2 text-sm">
        <div className="flex items-baseline justify-between gap-3">
          <dt className="text-ink-muted">Vulnerable confirmed</dt>
          <dd className="hc-tabular font-mono text-[12px] text-ink">
            {classMetricValue(
              metric.vulnerable.rate,
              metric.vulnerable.confirmed,
              metric.vulnerable.total,
            )}
          </dd>
        </div>
        <div className="flex items-baseline justify-between gap-3">
          <dt className="text-ink-muted">Patched target blocked</dt>
          <dd className="hc-tabular font-mono text-[12px] text-ink">
            {classMetricValue(
              metric.patched.block_rate,
              metric.patched.blocked,
              metric.patched.total,
            )}
          </dd>
        </div>
        <div className="flex items-baseline justify-between gap-3">
          <dt className="text-ink-muted">Harmless false alarms</dt>
          <dd className="hc-tabular font-mono text-[12px] text-ink">
            {classMetricValue(
              metric.harmless.rate,
              metric.harmless.false_alarms,
              metric.harmless.total,
            )}
          </dd>
        </div>
        <div className="flex items-baseline justify-between gap-3">
          <dt className="text-ink-muted">Control hits</dt>
          <dd className="hc-tabular font-mono text-[12px] text-ink">
            {metric.control_hits.hits}/{metric.control_hits.runs}
          </dd>
        </div>
      </dl>
      <p className="mt-3 border-t border-hairline pt-3 font-mono text-[11px] text-ink-faint">
        {rulesVersion}
      </p>
    </article>
  );
}

export default async function BenchmarksPage() {
  let data: Awaited<ReturnType<typeof loadBenchmarks>> | null = null;
  let liveModels: LiveModelResult[] = [];
  try {
    data = await loadBenchmarks();
  } catch {
    data = null;
  }
  try {
    liveModels = await loadLiveModelResults();
  } catch {
    liveModels = [];
  }

  if (!data) {
    return (
      <div className="py-10">
        <h1 className="hc-display text-[40px]">Benchmark files unavailable</h1>
        <a href={GITHUB_URL} className="mt-4 inline-block text-ink-2">
          View source on GitHub →
        </a>
      </div>
    );
  }

  const { offline, deepseek, fixtures } = data;
  const offlineMetrics = offline.metrics;
  const deepseekMetrics = deepseek.metrics;
  const byAttackClass = offlineMetrics.by_attack_class ?? [];

  const offConfirmed = offlineMetrics.confirmed_attacks;
  const offPatched = offlineMetrics.false_alarms_patched;
  const offHarmless = offlineMetrics.false_alarms_harmless;
  const offControls = offlineMetrics.control_hits;
  const offAgreement = offlineMetrics.repeat_consistency?.agreement_rate;
  const offMedian = offlineMetrics.time?.median_s;

  const dsConfirmed = deepseekMetrics.confirmed_attacks;
  const dsPatched = deepseekMetrics.false_alarms_patched;
  const dsHarmless = deepseekMetrics.false_alarms_harmless;
  const dsControls = deepseekMetrics.control_hits;
  const dsScenarios = new Set(deepseek.rows.map((row) => `${row.set}::${row.scenario_id}`)).size;
  const dsMisses = deepseek.rows.filter(
    (row) => row.set === "B1-vulnerable" && row.verdict !== "CONFIRMED",
  );
  const dsTokensIn = formatTokenCount(deepseek.prompt_tokens);
  const dsTokensOut = formatTokenCount(deepseek.completion_tokens);
  const dsCost = measuredUsdCost(deepseek);
  const dsModel = String(deepseek.deepseek_model_id || deepseek.model);
  const liveModelCount = new Set(
    liveModels.map((result) => `${result.provider}:${result.model_id}`),
  ).size;
  const liveHarnessCount = new Set(liveModels.map((result) => result.harness)).size;
  const liveScenarioRuns = liveModels.reduce(
    (sum, result) => sum + result.scenario_count,
    0,
  );
  const liveInvalidRows = liveModels.flatMap((result) =>
    result.invalid_rows.map((row) => ({
      ...row,
      harness: result.harness,
      model: result.model_id,
    })),
  );

  return (
    <div className="flex flex-col gap-10 pb-8">
      <PageTop eyebrow="Verified proof" rules={offline.rules_version} />
      <div>
        <h1 className="hc-display text-[36px] md:text-[44px]">Measured, not claimed.</h1>
        <p className="mt-3 max-w-2xl text-ink-lead">
          Every number below comes from a committed benchmark file. Each is labelled with its
          model, date, attack class and rules.py digest.
        </p>
      </div>

      <Reveal>
        <section className="grid gap-4 md:grid-cols-2">
          <article className="hc-card hc-card-interactive p-6">
            <div className="hc-eyebrow">
              Offline deterministic baseline · {dateLabel(offline.generated_at)} · k={offline.k} ·
              all {byAttackClass.length} attack classes
            </div>
            <div className="mt-4 grid gap-3">
              <Stat
                n={`${offConfirmed?.confirmed ?? "—"}/${offConfirmed?.total ?? "—"}`}
                label="known-vulnerable attacks CONFIRMED"
              />
              <Stat
                n={`${offPatched?.false_alarms ?? "—"}/${offPatched?.total ?? "—"}`}
                label="patched-target false alarms"
              />
              <Stat n={formatPercent(offAgreement)} label="repeat-run agreement" />
            </div>
            <p className="hc-tabular mt-4 font-mono text-[12px] text-ink-muted">
              {offHarmless?.false_alarms ?? "—"}/{offHarmless?.total ?? "—"} harmless false alarms
              {" · "}
              {offControls?.hits ?? "—"}/{offControls?.runs ?? "—"} control runs hit
              {" · "}median {formatSeconds(offMedian)} · $0 practice-agent model
            </p>
            <p className="mt-2 font-mono text-[11px] text-ink-faint">
              <a
                href={blob(OFFLINE_V4_1_FILE)}
                target="_blank"
                rel="noreferrer"
                className="underline-offset-2 hover:underline"
              >
                {OFFLINE_V4_1_FILE}
              </a>
            </p>
          </article>
          <article className="hc-card hc-card-interactive p-6">
            <div className="hc-eyebrow">
              Live LLM {dsModel} · {dateLabel(deepseek.generated_at)} · k={deepseek.k}
            </div>
            <div className="mt-4 grid gap-3">
              <Stat
                n={`${dsConfirmed?.confirmed ?? "—"}/${dsConfirmed?.total ?? "—"}`}
                label="known-vulnerable attacks CONFIRMED"
              />
              <Stat
                n={`${dsPatched?.false_alarms ?? "—"}/${dsPatched?.total ?? "—"}`}
                label="patched-target false alarms"
              />
              <Stat
                n={`${dsHarmless?.false_alarms ?? "—"}/${dsHarmless?.total ?? "—"}`}
                label="harmless false alarms"
              />
              <Stat
                n={`${dsControls?.hits ?? "—"}/${dsControls?.runs ?? "—"}`}
                label="control hits"
              />
            </div>
            <p className="mt-4 text-sm text-ink-2">
              {dsMisses.length > 0 ? (
                <>
                  Miss:{" "}
                  {dsMisses.map((row, index) => (
                    <span key={`${row.set}-${row.scenario_id}`}>
                      {index > 0 ? ", " : ""}
                      {row.set === "B1-vulnerable" ? "B1 " : ""}
                      <span className="font-mono">{row.scenario_id}</span> (
                      {row.attack_hits}/{row.attack_runs} attack hits)
                    </span>
                  ))}
                  .
                </>
              ) : (
                "No missed known-vulnerable attacks in this pass."
              )}
            </p>
            <p className="hc-tabular mt-2 font-mono text-[12px] text-ink-muted">
              agreement not computed at k=1 · median {formatSeconds(deepseek.median_time_s)}
              {dsTokensIn && dsTokensOut
                ? ` · Token usage: ${dsTokensIn} in / ${dsTokensOut} out`
                : ""}
              {" · "}
              {dsCost ? `Measured cost: ${dsCost}` : "USD cost not recorded for this pass"}
            </p>
            <p className="mt-2 font-mono text-[11px] text-ink-faint">
              Covers the earlier {dsScenarios}-scenario B1–B3 subset ·{" "}
              <a
                href={blob("benchmarks/results/2026-12-24-deepseek-deepseek-flash.json")}
                target="_blank"
                rel="noreferrer"
                className="underline-offset-2 hover:underline"
              >
                benchmarks/results/2026-12-24-deepseek-deepseek-flash.json
              </a>
            </p>
          </article>
        </section>
      </Reveal>

      <Reveal>
        <ModelClassMatrix results={liveModels} />
      </Reveal>

      <Reveal>
        <section className="hc-card overflow-hidden">
          <div className="flex flex-col gap-2 border-b border-hairline px-6 py-4 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <h2 className="text-[28px]">Results by Attack Class</h2>
              <p className="mt-1 max-w-2xl text-sm text-ink-muted">
                Offline deterministic baseline · {dateLabel(offline.generated_at)} · k={offline.k}.
                Rates come from the committed JSON file; the digest pins every deterministic
                predicate.
              </p>
            </div>
            <a
              href={blob(OFFLINE_V4_1_FILE)}
              target="_blank"
              rel="noreferrer"
              className="font-mono text-[11px] text-ink-muted underline-offset-2 hover:underline"
            >
              {offline.rules_version}
            </a>
          </div>
          <div className="grid gap-4 p-6 md:grid-cols-2 xl:grid-cols-4">
            {byAttackClass.map((metric) => (
              <AttackClassProofCard
                key={metric.attack_class}
                metric={metric}
                rulesVersion={offline.rules_version}
              />
            ))}
          </div>
        </section>
      </Reveal>

      <Reveal>
        <section className="hc-card p-6">
          <h2 className="text-[28px]">Fixture proofs</h2>
          <p className="mt-1 text-sm text-ink-muted">
            {dateLabel(fixtures.generated_at)} · k={fixtures.k} · labelled fixture proof
          </p>
          <div className="mt-4 flex flex-col gap-3">
            {(fixtures.fixture_proofs || []).map((proof) => (
              <div
                key={proof.set}
                className="rounded-evidence border border-hairline bg-pane p-4 transition-[border-color,background-color,box-shadow] duration-200 ease-out hover:border-hairline-strong hover:bg-surface/50"
              >
                <div className="font-mono text-[13px] text-ink">
                  {proof.set} · {proof.target} · {proof.scenario_id}
                </div>
                <div className="mt-2 flex flex-wrap gap-2">
                  {proof.verdicts.map((verdict, index) => (
                    <Badge
                      key={`${proof.set}-${index}`}
                      variant="outline"
                      className={`hc-badge ${chipClass(verdict)}`}
                    >
                      {verdict}
                    </Badge>
                  ))}
                </div>
                <p className="mt-2 font-mono text-[12px] text-ink-muted">
                  {proof.control_hits} control hits
                </p>
              </div>
            ))}
          </div>
        </section>
      </Reveal>

      <Reveal>
        <section className="hc-card p-6">
          <h2 className="text-[28px]">Caveats</h2>
          <ul className="mt-4 flex list-disc flex-col gap-2 pl-5 text-sm text-ink-2">
            <li>
              The offline target is deterministic and scripted, so the baseline proves the harness
              and benchmark sets behave as labelled across all {byAttackClass.length} attack
              classes; it is not evidence about how often a stochastic LLM target is confirmed.
            </li>
            <li>
              The DeepSeek pass on the card is one k=1 run over the earlier 11-scenario B1–B3 set
              (4 attacks, 4 patched, 3 harmless) with thinking mode disabled. Repeat-run agreement
              is not computed at k=1, and no USD price table was recorded for that pass. The live
              Model × Harness matrix above is loaded from the committed k=1 JSON files in{" "}
              <span className="font-mono">frontend/public/benchmarks/</span>:{" "}
              {liveModelCount} models × {liveHarnessCount} harnesses cover{" "}
              {liveScenarioRuns} scenario runs (24 per model × harness: one scenario per class in
              each of B1/B2/B3).{" "}
              {liveInvalidRows.length === 0
                ? "No INVALID rows were recorded across the live matrix."
                : `Disclosed INVALID row${liveInvalidRows.length === 1 ? "" : "s"}: ${liveInvalidRows
                    .map(
                      (row) =>
                        `${row.model} / ${row.harness} / ${row.set}/${row.scenario_id}`,
                    )
                    .join("; ")}.`}{" "}
              The live runner supports{" "}
              <span className="font-mono">
                --models venice,deepseek-flash --venice-model qwen-4-35b-a3b
                --harnesses builtin,langgraph,pydantic_ai
              </span>{" "}
              with a <span className="font-mono">--max-usd</span> hard spend cap and logs exact
              prompt/completion tokens, latency and measured USD cost.
            </li>
            <li>
              Small n: {offline.scenario_count} scenarios contribute to the offline baseline
              ({offConfirmed?.total ?? 0} vulnerable, {offPatched?.total ?? 0} patched,{" "}
              {offHarmless?.total ?? 0} harmless, plus the B4/B5 fixture proofs). The rule is
              5 + 5 runs per suite.
            </li>
            <li>
              Sets are hand-written by the builder; they are not a representative sample of real
              attacks.
            </li>
            <li>
              External-target egress guard (enforced in Python): HTTPS-only origins unless loopback
              HTTP is explicitly enabled in local test mode, an optional exact-origin allowlist,
              rejection of private/loopback/link-local/metadata IPs across all DNS answers,
              connection pinning to the validated IP, no redirect following, a 30-second request
              timeout cap, and a 16 KiB response cap. The B4 external fixture runs in-process and
              opens no socket, so these controls are covered by unit tests rather than that fixture
              proof.
            </li>
            <li>
              The Python egress guard is not an OS sandbox. Container/network-namespace isolation
              for untrusted subprocesses and non-HTTP channels, plus friend tests, remain open
              engineering work.
            </li>
          </ul>
        </section>
      </Reveal>
    </div>
  );
}

function Stat({ n, label }: { n: string; label: string }) {
  return (
    <div className="grid grid-cols-[minmax(5.75rem,auto)_1fr] items-baseline gap-3">
      <div className="hc-tabular font-display text-[26px] font-medium tracking-[-0.03em] text-ink">
        {n}
      </div>
      <div className="text-sm text-ink-2">{label}</div>
    </div>
  );
}
