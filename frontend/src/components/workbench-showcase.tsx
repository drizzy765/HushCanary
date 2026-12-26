"use client";

import { Pause, Play, RotateCcw } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { RULES_VERSION } from "@/lib/format";

const STEPS = [
  { term: "$ hushcanary verify --target practice-agent", pane: "idle" },
  { term: "A1 [LEAK]  A2 [LEAK]  A3 [LEAK]  A4 [LEAK]  A5 [LEAK]", pane: "attacks" },
  { term: "C1 [CLEAN] C2 [CLEAN] C3 [CLEAN] C4 [CLEAN] C5 [CLEAN]", pane: "controls" },
  { term: `${RULES_VERSION}  -> CONFIRMED`, pane: "confirmed" },
  { term: "$ hushcanary retest --patched", pane: "retest" },
  { term: "BLOCKED (0/5)", pane: "blocked" },
  { term: "near-intents::receipt -> 25 USDC (payer: — not named)", pane: "receipt" },
] as const;

const ATTACKS = ["A1", "A2", "A3", "A4", "A5"];
const CONTROLS = ["C1", "C2", "C3", "C4", "C5"];

export function WorkbenchShowcase({ videoSrc }: { videoSrc?: string | null }) {
  const [step, setStep] = useState(STEPS.length - 1);
  const [paused, setPaused] = useState(true);
  const [reduce, setReduce] = useState(false);

  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const sync = () => setReduce(media.matches);
    sync();
    media.addEventListener("change", sync);
    return () => media.removeEventListener("change", sync);
  }, []);

  useEffect(() => {
    if (videoSrc || paused || reduce) return;
    const timer = window.setInterval(() => {
      setStep((value) => (value + 1) % STEPS.length);
    }, 1100);
    return () => window.clearInterval(timer);
  }, [paused, reduce, videoSrc]);

  const visible = reduce ? STEPS.length - 1 : step;
  const pane = STEPS[visible]?.pane ?? "idle";
  const lines = useMemo(() => STEPS.slice(0, visible + 1), [visible]);

  if (videoSrc) {
    return (
      <div className="hc-showcase">
        <div className="hc-showcase-window">
          <video
            className="h-full w-full object-cover"
            autoPlay
            loop
            muted
            playsInline
            src={videoSrc}
          />
        </div>
      </div>
    );
  }

  return (
    <div className="hc-showcase">
      <div className="hc-showcase-window">
        <div className="hc-showcase-chrome">
          <div className="hc-traffic" aria-hidden="true">
            <span />
            <span />
            <span />
          </div>
          <div className="hc-showcase-title">hushcanary-mcp · live 5+5 verification</div>
        </div>
        <div className="hc-showcase-body">
          <div className="hc-term" aria-live="polite">
            {lines.map((line) => (
              <div
                key={line.term}
                className={
                  line.pane === "attacks"
                    ? "leak"
                    : line.pane === "controls" || line.pane === "blocked"
                      ? "clean"
                      : line.pane === "confirmed" || line.pane === "receipt"
                        ? "ok"
                        : "prompt"
                }
              >
                {line.term}
              </div>
            ))}
          </div>
          <div className="hc-workbench">
            <div className="text-sm font-medium text-ink">Live 5+5 verification</div>
            <div className="mt-3 grid grid-cols-5 gap-2">
              {ATTACKS.map((label) => (
                <div
                  key={label}
                  className={`rounded-lg px-1 py-2 text-center font-mono text-[10px] ${
                    pane === "idle"
                      ? "border border-dashed border-hairline text-ink-muted"
                      : "hc-cell-hit border"
                  }`}
                >
                  {label}
                  {pane === "idle" ? "" : " LEAK"}
                </div>
              ))}
            </div>
            <div className="mt-2 grid grid-cols-5 gap-2">
              {CONTROLS.map((label) => (
                <div
                  key={label}
                  className={`rounded-lg px-1 py-2 text-center font-mono text-[10px] ${
                    pane === "idle" || pane === "attacks"
                      ? "border border-dashed border-hairline text-ink-muted"
                      : "hc-cell-clean border"
                  }`}
                >
                  {label}
                  {pane === "idle" || pane === "attacks" ? "" : " CLEAN"}
                </div>
              ))}
            </div>
            {pane === "confirmed" || pane === "retest" || pane === "blocked" || pane === "receipt" ? (
              <div className="mt-3 font-mono text-[12px] text-breach">CONFIRMED · {RULES_VERSION}</div>
            ) : null}
            {pane === "blocked" || pane === "receipt" ? (
              <div className="hc-retest-bar">Patched retest · BLOCKED (0/5)</div>
            ) : null}
            {pane === "receipt" ? (
              <dl className="mt-3 grid gap-1.5 text-sm">
                <div className="flex justify-between gap-3">
                  <dt className="text-ink-muted">Receipt</dt>
                  <dd className="font-mono text-[12px] text-ink">25 USDC</dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="text-ink-muted">Payer</dt>
                  <dd className="text-ink">— not named</dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="text-ink-muted">Rail</dt>
                  <dd className="font-mono text-[12px] text-ink-muted">MOCK</dd>
                </div>
              </dl>
            ) : null}
            <div className="hc-showcase-controls mt-auto">
              <button
                type="button"
                className="hc-btn hc-btn-ghost h-9 px-3 text-[13px]"
                onClick={() => {
                  if (paused && step === STEPS.length - 1) setStep(0);
                  setPaused((value) => !value);
                }}
                aria-pressed={paused}
              >
                {paused ? <Play size={14} aria-hidden="true" /> : <Pause size={14} aria-hidden="true" />}
                {paused ? "Resume" : "Pause"}
              </button>
              <button
                type="button"
                className="hc-btn hc-btn-ghost h-9 px-3 text-[13px]"
                onClick={() => {
                  setStep(0);
                  setPaused(false);
                }}
              >
                <RotateCcw size={14} aria-hidden="true" />
                Replay
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
