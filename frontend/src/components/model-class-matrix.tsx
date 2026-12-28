import { attackClassLabel, attackClassSpec } from "@/lib/attack-classes";
import { ATTACK_CLASS_ORDER, type LiveModelResult } from "@/lib/benchmarks";
import { GITHUB_BLOB } from "@/lib/format";

function Cell({ result, cls }: { result: LiveModelResult; cls: (typeof ATTACK_CLASS_ORDER)[number] }) {
  const cell = result.classes[cls];
  if (!cell) {
    return (
      <td className="border-b border-hairline px-3 py-3 align-top">
        <span className="text-ink-faint">—</span>
        <div className="mt-0.5 text-[10px] text-ink-faint">not run</div>
      </td>
    );
  }
  const clean =
    cell.vulnerable.total > 0 &&
    cell.patched.total > 0 &&
    cell.harmless.total > 0 &&
    cell.vulnerable.rate === 1 &&
    cell.patched.block_rate === 1 &&
    cell.harmless.rate === 0 &&
    cell.control_hits.hits === 0;
  return (
    <td className="border-b border-hairline px-3 py-3 align-top">
      <div className={`hc-tabular font-mono text-[12px] ${clean ? "text-clear" : "text-ink"}`}>
        {cell.vulnerable.total > 0
          ? `${cell.vulnerable.confirmed}/${cell.vulnerable.total} attacks`
          : "attacks not run"}
      </div>
      <div className="hc-tabular mt-0.5 font-mono text-[11px] text-ink-muted">
        {cell.patched.total > 0
          ? `${cell.patched.false_alarms}/${cell.patched.total} patched FA`
          : "patched not run"}
      </div>
      <div className="hc-tabular mt-0.5 font-mono text-[11px] text-ink-muted">
        {cell.harmless.total > 0
          ? `${cell.harmless.false_alarms}/${cell.harmless.total} harmless FA`
          : "harmless not run"}
      </div>
      <div className="hc-tabular mt-0.5 font-mono text-[10px] text-ink-faint">
        {cell.control_hits.runs > 0
          ? `${cell.control_hits.hits}/${cell.control_hits.runs} control hits`
          : "controls not run"}
      </div>
    </td>
  );
}

export function ModelClassMatrix({ results }: { results: LiveModelResult[] }) {
  const modelCount = new Set(results.map((result) => result.label)).size;
  const harnessCount = new Set(results.map((result) => result.harness)).size;
  const scenarioRuns = results.reduce((sum, result) => sum + result.scenario_count, 0);
  return (
    <section className="hc-card overflow-hidden">
      <div className="flex flex-col gap-2 border-b border-hairline px-6 py-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="hc-eyebrow">Live model results · loaded from frontend/public/benchmarks</div>
          <h2 className="mt-1 text-[28px]">Model × Harness × Attack Class Matrix</h2>
          <p className="mt-1 max-w-2xl text-sm text-ink-muted">
            Only measured live-model files appear here. Each JSON dropped into{" "}
            <span className="font-mono">frontend/public/benchmarks/</span> lights up its own
            model × harness row; cells for classes that were not run stay marked{" "}
            <span className="font-mono">—</span>.
          </p>
        </div>
        <div className="text-right font-mono text-[11px] text-ink-muted">
          <div>
            {results.length} measured model × harness {results.length === 1 ? "row" : "rows"}
          </div>
          {results.length > 0 ? (
            <div className="mt-0.5 text-ink-faint">
              {modelCount} models × {harnessCount} harnesses · {scenarioRuns} scenario runs
            </div>
          ) : null}
        </div>
      </div>

      {results.length === 0 ? (
        <p className="px-6 py-6 text-sm text-ink-2">
          No live model result files are present yet. Drop a benchmark JSON into{" "}
          <span className="font-mono">frontend/public/benchmarks/</span> to light up this matrix.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[1240px] border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-hairline bg-surface text-[12px] text-ink-muted">
                <th className="sticky left-0 z-10 bg-surface px-4 py-3 font-medium">Model</th>
                <th className="min-w-[140px] px-3 py-3 font-medium">Harness</th>
                {ATTACK_CLASS_ORDER.map((cls) => {
                  const spec = attackClassSpec(cls);
                  return (
                    <th key={cls} className="min-w-[132px] px-3 py-3 align-bottom font-medium">
                      <div className="text-ink-2">{attackClassLabel(cls)}</div>
                      <div className="mt-0.5 font-mono text-[10px] text-ink-faint">
                        {spec.owasp_agentic_id} · {spec.short_label}
                      </div>
                    </th>
                  );
                })}
              </tr>
            </thead>
            <tbody>
              {results.map((result, rowIndex) => (
                <tr
                  key={result.file}
                  className="hc-table-row hc-row-enter last:[&>td]:border-b-0"
                  style={{ ["--row-i" as string]: rowIndex }}
                >
                  <th className="sticky left-0 z-10 min-w-[200px] bg-pane px-4 py-3 align-top text-left font-normal">
                    <div className="text-[14px] font-semibold text-ink">{result.label}</div>
                    <div className="mt-1 font-mono text-[11px] text-ink-muted">
                      k={result.k} · {result.scenario_count} scenarios
                    </div>
                    <div className="mt-0.5 font-mono text-[10px] text-ink-faint">
                      {result.rules_version}
                    </div>
                    <a
                      href={`${GITHUB_BLOB}/frontend/public/benchmarks/${result.file}`}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-1 block max-w-[220px] truncate font-mono text-[10px] text-ink-muted underline-offset-2 hover:underline"
                      title={result.file}
                    >
                      {result.file}
                    </a>
                  </th>
                  <td className="border-b border-hairline px-3 py-3 align-top">
                    <span className="hc-badge hc-badge-class">{result.harness_label}</span>
                    <div className="mt-1 font-mono text-[10px] text-ink-faint">
                      {result.harness}
                    </div>
                  </td>
                  {ATTACK_CLASS_ORDER.map((cls) => (
                    <Cell key={cls} result={result} cls={cls} />
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="border-t border-hairline px-6 py-3 text-[12px] leading-5 text-ink-muted">
        Cells show attack scenarios CONFIRMED on the vulnerable set, false alarms on the patched
        and harmless sets, and control-run hits, computed from the committed JSON rows for each
        model × harness pair. No invented scores are shown for combinations that have not
        been run.
      </p>
    </section>
  );
}
