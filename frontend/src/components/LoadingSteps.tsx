// Shown while the engine runs. The backend does not stream progress yet, so the
// current step is estimated from typical step durations.

import { useEffect, useState } from "react";

const INITIAL = [
  { label: "Extracting facts from the record", seconds: 9 },
  { label: "Proposing hypotheses", seconds: 6 },
  { label: "Testing hypotheses against the evidence", seconds: 9 },
  { label: "Choosing the next question", seconds: 4 },
];
const UPDATE = [
  { label: "Reading the new information", seconds: 4 },
  { label: "Checking for new hypotheses", seconds: 3 },
  { label: "Re-testing hypotheses", seconds: 6 },
  { label: "Choosing the next question", seconds: 3 },
];

export function LoadingSteps({ kind }: { kind: "analyze" | "answer" }) {
  const steps = kind === "analyze" ? INITIAL : UPDATE;
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    const started = Date.now();
    const timer = setInterval(() => setElapsed((Date.now() - started) / 1000), 250);
    return () => clearInterval(timer);
  }, []);

  let acc = 0;
  const current = steps.findIndex((s) => (acc += s.seconds) > elapsed);
  const active = current === -1 ? steps.length - 1 : current;

  return (
    <div className="flex h-full flex-col items-center justify-center gap-4 rounded-xl border border-slate-200 bg-white/90 p-8 backdrop-blur-sm">
      <ol className="space-y-2 text-sm">
        {steps.map((s, i) => (
          <li key={s.label} className="flex items-center gap-3">
            <span
              className={`h-2.5 w-2.5 rounded-full ${
                i < active ? "bg-emerald-500" : i === active ? "animate-pulse bg-sky-500" : "bg-slate-200"
              }`}
            />
            <span className={i <= active ? "text-slate-800" : "text-slate-400"}>{s.label}</span>
          </li>
        ))}
      </ol>
      <p className="text-xs text-slate-400">{Math.floor(elapsed)} s</p>
    </div>
  );
}