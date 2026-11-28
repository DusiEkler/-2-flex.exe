// Main screen: case selector, patient card, hypotheses, reasoning trail,
// the ask-the-patient panel and the baseline comparison.

import { useEffect, useState } from "react";
import { api } from "./api";
import { AskPatient } from "./components/AskPatient";
import { BaselineCompare } from "./components/BaselineCompare";
import { EvidenceMatrix } from "./components/EvidenceMatrix";
import { EvidenceTrail } from "./components/EvidenceTrail";
import { useFullscreen } from "./components/Fullscreen";
import { HypothesisGraph } from "./components/HypothesisGraph";
import { HypothesisList } from "./components/HypothesisList";
import { LoadingSteps } from "./components/LoadingSteps";
import { PatientCard } from "./components/PatientCard";
import type { Analysis, AnswerRequest, BaselineResult, CasePublic, CaseSummary } from "./types";

type Busy = "analyze" | "answer" | null;

export default function App() {
  const [cases, setCases] = useState<CaseSummary[]>([]);
  const [caseId, setCaseId] = useState<string>("");
  const [caseData, setCaseData] = useState<CasePublic | null>(null);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [previous, setPrevious] = useState<Analysis | null>(null); // Drives the graph animation.
  const [view, setView] = useState<"matrix" | "graph" | "cards">("matrix");
  const [fullscreen, setFullscreen] = useFullscreen();
  const [baseline, setBaseline] = useState<BaselineResult | null>(null);
  const [busy, setBusy] = useState<Busy>(null);
  const [baselineLoading, setBaselineLoading] = useState(false);
  const [selectedStep, setSelectedStep] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listCases()
      .then((list) => {
        setCases(list);
        if (list.length > 0) setCaseId(list[0].id);
      })
      .catch((e: Error) => setError(e.message));
  }, []);

  useEffect(() => {
    if (!caseId) return;
    setAnalysis(null);
    setPrevious(null);
    setBaseline(null);
    setSelectedStep(null);
    api
      .getCase(caseId)
      .then(setCaseData)
      .catch((e: Error) => setError(e.message));
  }, [caseId]);

  const run = async (kind: Exclude<Busy, null>, call: () => Promise<Analysis>) => {
    setBusy(kind);
    setError(null);
    try {
      const next = await call();
      setPrevious(kind === "answer" ? analysis : null);
      setAnalysis(next);
      setSelectedStep(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
    }
  };

  const analyze = () => {
    setBaseline(null);
    run("analyze", () => api.analyze(caseId));
  };
  const answer = (body: AnswerRequest) => run("answer", () => api.answer(caseId, body));

  const runBaseline = async () => {
    setBaselineLoading(true);
    try {
      setBaseline(await api.baseline(caseId));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBaselineLoading(false);
    }
  };

  return (
    <div className="flex h-screen flex-col bg-slate-50 text-slate-900">
      <header className="flex items-center gap-4 border-b border-slate-200 bg-white px-6 py-3">
        <h1 className="text-lg font-bold tracking-tight">
          flex<span className="text-emerald-600">.exe</span>
        </h1>
        <select
          value={caseId}
          onChange={(e) => setCaseId(e.target.value)}
          disabled={busy !== null}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
        >
          {cases.map((c) => (
            <option key={c.id} value={c.id}>
              {c.id} · {c.title}
            </option>
          ))}
        </select>
        <button
          onClick={analyze}
          disabled={!caseId || busy !== null}
          className="rounded-lg bg-emerald-600 px-4 py-1.5 text-sm font-medium text-white disabled:opacity-40"
        >
          {analysis ? "Restart analysis" : "Analyze"}
        </button>
        {analysis && <span className="text-xs text-slate-500">Revision {analysis.revision}</span>}
        <span className="ml-auto text-xs text-slate-400">
          Research prototype on synthetic data. Not medical advice.
        </span>
      </header>

      {error && (
        <div className="mx-6 mt-3 rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-800">
          {error}
        </div>
      )}

      <main className="grid min-h-0 flex-1 grid-cols-[minmax(260px,1fr)_minmax(0,2fr)_minmax(280px,1fr)] gap-4 p-4">
        <section className="min-h-0">
          {caseData && <PatientCard caseData={caseData} analysis={analysis} />}
        </section>
        <section className="min-h-0 min-w-0">
          {analysis ? (
            <div className="relative flex h-full flex-col gap-2">
              {/* Keep the graph mounted while the engine runs, so it can animate to the next revision. */}
              {busy && (
                <div className="absolute inset-0 z-20">
                  <LoadingSteps kind={busy} />
                </div>
              )}
              <div className="flex items-center justify-end gap-2">
                {view !== "cards" && (
                  <button
                    onClick={() => setFullscreen(true)}
                    className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs text-slate-700 shadow-sm hover:bg-slate-50"
                  >
                    ⤢ Full screen
                  </button>
                )}
                <div className="flex gap-1 rounded-lg bg-slate-200 p-0.5 text-xs">
                  {(["matrix", "graph", "cards"] as const).map((v) => (
                    <button
                      key={v}
                      onClick={() => setView(v)}
                      className={`rounded-md px-3 py-1 capitalize ${view === v ? "bg-white shadow-sm" : "text-slate-600"}`}
                    >
                      {v}
                    </button>
                  ))}
                </div>
              </div>
              <div className="min-h-0 flex-1">
                {view === "matrix" && (
                  <EvidenceMatrix
                    analysis={analysis}
                    previous={previous}
                    selectedStep={selectedStep}
                    fullscreen={fullscreen}
                    onExitFullscreen={() => setFullscreen(false)}
                  />
                )}
                {view === "graph" && (
                  <HypothesisGraph
                    analysis={analysis}
                    previous={previous}
                    selectedStep={selectedStep}
                    fullscreen={fullscreen}
                    onExitFullscreen={() => setFullscreen(false)}
                  />
                )}
                {view === "cards" && <HypothesisList analysis={analysis} />}
              </div>
            </div>
          ) : busy ? (
            <LoadingSteps kind={busy} />
          ) : (
            <div className="flex h-full items-center justify-center rounded-xl border border-dashed border-slate-300 text-sm text-slate-500">
              Select a case and press Analyze.
            </div>
          )}
        </section>
        <section className="min-h-0">
          {analysis && (
            <EvidenceTrail analysis={analysis} selectedStep={selectedStep} onSelectStep={setSelectedStep} />
          )}
        </section>
      </main>

      {analysis && (
        <footer className="grid h-48 shrink-0 grid-cols-2 gap-4 px-4 pb-4">
          <AskPatient question={analysis.next_question} busy={busy !== null} onSubmit={answer} />
          <BaselineCompare
            analysis={analysis}
            baseline={baseline}
            loading={baselineLoading}
            onRun={runBaseline}
          />
        </footer>
      )}
    </div>
  );
}