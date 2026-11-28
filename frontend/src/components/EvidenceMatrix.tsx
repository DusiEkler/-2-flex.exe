// Centre column, default view: an evidence matrix, the way a differential diagnosis
// is usually written down. Rows are facts, columns are hypotheses; a cell shows whether
// the fact is explained by (✓) or contradicts (✗) the hypothesis.
// Column order is fixed at revision 0 and new facts are added on top, so changes
// between revisions stay visible instead of being lost in a re-ordering.
// In full screen the whole matrix is visible without scrolling inside the column.

import { useMemo, useRef } from "react";
import type { Analysis, Fact, FactKind, Hypothesis } from "../types";
import { FullscreenFrame } from "./Fullscreen";

const KIND_DOT: Record<FactKind, string> = {
  symptom: "bg-rose-400",
  medication: "bg-violet-500",
  lab: "bg-sky-500",
  exposure: "bg-amber-500",
  history: "bg-slate-400",
  other: "bg-slate-300",
};

const STATUS_RANK = { leading: 0, alternative: 1, rejected: 2 } as const;

type Cell = "e" | "c" | null;

function cellOf(h: Hypothesis, factId: string): Cell {
  if (h.explains.includes(factId)) return "e";
  if (h.contradicts.includes(factId)) return "c";
  return null;
}

const sourceLabel = (source: string) =>
  source === "narrative"
    ? "patient said"
    : source === "record.notes"
      ? "note"
      : source.startsWith("answer.")
        ? `answer · ${source.slice(7)}`
        : source.replace("record.", "");

interface Props {
  analysis: Analysis;
  previous: Analysis | null;
  selectedStep: number | null;
  fullscreen: boolean;
  onExitFullscreen: () => void;
}

export function EvidenceMatrix({ analysis, previous, selectedStep, fullscreen, onExitFullscreen }: Props) {
  const columnOrder = useRef<string[]>([]);
  const rowOrder = useRef<string[]>([]);

  const columns = useMemo(() => {
    const byId = new Map(analysis.hypotheses.map((h) => [h.id, h]));
    let order: string[];
    if (analysis.revision === 0) {
      order = [...analysis.hypotheses]
        .sort((a, b) => STATUS_RANK[a.status] - STATUS_RANK[b.status])
        .map((h) => h.id);
    } else {
      order = columnOrder.current.filter((id) => byId.has(id));
      for (const h of analysis.hypotheses) if (!order.includes(h.id)) order.push(h.id);
    }
    columnOrder.current = order;
    return order.map((id) => byId.get(id)!);
  }, [analysis]);

  const rows = useMemo(() => {
    const byId = new Map(analysis.facts.map((f) => [f.id, f]));
    const links = (id: string) =>
      analysis.hypotheses.filter((h) => h.explains.includes(id) || h.contradicts.includes(id)).length;
    // Linked facts, plus facts added in this revision even if not linked yet:
    // new information is always visible.
    const isNew = (f: Fact) => analysis.revision > 0 && f.added_in === analysis.revision;
    const linked = analysis.facts.filter((f) => links(f.id) > 0 || isNew(f));
    let order: string[];
    if (analysis.revision === 0) {
      order = [...linked].sort((a, b) => links(b.id) - links(a.id)).map((f) => f.id);
    } else {
      const known = new Set(rowOrder.current);
      const fresh = linked.filter((f) => !known.has(f.id)).map((f) => f.id);
      order = [...fresh, ...rowOrder.current.filter((id) => byId.has(id))];
    }
    rowOrder.current = order;
    return order.map((id) => byId.get(id)!) as Fact[];
  }, [analysis]);

  const prevHyps = new Map(previous?.hypotheses.map((h) => [h.id, h]) ?? []);
  const step = selectedStep !== null ? analysis.trail.find((s) => s.order === selectedStep) : undefined;
  const focusFacts = step ? new Set(step.fact_ids) : null;
  const focusHyps = step ? new Set(step.hypothesis_ids) : null;
  const hidden = analysis.facts.length - rows.length;

  return (
    <FullscreenFrame fullscreen={fullscreen} onClose={onExitFullscreen} title="Evidence matrix">
      <div className="h-full overflow-auto">
        <table className="w-full border-separate border-spacing-0 text-xs">
          <thead>
            <tr>
              <th className="sticky left-0 top-0 z-30 min-w-[260px] border-b border-slate-200 bg-white p-3 text-left align-bottom">
                <span className="text-sm font-semibold text-slate-900">Evidence</span>
                <span className="ml-2 font-normal text-slate-400">✓ explains · ✗ contradicts</span>
              </th>
              {columns.map((h) => {
                const before = prevHyps.get(h.id);
                const changed = !!before && before.status !== h.status;
                const dim = focusHyps !== null && !focusHyps.has(h.id);
                return (
                  <th
                    key={h.id}
                    title={h.reasoning}
                    className={`sticky top-0 z-20 min-w-[130px] border-b border-l border-slate-200 p-2 text-left align-bottom font-normal transition-opacity ${
                      h.status === "leading" ? "bg-emerald-50" : "bg-white"
                    } ${dim ? "opacity-30" : ""}`}
                  >
                    <div className={`rounded-lg p-1.5 ${changed ? "flash" : ""}`}>
                      <div
                        className={`text-[13px] font-semibold leading-tight ${
                          h.status === "rejected" ? "text-slate-400 line-through" : "text-slate-900"
                        }`}
                      >
                        {h.name}
                      </div>
                      <div className="mt-1.5 flex flex-wrap gap-1 text-[10px]">
                        <span
                          className={`rounded px-1.5 py-0.5 font-semibold uppercase tracking-wide ${
                            h.status === "leading"
                              ? "bg-emerald-500 text-white"
                              : h.status === "rejected"
                                ? "bg-slate-200 text-slate-500"
                                : "bg-slate-100 text-slate-600"
                          }`}
                        >
                          {h.status}
                        </span>
                        {h.is_obvious && (
                          <span className="rounded bg-slate-800 px-1.5 py-0.5 text-white">first guess</span>
                        )}
                      </div>
                    </div>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {rows.map((fact) => {
              const isNew = analysis.revision > 0 && fact.added_in === analysis.revision;
              const dimRow = focusFacts !== null && !focusFacts.has(fact.id);
              return (
                <tr key={fact.id} className={`group transition-opacity ${dimRow ? "opacity-25" : ""}`}>
                  <th
                    title={fact.quote ? `“${fact.quote}”` : undefined}
                    className={`sticky left-0 z-10 border-b border-slate-100 p-2 text-left font-normal group-hover:bg-slate-50 ${
                      isNew ? "pop-in bg-emerald-50" : "bg-white"
                    }`}
                  >
                    <div className="flex items-start gap-2">
                      <span className={`mt-1 h-2 w-2 shrink-0 rounded-full ${KIND_DOT[fact.kind]}`} />
                      <div className="flex-1">
                        <div className="leading-snug text-slate-800">{fact.text}</div>
                        <div className="text-[9px] uppercase tracking-wide text-slate-400">
                          {sourceLabel(fact.source)}
                        </div>
                      </div>
                      {isNew && (
                        <span className="rounded bg-emerald-500 px-1 text-[9px] font-bold text-white">
                          NEW
                        </span>
                      )}
                    </div>
                  </th>
                  {columns.map((h) => {
                    const cell = cellOf(h, fact.id);
                    const before = prevHyps.get(h.id);
                    const changed = previous !== null && (before ? cellOf(before, fact.id) : null) !== cell;
                    const dimCell = focusHyps !== null && !focusHyps.has(h.id);
                    return (
                      <td
                        key={h.id}
                        className={`border-b border-l border-slate-100 text-center text-base group-hover:bg-slate-50 ${
                          h.status === "leading" ? "bg-emerald-50/40" : ""
                        } ${dimCell ? "opacity-30" : ""}`}
                      >
                        {cell && (
                          <span
                            className={`inline-flex h-7 w-7 items-center justify-center rounded-md font-bold ${
                              cell === "e" ? "bg-emerald-100 text-emerald-700" : "bg-red-100 text-red-600"
                            } ${changed ? "flash" : ""}`}
                          >
                            {cell === "e" ? "✓" : "✗"}
                          </span>
                        )}
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
        {hidden > 0 && (
          <p className="p-3 text-center text-xs text-slate-400">
            + {hidden} other facts extracted from the record, not linked to any hypothesis
          </p>
        )}
      </div>
    </FullscreenFrame>
  );
}