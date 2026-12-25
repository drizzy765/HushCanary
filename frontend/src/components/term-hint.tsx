"use client";

import type { ReactNode } from "react";

import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";

export function TermHint({
  term,
  children,
}: {
  term: string;
  children: ReactNode;
}) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <button
          type="button"
          className="cursor-help border-b border-dotted border-ink-muted bg-transparent p-0 font-medium text-ink-2"
        >
          {term}
        </button>
      </TooltipTrigger>
      <TooltipContent className="max-w-xs text-left leading-5">{children}</TooltipContent>
    </Tooltip>
  );
}
