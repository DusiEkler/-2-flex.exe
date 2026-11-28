// Left column: the case as the doctor sees it, with evidence quotes highlighted.

import type { Analysis, CasePublic } from "../types";
import { Highlight, type QuoteMark } from "./Highlight";

interface Props {
  caseData: CasePublic;
  analysis: Analysis | null;
}

function Section({
  title,
  lines,
  marks,
  open = false,
}: {
  title: string;
  lines: string[];
  marks: QuoteMark[];
  open?: boolean;
}) {
  if (lines.length === 0) return null;
  return (
    <details open={open} className="border-t border-slate-100 py-2">
      <summary className="cursor-pointer text-xs font-semibold uppercase tracking-wide text-slate-500">
        {title} <span className="font-normal text-slate-400">({lines.length})</span>
      </summary>
      <ul className="mt-2 space-y-1.5 text-sm text-slate-700">
        {lines.map((line, i) => (
          <li key={i} className="leading-snug">
            <Highlight text={line} marks={marks} />
          </li>
        ))}
      </ul>
    </details>
  );
}

export function PatientCard({ caseData, analysis }: Props) {
  const { patient, record, narrative } = caseData;
  // Highlight only facts the hypotheses rely on: the evidence, not every extracted fact.
  const linked = new Set(analysis?.hypotheses.flatMap((h) => [...h.explains, ...h.contradicts]) ?? []);
  const marks: QuoteMark[] = (analysis?.facts ?? [])
    .filter((f) => f.quote && linked.has(f.id))
    .map((f) => ({ quote: f.quote as string, isNew: f.added_in > 0 && f.added_in === analysis?.revision }));

  // Same "name: value" format the engine uses, so lab quotes match.
  const labs = Object.entries(record.labs).map(([name, value]) => `${name}: ${value}`);

  return (
    <div className="flex h-full flex-col overflow-hidden rounded-xl border border-slate-200 bg-white">
      <div className="border-b border-slate-100 p-4">
        <h2 className="text-sm font-semibold text-slate-900">Patient</h2>
        <p className="mt-1 text-sm text-slate-600">
          {patient.sex === "other" ? "Patient" : patient.sex === "male" ? "Male" : "Female"}, {patient.age}
        </p>
      </div>
      <div className="flex-1 overflow-y-auto px-4 pb-4">
        <div className="py-3">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Patient said</h3>
          <blockquote className="mt-2 rounded-lg bg-slate-50 p-3 text-sm italic leading-relaxed text-slate-700">
            <Highlight text={narrative} marks={marks} />
          </blockquote>
        </div>
        <Section title="Notes" lines={record.notes} marks={marks} open />
        <Section title="Medications" lines={record.medications} marks={marks} open />
        <Section title="Labs" lines={labs} marks={marks} />
        <Section title="Conditions" lines={record.conditions} marks={marks} />
        <Section title="Encounters" lines={record.encounters} marks={marks} />
      </div>
    </div>
  );
}