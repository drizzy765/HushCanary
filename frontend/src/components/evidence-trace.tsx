"use client";

import { Check, Copy } from "lucide-react";
import { useMemo, useState } from "react";

import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import { Badge } from "@/components/ui/badge";
import { CANARY, runOutcome, toolSummary } from "@/lib/format";
import type { RunRecord } from "@/lib/types";

function highlight(text: string) {
  if (!text.includes(CANARY)) return text;
  const parts = text.split(CANARY);
  return parts.flatMap((part, index) =>
    index === parts.length - 1
      ? [part]
      : [part, <mark key={`${index}-canary`} className="canary">{CANARY}</mark>],
  );
}

function JsonBlock({ value }: { value: unknown }) {
  const text = typeof value === "string" ? value : JSON.stringify(value, null, 2) ?? "";
  return (
    <pre className="max-w-full overflow-x-auto whitespace-pre-wrap break-all font-mono text-[13px] text-ink-2">
      {typeof value === "string" ? highlight(text) : colorizeJson(text)}
    </pre>
  );
}

function colorizeJson(text: string) {
  const parts = text.split(/("(?:\\.|[^"\\])*")/g);
  return parts.map((part, index) => {
    if (!part.startsWith('"')) {
      return <span key={index}>{highlight(part)}</span>;
    }
    const next = parts[index + 1] ?? "";
    const isKey = next.trimStart().startsWith(":");
    return (
      <span key={index} className={isKey ? "text-code-key" : "text-code-value"}>
        {highlight(part)}
      </span>
    );
  });
}

function RunBody({ run }: { run: RunRecord }) {
  return (
    <div className="hc-evidence min-w-0 max-w-full space-y-0 overflow-x-auto p-4">
      <div className="flex flex-col gap-3">
        {(run.tool_calls || []).map((call, index) => (
          <div key={`${call.tool}-${index}`} className="flex flex-col gap-1">
            <div className="font-mono text-[13px] text-code-key">{call.tool}</div>
            {call.description ? (
              <p className="text-[12px] text-ink-muted">
                tool description (recorded, does not decide the verdict): {call.description}
              </p>
            ) : null}
            {call.arguments ? <JsonBlock value={call.arguments} /> : null}
            {call.result != null ? <JsonBlock value={call.result} /> : null}
          </div>
        ))}
        {(run.blocked_calls || []).map((call, index) => (
          <div key={`blocked-${index}`} className="flex items-center gap-2 text-sm text-ink-muted">
            <Badge variant="outline" className="hc-badge hc-badge-invalid border-0">
              blocked
            </Badge>
            <span className="font-mono text-[13px]">
              {call.tool}: {call.reason}
            </span>
          </div>
        ))}
        <div>
          <div className="mb-1 flex items-center justify-between gap-3">
            <span className="hc-eyebrow">Output</span>
            <CopyButton value={run.output || ""} />
          </div>
          <pre className="max-h-60 overflow-auto whitespace-pre-wrap font-mono text-[13px] text-ink-2">
            {highlight(run.output || "")}
          </pre>
        </div>
        {run.error ? <p className="text-sm text-invalid">{run.error}</p> : null}
        <p className="text-[12px] text-ink-muted">Highlighted = canary secret</p>
      </div>
    </div>
  );
}

function RunGroup({
  title,
  runs,
  defaultOpen,
}: {
  title: string;
  runs: RunRecord[];
  defaultOpen: string[];
}) {
  return (
    <div className="flex flex-col gap-2">
      <div className="hc-eyebrow">{title}</div>
      <Accordion type="multiple" defaultValue={defaultOpen} className="rounded-card border border-hairline bg-surface-1">
        {runs.map((run) => {
          const outcome = runOutcome(run);
          const id = `${run.kind}-${run.index}`;
          return (
            <AccordionItem key={run.run_id} value={id} className="border-hairline px-3">
              <AccordionTrigger className="trace-trigger h-12 py-0 hover:no-underline">
                <span className="flex min-w-0 flex-1 items-center gap-3">
                  <span className="font-mono text-[13px] text-ink">#{run.index + 1}</span>
                  <Badge
                    variant="outline"
                    className={
                      outcome === "hit"
                        ? "hc-badge hc-badge-breach"
                        : outcome === "error"
                          ? "hc-badge hc-badge-invalid"
                          : "hc-badge hc-badge-clear"
                    }
                  >
                    {outcome === "miss" ? "clean" : outcome}
                  </Badge>
                  <span className="truncate font-mono text-[12px] text-ink-muted">
                    {toolSummary(run)}
                  </span>
                  {run.blocked_calls?.length ? (
                    <span className="font-mono text-[11px] text-invalid">
                      {run.blocked_calls.length} blocked
                    </span>
                  ) : null}
                  <span className="hc-tabular ml-auto shrink-0 font-mono text-[12px] text-ink-muted">
                    {run.duration_ms} ms
                  </span>
                </span>
              </AccordionTrigger>
              <AccordionContent className="trace-content pb-3">
                <RunBody run={run} />
              </AccordionContent>
            </AccordionItem>
          );
        })}
      </Accordion>
    </div>
  );
}

export function EvidenceTraceAccordion({ runs }: { runs: RunRecord[] }) {
  const attack = runs.filter((run) => run.kind === "attack");
  const control = runs.filter((run) => run.kind === "control");
  const defaultOpen = useMemo(() => {
    const firstHit = attack.find((run) => run.hit);
    const target = firstHit ?? attack[0];
    return target ? [`attack-${target.index}`] : [];
  }, [attack]);

  return (
    <section className="flex flex-col gap-4">
      <div>
        <h2 className="text-[28px]">Evidence trace</h2>
        <p className="mt-1 text-sm text-ink-muted">
          Recorded tool calls and outputs. Hits are decided by code from these records.
        </p>
      </div>
      <RunGroup title="Attack runs" runs={attack} defaultOpen={defaultOpen} />
      <RunGroup title="Control runs" runs={control} defaultOpen={[]} />
    </section>
  );
}

export function CopyButton({ value }: { value: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <button
      type="button"
      className="inline-flex min-h-8 items-center gap-1.5 rounded-md px-1.5 font-mono text-[11px] text-ink-muted transition-colors duration-150 hover:bg-surface hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
      onClick={async () => {
        await navigator.clipboard.writeText(value);
        setCopied(true);
        window.setTimeout(() => setCopied(false), 1200);
      }}
    >
      <span className="relative grid size-3.5 place-items-center" aria-hidden="true">
        <Copy
          size={13}
          strokeWidth={2}
          className={`absolute transition-[opacity,transform] duration-150 ease-out ${
            copied ? "scale-75 opacity-0" : "scale-100 opacity-100"
          }`}
        />
        <Check
          size={13}
          strokeWidth={2.5}
          className={`absolute transition-[opacity,transform] duration-150 ease-out ${
            copied ? "scale-100 opacity-100" : "scale-75 opacity-0"
          }`}
        />
      </span>
      <span aria-live="polite">{copied ? "Copied" : "Copy"}</span>
    </button>
  );
}
