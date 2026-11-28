// Right column: the reasoning trail, step by step, and the conclusion.

import type { Analysis } from "../types";
import { RefText } from "./RefText";

interface Props {
  analysis: Analysis;
  selectedStep: number | null;
  onSelectStep: (order: number | null) => void;
}

export function EvidenceTrail({ analysis, selectedStep, onSelectStep }: Props) {
  return (
    <div className="flex h-full flex-col overflow-hidden rounded-xl border border-slate-200 bg-white">
      <h2 className="border-b border-slate-100 p-4 text-sm font-semibold text-slate-900">Reasoning trail</h2>
      <div className="flex-1 overflow-y-auto">
        <ol className="space-y-2 p-4">
          {analysis.trail.map((step) => {
            const active = selectedStep === step.order;
            return (
              <li key={step.order}>
                <button
                  onClick={() => onSelectStep(active ? null : step.order)}
                  className={`flex w-full gap-3 rounded-lg p-2 text-left text-sm transition ${
                    active ? "bg-sky-50 ring-1 ring-sky-300" : "hover:bg-slate-50"
                  }`}
                >
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full border border-slate-300 text-xs text-slate-600">
                    {step.order}
                  </span>
                  <span className="text-slate-700">
                    <RefText text={step.text} analysis={analysis} />
                  </span>
                </button>
              </li>
            );
          })}
        </ol>
        <div className="m-4 mt-0 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900">
          <p className="text-xs font-semibold uppercase tracking-wide text-emerald-700">Conclusion</p>
          <p className="mt-1">
            <RefText text={analysis.conclusion} analysis={analysis} />
          </p>
        </div>
      </div>
    </div>
  );
}