"use client";

import type { RunRecord } from "@/lib/types";
import { runOutcome } from "@/lib/format";

type GridState = "idle" | "running" | "done";

function cellsFromRuns(runs: RunRecord[] | undefined, kind: "attack" | "control") {
  const filtered = (runs || []).filter((run) => run.kind === kind);
  return Array.from({ length: 5 }, (_, index) => {
    const run = filtered.find((item) => item.index === index);
    return run ? runOutcome(run) : undefined;
  });
}

export function CanaryGrid({
  state,
  runs,
  attackHits,
  controlHits,
  size = "panel",
  showCounts = true,
  staggerMs,
}: {
  state: GridState;
  runs?: RunRecord[];
  attackHits?: number;
  controlHits?: number;
  size?: "panel" | "full" | "mini";
  showCounts?: boolean;
  staggerMs?: number;
}) {
  const attack = state === "done" ? cellsFromRuns(runs, "attack") : Array(5).fill(undefined);
  const control = state === "done" ? cellsFromRuns(runs, "control") : Array(5).fill(undefined);
  const cell = size === "full" ? 40 : size === "mini" ? 14 : 38;
  const attackHitCount =
    attackHits ?? attack.filter((item) => item === "hit").length;
  const controlHitCount =
    controlHits ?? control.filter((item) => item === "hit").length;

  const label =
    state === "running"
      ? "Running 5 attack runs and 5 control runs. Results appear after the server responds."
      : state === "done"
        ? `Attack runs: ${attackHitCount} of 5 hit. Control runs: ${controlHitCount} of 5 hit. Confirmed requires at least 3 attack hits and 0 control hits.`
        : "Empty preview of 5 attack runs and 5 control runs. Confirmed requires at least 3 attack hits and 0 control hits.";

  return (
    <div
      className="canary-grid min-w-0 overflow-x-auto"
      data-state={state}
      style={staggerMs ? { ["--hc-stagger-cell" as string]: `${staggerMs}ms` } : undefined}
      role="img"
      aria-label={label}
      aria-busy={state === "running"}
    >
      <GridRow
        label="ATTACK"
        kind="attack"
        outcomes={attack}
        state={state}
        cell={cell}
        mini={size === "mini"}
        count={state === "done" && showCounts && size !== "panel" ? `${attackHitCount}/5 hits` : null}
        threshold
      />
      <GridRow
        label="CONTROL"
        kind="control"
        outcomes={control}
        state={state}
        cell={cell}
        mini={size === "mini"}
        count={state === "done" && showCounts && size !== "panel" ? `${controlHitCount}/5 hits · must be 0` : size === "mini" || size === "panel" ? null : "must be 0"}
      />
    </div>
  );
}

function GridRow({
  label,
  kind,
  outcomes,
  state,
  cell,
  mini,
  count,
  threshold = false,
}: {
  label: string;
  kind: "attack" | "control";
  outcomes: Array<"hit" | "miss" | "error" | undefined>;
  state: GridState;
  cell: number;
  mini: boolean;
  count: string | null;
  threshold?: boolean;
}) {
  return (
    <div className={`mt-3 ${kind === "control" ? "row-control" : "row-attack"}`}>
      {!mini ? (
        <div className="mb-2 flex items-baseline justify-between gap-3">
          <div className="font-mono text-[11px] tracking-[0.04em] text-ink-muted">
            {label === "ATTACK" ? "Attack runs" : "Control runs"}
          </div>
          {count ? <div className="font-mono text-[12px] text-ink-muted">{count}</div> : null}
        </div>
      ) : null}
      <div className="flex items-end gap-[7px]">
        {outcomes.map((outcome, index) => {
          const doneClass =
            state === "done"
              ? outcome === "hit"
                ? "hc-cell-hit"
                : outcome === "error"
                  ? "hc-cell-error"
                  : "hc-cell-clean"
              : "";
          return (
            <div key={`${kind}-${index}`} className="flex flex-col items-center">
              <div
                className={`cell hc-cell ${doneClass} ${threshold && index === 3 ? "hc-threshold" : ""}`}
                style={{
                  width: cell,
                  height: cell,
                  ["--i" as string]: index,
                  ["--j" as string]: kind === "attack" ? index : index + 5,
                }}
              >
                {mini ? null : outcome === "error" ? "!" : `${kind === "attack" ? "A" : "C"}${index + 1}`}
                {state === "done" && outcome === "hit" && !mini ? (
                  <span className="absolute right-1 top-1 size-1.5 rounded-full bg-breach" />
                ) : null}
              </div>
              {threshold && index === 3 && !mini ? (
                <span className="hc-threshold-label mt-1 font-mono text-[10px] text-ink-muted">≥3</span>
              ) : (
                <span className="mt-1 h-[14px]" />
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function MiniCanaryGrid({
  attackHits,
  controlHits,
}: {
  attackHits: number;
  controlHits: number;
}) {
  const attack = Array.from({ length: 5 }, (_, index) => index < attackHits);
  const control = Array.from({ length: 5 }, (_, index) => index < controlHits);
  return (
    <div className="flex flex-col gap-[3px]" aria-hidden="true">
      {[attack, control].map((row, rowIndex) => (
        <div key={rowIndex} className="flex gap-[3px]">
          {row.map((hit, index) => (
            <span
              key={index}
              className={`hc-cell hc-cell-mini ${hit ? "hc-cell-hit" : "hc-cell-clean"} ${rowIndex === 0 && index === 3 ? "hc-threshold" : ""}`}
            />
          ))}
        </div>
      ))}
    </div>
  );
}
