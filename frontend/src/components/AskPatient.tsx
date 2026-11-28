// Bottom left: answer the engine's question, or add information it did not ask for.

import { useState } from "react";
import type { AnswerRequest, AnswerSource, Question } from "../types";

interface Props {
  question: Question | null;
  busy: boolean;
  onSubmit: (body: AnswerRequest) => void;
}

export function AskPatient({ question, busy, onSubmit }: Props) {
  const [text, setText] = useState("");
  const [freeMode, setFreeMode] = useState(false);
  const [source, setSource] = useState<AnswerSource>("patient");

  const asking = question !== null && !freeMode;

  const submit = () => {
    if (!text.trim() || busy) return;
    onSubmit({
      question: asking ? question.text : null,
      answer: text.trim(),
      source: asking ? "patient" : source,
    });
    setText("");
  };

  return (
    <div className="flex h-full flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4">
      <div className="flex items-center">
        <h2 className="text-sm font-semibold text-slate-900">{asking ? "Ask the patient" : "Add information"}</h2>
        {question && (
          <button
            onClick={() => setFreeMode(!freeMode)}
            className="ml-auto text-xs text-sky-700 hover:underline"
          >
            {freeMode ? "Back to the question" : "+ Add other information"}
          </button>
        )}
      </div>

      {asking ? (
        <p className="rounded-lg bg-sky-50 p-3 text-sm text-sky-900">{question.text}</p>
      ) : (
        <div className="flex items-center gap-2 text-sm text-slate-600">
          {!question && <span>No further question needed. You can still add information from the</span>}
          {question && <span>Information from the</span>}
          <select
            value={source}
            onChange={(e) => setSource(e.target.value as AnswerSource)}
            className="rounded border border-slate-300 px-2 py-1"
          >
            <option value="patient">patient</option>
            <option value="doctor">doctor</option>
          </select>
        </div>
      )}

      <div className="flex gap-2">
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && submit()}
          disabled={busy}
          placeholder={asking ? "Patient's answer…" : "New information…"}
          className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-100"
        />
        <button
          onClick={submit}
          disabled={busy || !text.trim()}
          className="rounded-lg bg-slate-900 px-4 py-2 text-sm text-white disabled:opacity-40"
        >
          Send
        </button>
      </div>
    </div>
  );
}