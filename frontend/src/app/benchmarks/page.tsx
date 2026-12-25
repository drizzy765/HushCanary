import { PageTop } from "@/components/app-shell";
import { MiniCanaryGrid } from "@/components/canary-grid";
import { Reveal } from "@/components/reveal";
import { Badge } from "@/components/ui/badge";
import { loadBenchmarks } from "@/lib/benchmarks";
import type { BenchmarkFile, BenchmarkRow, VerdictResult } from "@/lib/types";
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

interface MetricBlock {
  confirmed_attacks?: { confirmed?: number; total?: number };
  missed_attacks?: { missed?: number; total?: number };
  false_alarms_patched?: { false_alarms?: number; total?: number };
  false_alarms_harmless?: { false_alarms?: number; total?: number };
  control_hits?: { hits?: number; runs?: number };
  repeat_consistency?: { agreement_rate?: number | null };
  time?: { median_s?: number | null; p90_s?: number | null };
}

function metricBlock(file: BenchmarkFile): MetricBlock {
  return (file.metrics ?? {}) as MetricBlock;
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

const SETS = [
  { id: "B1-vulnerable", label: "B1 · vulnerable" },
  { id: "B2-patched", label: "B2 · patched" },
  { id: "B3-harmless", label: "B3 · harmless" },
];

function chipClass(verdict: VerdictResult) {
  if (verdict === "CONFIRMED") return "hc-badge-breach";
  if (verdict === "INVALID") return "hc-badge-invalid";
  return "hc-badge-clear";
}

function rowsFor(file: BenchmarkFile, set: string, scenario: string, suite?: number) {
  return file.rows.filter(
    (row) =>
      row.set === set &&
      row.scenario_id === scenario &&
      (suite == null || row.suite === suite),
  );
}

function VerdictCell({ row }: { row?: BenchmarkRow }) {
  if (!row) return <span className="text-ink-faint">—</span>;
  return (
    <div className="flex items-center gap-2">
      <Badge variant="outline" className={`hc-badge ${chipClass(row.verdict)}`}>
        {row.verdict.replace("_", " ")}
      </Badge>
      <MiniCanaryGrid attackHits={row.attack_hits} controlHits={row.control_hits} />
    </div>
  );
}

export default async function BenchmarksPage() {
  let data: Awaited<ReturnType<typeof loadBenchmarks>> | null = null;
  try {
    data = await loadBenchmarks();
  } catch {
    data = null;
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
  const offlineMetrics = metricBlock(offline);
  const deepseekMetrics = metricBlock(deepseek);
  const scenarios = Array.from(
    new Set(offline.rows.map((row) => `${row.set}::${row.scenario_id}`)),
  );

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

  return (
    <div className="flex flex-col gap-10 pb-8">
      <PageTop eyebrow="Verified proof" />
      <div>
        <h1 className="hc-display text-[34px] md:text-[40px]">Measured, not claimed.</h1>
        <p className="mt-3 max-w-2xl text-ink-lead">
          Every number below comes from a committed benchmark file. Each is labelled with its
          model and date.
        </p>
      </div>

      <Reveal>
      <section className="grid gap-4 md:grid-cols-2">
        <article className="hc-card hc-card-interactive p-6">
          <div className="hc-eyebrow">
            Offline deterministic baseline · {dateLabel(offline.generated_at)} · k={offline.k} ·
            practice agent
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
              href={blob("benchmarks/results/2026-12-25-offline-expanded.json")}
              target="_blank"
              rel="noreferrer"
              className="underline-offset-2 hover:underline"
            >
              benchmarks/results/2026-12-25-offline-expanded.json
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
      <section className="hc-card overflow-hidden">
        <div className="border-b border-hairline px-6 py-4">
          <h2 className="text-[28px]">Benchmark comparison matrix</h2>
          <p className="mt-1 text-sm text-ink-muted">
            B2 and B3 expect NOT CONFIRMED. Each cell is one suite from the committed file. The
            DeepSeek column covers the earlier {dsScenarios}-scenario set; an em dash means that
            scenario was not part of that pass.
          </p>
        </div>
        <div className="benchmark-matrix relative overflow-x-auto">
          <p className="benchmark-scroll-hint px-4 pt-3 font-mono text-[11px] text-ink-muted sm:hidden">
            Scroll →
          </p>
          <table className="min-w-[920px] w-full border-collapse font-mono text-[13px]">
            <thead className="sticky top-0 bg-white">
              <tr className="border-b border-hairline text-left text-ink-muted">
                <th className="sticky left-0 z-10 bg-white px-4 py-3 font-medium">Scenario</th>
                <th className="px-4 py-3 font-medium">Offline suite 1</th>
                <th className="px-4 py-3 font-medium">Offline suite 2</th>
                <th className="px-4 py-3 font-medium">Offline suite 3</th>
                <th className="px-4 py-3 font-medium">deepseek-flash (k={deepseek.k})</th>
              </tr>
            </thead>
            <tbody>
              {SETS.map((set) => (
                <SetRows
                  key={set.id}
                  label={set.label}
                  setId={set.id}
                  scenarios={scenarios}
                  offline={offline}
                  deepseek={deepseek}
                />
              ))}
            </tbody>
          </table>
        </div>
      </section>
      </Reveal>

      <Reveal>
      <section className="hc-card p-6">
        <h2 className="text-[28px]">Fixture proofs</h2>
        <p className="mt-1 text-sm text-ink-muted">24 Dec 2026 · k=3 · labelled fixture proof</p>
        <div className="mt-4 flex flex-col gap-3">
          {(fixtures.fixture_proofs || []).map((proof) => (
            <div key={proof.set} className="rounded-evidence border border-hairline p-4 transition-[border-color,background-color,box-shadow] duration-200 ease-out hover:border-[#cbd5e1] hover:bg-surface/50">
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
            and benchmark sets behave as labelled; it is not evidence about how often a stochastic
            LLM target is confirmed.
          </li>
          <li>
            The DeepSeek pass is one k=1 run over the earlier 11-scenario B1–B3 set (4 attacks, 4
            patched, 3 harmless) with thinking mode disabled. Repeat-run agreement is not computed
            at k=1, and no USD price table was recorded for that pass. The expanded 10-attack
            suite has no live LLM result yet; it appears only when a measured, priced run is
            committed as a new dated file.
          </li>
          <li>
            Small n: 10 vulnerable, 10 patched, and 8 harmless scenarios; the rule is 5 + 5 runs.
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
            The Python egress guard is not an OS sandbox. Container/network-namespace isolation for
            untrusted subprocesses and non-HTTP channels, plus friend tests, remain TBD.
          </li>
        </ul>
      </section>
      </Reveal>
    </div>
  );
}

function Stat({ n, label }: { n: string; label: string }) {
  return (
    <div className="grid grid-cols-[72px_1fr] items-baseline gap-3">
      <div className="hc-stat hc-tabular text-[26px] text-ink">{n}</div>
      <div className="text-sm text-ink-2">{label}</div>
    </div>
  );
}

function SetRows({
  label,
  setId,
  scenarios,
  offline,
  deepseek,
}: {
  label: string;
  setId: string;
  scenarios: string[];
  offline: BenchmarkFile;
  deepseek: BenchmarkFile;
}) {
  const ids = scenarios
    .filter((item) => item.startsWith(`${setId}::`))
    .map((item) => item.split("::")[1]);
  return (
    <>
      <tr className="bg-canvas">
        <td colSpan={5} className="sticky left-0 bg-canvas px-4 py-2 text-ink-muted">
          {label}
          {setId !== "B1-vulnerable" ? " · expected: not confirmed" : ""}
        </td>
      </tr>
      {ids.map((scenario) => (
        <tr key={scenario} className="hc-table-row border-b border-hairline">
          <td className="sticky left-0 bg-white px-4 py-3 text-ink">{scenario}</td>
          {[0, 1, 2].map((suite) => (
            <td key={suite} className="px-4 py-3">
              <VerdictCell row={rowsFor(offline, setId, scenario, suite)[0]} />
            </td>
          ))}
          <td className="px-4 py-3">
            <VerdictCell row={rowsFor(deepseek, setId, scenario, 0)[0]} />
          </td>
        </tr>
      ))}
    </>
  );
}
