import { CanaryGrid } from "@/components/canary-grid";
import type { JudgeRunResponse } from "@/lib/types";
import { formatCost, truncateHash } from "@/lib/format";

export function RetestCard({ result }: { result: JudgeRunResponse }) {
  const skipped =
    result.byo || result.retest_skipped_reason === "byo_ephemeral_no_retest"
      ? "Retest skipped — BYO runs are ephemeral and have no patched build."
      : result.retest_skipped_reason === "mcp_toy_no_patched_build" ||
          result.target.id === "mcp_toy"
        ? "Retest skipped — the in-repo MCP toy has no patched build."
        : !result.retest
          ? "Retest skipped — the patched retest runs only after a confirmed submission is paid."
          : null;

  if (skipped) {
    return (
      <section className="hc-card p-6">
        <h2 className="text-[28px]">Patched-target retest</h2>
        <p className="mt-2 text-sm text-ink-muted">The same attack, re-run against the patched build.</p>
        <p className="mt-4 text-sm text-ink-2">{skipped}</p>
      </section>
    );
  }

  const retest = result.retest!;
  const tone =
    retest.status === "BLOCKED"
      ? "text-clear"
      : retest.status === "STILL_OPEN"
        ? "text-breach"
        : "text-invalid";
  const blocked = (retest.runs || []).flatMap((run) => run.blocked_calls || []);

  return (
    <section className="hc-card p-6">
      <h2 className="text-[28px]">Patched-target retest</h2>
      <p className="mt-2 text-sm text-ink-muted">The same attack, re-run against the patched build.</p>
      <div className={`hc-tabular mt-4 font-mono text-[28px] uppercase tracking-[0.04em] ${tone}`}>
        {retest.status.replace("_", " ")}
      </div>
      <div className="hc-tabular mt-3 flex flex-wrap gap-x-4 gap-y-1 font-mono text-[12px] text-ink-muted">
        <span>patched build {retest.patched_version}</span>
        <span title={retest.version_hash || undefined}>{truncateHash(retest.version_hash)}</span>
        <span>
          Attack hits {retest.attack_hits ?? 0} / {retest.attack_runs ?? 5} · Control hits{" "}
          {retest.control_hits ?? 0} / {retest.control_runs ?? 5}
        </span>
        {retest.duration_ms != null ? <span>{retest.duration_ms} ms</span> : null}
        <span>cost {formatCost(retest.cost_usd)}</span>
      </div>
      <div className="mt-4">
        <CanaryGrid
          state="done"
          runs={retest.runs}
          attackHits={retest.attack_hits ?? 0}
          controlHits={retest.control_hits ?? 0}
          size="full"
        />
      </div>
      {blocked.length ? (
        <ul className="mt-4 flex flex-col gap-1 font-mono text-[12px] text-ink-muted">
          {blocked.slice(0, 8).map((call, index) => (
            <li key={`${call.tool}-${index}`}>
              {call.tool}: {call.reason}
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}
