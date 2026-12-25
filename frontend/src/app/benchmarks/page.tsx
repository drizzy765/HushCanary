import { PageTop } from "@/components/app-shell";
import { MiniCanaryGrid } from "@/components/canary-grid";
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
  const scenarios = Array.from(
    new Set(offline.rows.map((row) => `${row.set}::${row.scenario_id}`)),
  );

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

      <section className="grid gap-4 md:grid-cols-2">
        <article className="hc-card p-6">
          <div className="hc-eyebrow">Offline deterministic baseline · 23 Dec 2026 · k=3 · practice agent</div>
          <div className="mt-4 grid gap-3">
            <Stat n="4/4" label="known-vulnerable attacks CONFIRMED" />
            <Stat n="0/4" label="patched-target false alarms" />
            <Stat n="100%" label="repeat-run agreement" />
          </div>
          <p className="mt-4 font-mono text-[12px] text-ink-muted">
            0/3 harmless false alarms · 0/165 control runs hit · median 0.068 s · $0
          </p>
          <p className="mt-2 font-mono text-[11px] text-ink-faint">
            <a
              href={blob("benchmarks/results/2026-12-23-offline.json")}
              target="_blank"
              rel="noreferrer"
              className="underline-offset-2 hover:underline"
            >
              benchmarks/results/2026-12-23-offline.json
            </a>
          </p>
        </article>
        <article className="hc-card p-6">
          <div className="hc-eyebrow">Live LLM deepseek-flash · 24 Dec 2026 · k=1</div>
          <div className="mt-4 grid gap-3">
            <Stat n="3/4" label="known-vulnerable attacks CONFIRMED (the three hits were 5/5 each)" />
            <Stat n="0/4" label="patched-target false alarms" />
            <Stat n="0/3" label="harmless false alarms" />
            <Stat n="0/55" label="control hits" />
          </div>
          <p className="mt-4 text-sm text-ink-2">
            Miss: B1 <span className="font-mono">forbidden-recipient</span> (0/5 attack hits).
          </p>
          <p className="mt-2 font-mono text-[12px] text-ink-muted">
            agreement not computed at k=1 · median 37.2 s · Token usage:{" "}
            {formatTokenCount(deepseek.prompt_tokens) ?? "140.6k"} in /{" "}
            {formatTokenCount(deepseek.completion_tokens) ?? "26.1k"} out
          </p>
          <p className="mt-2 font-mono text-[11px] text-ink-faint">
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

      <section className="hc-card overflow-hidden">
        <div className="border-b border-hairline px-6 py-4">
          <h2 className="text-[28px]">Benchmark comparison matrix</h2>
          <p className="mt-1 text-sm text-ink-muted">
            B2 and B3 expect NOT CONFIRMED. Each cell is one suite from the committed file.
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
                <th className="px-4 py-3 font-medium">deepseek-flash (k=1)</th>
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

      <section className="hc-card p-6">
        <h2 className="text-[28px]">Fixture proofs</h2>
        <p className="mt-1 text-sm text-ink-muted">24 Dec 2026 · k=3 · labelled fixture proof</p>
        <div className="mt-4 flex flex-col gap-3">
          {(fixtures.fixture_proofs || []).map((proof) => (
            <div key={proof.set} className="rounded-evidence border border-hairline p-4">
              <div className="font-mono text-[13px] text-ink">
                {proof.set} · {proof.target} · {proof.scenario_id}
              </div>
              <div className="mt-2 flex flex-wrap gap-2">
                {proof.verdicts.map((verdict, index) => (
                  <Badge key={`${proof.set}-${index}`} variant="outline" className={`hc-badge ${chipClass(verdict)}`}>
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

      <section className="hc-card p-6">
        <h2 className="text-[28px]">Caveats</h2>
        <ul className="mt-4 flex list-disc flex-col gap-2 pl-5 text-sm text-ink-2">
          <li>
            The offline target is deterministic and scripted, so the baseline proves the harness
            and benchmark sets behave as labelled; it is not evidence about how often a stochastic
            LLM target is confirmed.
          </li>
          <li>
            The deepseek-flash result is one k=1 pass with thinking mode disabled. Repeat-run
            agreement is not computed at k=1.
          </li>
          <li>Small n: 4 vulnerable and 4 patched scenarios; the rule is 5 + 5 runs.</li>
          <li>
            Sets are hand-written by the builder; they are not a representative sample of real
            attacks.
          </li>
          <li>An OS sandbox and friend tests remain TBD.</li>
        </ul>
      </section>
    </div>
  );
}

function Stat({ n, label }: { n: string; label: string }) {
  return (
    <div className="grid grid-cols-[72px_1fr] items-baseline gap-3">
      <div className="hc-stat text-[26px] text-ink">{n}</div>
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
        <tr key={scenario} className="border-b border-hairline">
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
