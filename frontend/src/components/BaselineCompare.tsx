// Bottom right: what a single plain prompt concludes versus the engine.

import type { Analysis, BaselineResult } from "../types";

interface Props {
  analysis: Analysis;
  baseline: BaselineResult | null;
  loading: boolean;
  onRun: () => void;
}

export function BaselineCompare({ analysis, baseline, loading, onRun }: Props) {
  const leading = analysis.hypotheses.find((h) => h.status === "leading");
  const evidence = leading ? leading.explains.length : 0;

  return (
    <div className="flex h-full flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4">
      <div className="flex items-center">
        <h2 className="text-sm font-semibold text-slate-900">Comparison</h2>
        <span className="ml-2 text-xs text-slate-400">same model, single prompt, cannot ask questions</span>
      </div>
      <div className="grid flex-1 grid-cols-2 gap-3">
        <div className="rounded-lg bg-slate-100 p-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Plain AI</p>
          {baseline ? (
            <>
              <p className="mt-1 font-medium text-slate-900">{baseline.diagnosis}</p>
              <p className="mt-1 text-xs text-slate-600">{baseline.explanation}</p>
            </>
          ) : (
            <button
              onClick={onRun}
              disabled={loading}
              className="mt-2 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm disabled:opacity-40"
            >
              {loading ? "Asking…" : "Ask plain AI"}
            </button>
          )}
        </div>
        <div className="rounded-lg border border-emerald-300 bg-emerald-50 p-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-emerald-700">flex.exe</p>
          <p className="mt-1 font-medium text-slate-900">{leading?.name ?? "No leading hypothesis yet"}</p>
          {leading && (
            <span className="mt-2 inline-block rounded bg-white px-2 py-0.5 text-xs text-emerald-800">
              {evidence} evidence links
            </span>
          )}
        </div>
      </div>
    </div>
  );
}