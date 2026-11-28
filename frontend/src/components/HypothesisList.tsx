// Centre column, first version: hypotheses as cards. The graph replaces it in the next step.

import type { Analysis, HypothesisStatus } from "../types";
import { RefText } from "./RefText";

const STYLE: Record<HypothesisStatus, string> = {
  leading: "border-emerald-400 bg-emerald-50 ring-2 ring-emerald-200",
  alternative: "border-slate-200 bg-white",
  rejected: "border-slate-200 bg-slate-50 opacity-60",
};

export function HypothesisList({ analysis }: { analysis: Analysis }) {
  const facts = new Map(analysis.facts.map((f) => [f.id, f]));
  return (
    <div className="h-full space-y-3 overflow-y-auto rounded-xl border border-slate-200 bg-white p-4">
      <h2 className="text-sm font-semibold text-slate-900">Hypotheses</h2>
      {analysis.hypotheses.map((h) => (
        <article key={h.id} className={`rounded-lg border p-3 ${STYLE[h.status]}`}>
          <div className="flex items-center gap-2">
            <h3 className={`font-medium text-slate-900 ${h.status === "rejected" ? "line-through" : ""}`}>
              {h.name}
            </h3>
            {h.is_obvious && (
              <span className="rounded-full bg-slate-800 px-2 py-0.5 text-xs text-white">first guess</span>
            )}
            <span className="ml-auto text-xs uppercase tracking-wide text-slate-500">{h.status}</span>
          </div>
          <p className="mt-1 text-sm text-slate-600">
            <RefText text={h.reasoning} analysis={analysis} />
          </p>
          <div className="mt-2 flex flex-wrap gap-1 text-xs">
            {h.explains.map((id) => (
              <span key={id} className="rounded bg-emerald-100 px-1.5 py-0.5 text-emerald-800">
                ✓ {facts.get(id)?.text ?? id}
              </span>
            ))}
            {h.contradicts.map((id) => (
              <span key={id} className="rounded bg-red-100 px-1.5 py-0.5 text-red-800">
                ✗ {facts.get(id)?.text ?? id}
              </span>
            ))}
          </div>
        </article>
      ))}
    </div>
  );
}