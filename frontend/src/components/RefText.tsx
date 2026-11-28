// Renders model text that cites facts and hypotheses: "[f3]", "[f10,f33]", "(h2)" or a
// bare "h1". Each citation becomes a small chip; hovering it shows what it refers to.

import type { ReactNode } from "react";
import type { Analysis } from "../types";

// A bracketed group of one or more IDs, or a single bare ID.
const REF = /[[(]\s*([fh]\d+(?:\s*,\s*[fh]\d+)*)\s*[\])]|\b([fh]\d+)\b/g;

export function RefText({ text, analysis }: { text: string; analysis: Analysis }) {
  const labels = new Map<string, string>([
    ...analysis.facts.map((f) => [f.id, f.text] as [string, string]),
    ...analysis.hypotheses.map((h) => [h.id, h.name] as [string, string]),
  ]);

  const nodes: ReactNode[] = [];
  let last = 0;
  for (const match of text.matchAll(REF)) {
    const ids = (match[1] ?? match[2]).split(",").map((id) => id.trim());
    const known = ids.filter((id) => labels.has(id));
    if (known.length === 0) continue; // Not a real reference: leave the text as it is.

    nodes.push(text.slice(last, match.index));
    for (const id of known) {
      nodes.push(
        <span
          key={`${match.index}-${id}`}
          title={labels.get(id)}
          className="mx-0.5 inline-block cursor-help rounded bg-slate-200 px-1 align-baseline text-[10px] font-medium text-slate-600"
        >
          {id}
        </span>,
      );
    }
    last = match.index + match[0].length;
  }
  nodes.push(text.slice(last));
  return <>{nodes}</>;
}