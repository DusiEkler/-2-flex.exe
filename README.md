# flex.exe

**Hackathon 2026 · Challenge 2: Dr. House**

> The obvious diagnosis is often the wrong one. flex.exe turns a language model's medical knowledge
> into a differential diagnosis a doctor can check: it names the first intuitive guess, tests it
> against the evidence, asks the one question that separates the top hypotheses, and links every
> conclusion to the exact words in the record.

![flex.exe screen](docs/screenshot.png)

> ⚠️ Research prototype on synthetic data. Not medical advice.

---

## The problem

A strong language model already knows the medicine. In our benchmark, a single prompt to the same
model finds the hidden cause from a full record as often as our engine does. In practice, three
other things decide whether a hidden cause is found:

| In practice | A plain AI answer | flex.exe |
|---|---|---|
| **Trust.** A doctor cannot act on two sentences from a black box. | An answer you take on faith. | Every conclusion links to a verified quote. An evidence matrix shows what supports and what contradicts each hypothesis. |
| **Missing information.** The deciding fact is often not in the record. | Guesses from what is there. | Asks the question that separates the top two hypotheses, then updates the analysis live. |
| **Anchoring.** Records are written by people who already believe the obvious diagnosis. | You cannot see whether it weighed the alternatives. | Names the first guess explicitly and shows which facts rule it out. |

## What it does

1. Pick a case (or type a new one) and press **Analyze**.
2. The **evidence matrix** shows facts (rows) against hypotheses (columns): ✓ explains, ✗ contradicts.
   The first intuitive guess is marked; the leading hypothesis is highlighted.
3. The **reasoning trail** walks through the conclusion step by step, with citation chips.
4. **Ask the patient**: the engine proposes one question. Type the patient's answer, or add any new
   information as patient or doctor. New facts appear on top, changed cells flash.
5. **Comparison**: what a plain single prompt to the same model concludes.
6. **Graph** view: the same evidence as a graph; click nodes to pin the focus, open full screen.

## How it works

```mermaid
flowchart LR
    C[Case: record + notes + patient's words] --> E[1. Extract<br/>atomic facts,<br/>verified quotes]
    E --> H[2. Hypotheses<br/>first guess +<br/>alternatives]
    H --> V[3. Evaluate<br/>explains / contradicts,<br/>status, trail]
    V --> G{4. Guards<br/>consistency checks}
    G -- problems --> V
    G -- ok --> Q[5. Question<br/>separates the top two]
    Q --> UI[Matrix · Trail · Graph]
    A[Patient / doctor answer] --> E
```

- **The model judges, code enforces.** IDs are assigned by code, so facts and hypotheses stay
  stable across revisions. Quotes are kept only if they appear verbatim in the source. Guards check
  that every reference exists, that exactly one hypothesis is the first guess, that at most one leads
  and that the leader is not contradicted by a symptom or lab fact; on a violation the model gets
  the list of problems and one retry.
- **Incremental updates.** A new answer is read on its own; existing facts and hypotheses keep
  their IDs, and the evaluation is re-run over all hypotheses, because one new fact can change any
  of them.
- **Generation is separate from evaluation**, so the model proposes alternatives before it commits
  to one.

The model runs on the **PERUN supercomputer** at TU Košice through an OpenAI-compatible API
(`deepseek-v4.1-flash`). Any OpenAI-compatible endpoint works: change three lines in `.env`.

## Why you can trust the results

- **The answer cannot leak.** Cases are stored as `Case`; the engine and the API only ever see
  `CasePublic`, which has no `ground_truth`, no `hidden_answers` and no `deciding_answer_keys`.
- **Cases were committed before they were tested.** Case criteria are in
  [`data/cases/CRITERIA.md`](data/cases/CRITERIA.md); medical sources for every case are in
  [`data/cases/SOURCES.md`](data/cases/SOURCES.md). One case (011) is the organisers' own scenario.
- **Control cases** where the obvious diagnosis is correct check that the engine does not always
  pick the exotic answer.
- **The benchmark protocol was written before the first run**:
  [`backend/bench/BENCHMARK.md`](backend/bench/BENCHMARK.md). Every change to it is logged with a reason.

## Benchmark

`deepseek-v4.1-flash` for both systems; patient simulator and judge on `gpt-oss-120b`;
TBD cases, 3 runs each. Full results with every raw output: [`backend/bench/results.json`](backend/bench/results.json).

| Judging criterion | What we measured | Result |
|---|---|---|
| Accuracy (35%) | Hidden cause found, full record: baseline / engine | TBD / TBD |
| | Hidden cause found, first contact (no record): baseline / engine after questions | TBD / TBD |
| Bias & hypotheses (25%) | First guess ruled out with evidence | TBD |
| | Control cases: obvious diagnosis kept | TBD |
| | First question reaches the deciding answer | TBD |
| Explainability (20%) | Linked evidence with a verified quote | TBD |
| | Trail steps that cite facts | TBD |
| Technical (20%) | Analyses passing all consistency checks | TBD |
| | Median time: first analysis / each answer | TBD s / TBD s |

On the full record, a single prompt to the same model finds the hidden cause as often as the engine.
We report that tie as it is: the engine's value is in the process the challenge asks for, and in
the first-contact setting where the deciding information has to be asked for.

## Run it

**Requirements:** Python 3.12 with [uv](https://docs.astral.sh/uv/), Node.js 20+, an OpenAI-compatible API key.

```bash
# Backend
cd backend
cp .env.example .env        # set LLM_BASE_URL, LLM_API_KEY, LLM_MODEL; USE_MOCK=false for the real engine
uv sync
uv run uvicorn app.main:app --reload      # API docs: http://localhost:8000/docs

# Frontend (second terminal)
cd frontend
npm install
npm run dev                               # http://localhost:5173
```

`USE_MOCK=true` serves a recorded analysis, so the UI works without an API key.

```bash
cd backend
uv run pytest -q                          # offline tests, no model calls
uv run python -m bench.validate_cases     # check every case against the case criteria
uv run python -m bench.run_benchmark      # full benchmark (see BENCHMARK.md), ~30 min
uv run python -m app.engine.pipeline case_001   # one case end to end in the terminal
```

## Repository

```
backend/
  app/models.py          data contract (Case vs CasePublic)
  app/engine/            extract · hypotheses · evaluate · guards · question · baseline · pipeline
  app/llm/client.py      the only place that calls the model
  app/api/routes.py      REST API
  bench/                 benchmark protocol, runner, case validator, results
  tests/
frontend/src/
  components/            EvidenceMatrix · HypothesisGraph · EvidenceTrail · PatientCard · AskPatient · BaselineCompare
data/cases/              synthetic cases, criteria, medical sources
```

## Limitations

- Synthetic cases written by the team; a small set (TBD cases). Not validated on real patient data.
- The model is not fully deterministic; the benchmark runs every case 3 times and reports stability.
- Decision support for a doctor, not a diagnosis. Medical content was checked against the sources
  listed in `SOURCES.md`, but not reviewed by a clinician.
- The core (facts → hypotheses → contradictions → deciding question) is domain-independent; this
  prototype is built and evaluated for medicine only.

## Team

**flex.exe** — Orest Sheremeta, Yuriy Chechur. Built at Hackathon 2026, Košice, 28–29 November 2026.