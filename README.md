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
model finds the hidden cause about as often as our engine does. In practice, three other things
decide whether a hidden cause is found:

| In practice | A plain AI answer | flex.exe |
|---|---|---|
| **Trust.** A doctor cannot act on two sentences from a black box. | An answer you take on faith. | Every quote shown is checked verbatim against the record, and every reasoning step cites the facts it uses. An evidence matrix shows what supports and what contradicts each hypothesis. |
| **Missing information.** The deciding fact is often not in the record. | Guesses from what is there. | Asks the question that separates the top two hypotheses, then updates the analysis live. |
| **Anchoring.** Records are written by people who already believe the obvious diagnosis. | You cannot see whether it weighed the alternatives. | Names the first guess explicitly and tests it against the evidence, showing which facts support and which contradict it. |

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
- **Medication history first.** When no medicine is known yet, the first question is a medication
  history, as a doctor would take it. A new drug is a common hidden cause that no other hypothesis
  would lead to.

The model runs on the **PERUN supercomputer** at TU Košice through an OpenAI-compatible API
(`deepseek-v4.1-flash`). Any OpenAI-compatible endpoint works: change three lines in `.env`.

## Why you can trust the results

- **The answer cannot leak.** Cases are stored as `Case`; the engine and the API only ever see
  `CasePublic`, which has no `ground_truth`, no `hidden_answers` and no `deciding_answer_keys`.
- **Cases were committed before they were tested.** Case criteria are in
  [`data/cases/CRITERIA.md`](data/cases/CRITERIA.md); medical sources for every case are in
  [`data/cases/SOURCES.md`](data/cases/SOURCES.md). One case (011) is the organisers' own scenario,
  adapted to our criteria (one deciding sign moved to the patient's answers, one decoy added; see
  `SOURCES.md`).
- **Dev, held-out, blind and control cases** ([`data/README.md`](data/README.md)). The engine was
  developed on the dev cases (001–004, 011). Held-out cases (006, 007, 008, 010) were not used to
  tune it. Blind cases (101, 102) were written after the last engine change by team members who
  did not change the engine, and were run for the first time in the final benchmark.
- **Control cases** (012, 013), where the obvious diagnosis is correct, check that the engine does
  not always pick the exotic answer.
- **The benchmark protocol was written before the first run**:
  [`backend/bench/BENCHMARK.md`](backend/bench/BENCHMARK.md). Every change to it is logged with a
  reason. The engine was frozen at the git tag `engine-freeze` before the final run; every results
  file records the commit it ran on.
- **The judge is strict, and we did not relax it after seeing results.** Every verdict and its
  reason is in the results files.

## Benchmark

Both systems use `deepseek-v4.1-flash`; the patient simulator and the judge use a different model,
`gpt-oss-120b`. Every case runs 3 times in two settings:

- **A. Full record**: conditions, medicines, labs, visits, doctors' notes and the patient's words.
- **B. First contact**: only the patient's words. The deciding facts must be asked for.

The plain LLM gets the same input in one prompt and cannot ask questions. The engine may ask up to
two questions; a simulated patient answers from the case's hidden answers. Raw outputs, questions,
answers and judge reasons: [`backend/bench/results_dev.json`](backend/bench/results_dev.json),
[`backend/bench/results_heldout.json`](backend/bench/results_heldout.json).

### Accuracy (35%): correct runs / all runs

| Group | Setting | Cases | Plain LLM | Engine, first answer | Engine, after questions |
| --- | --- | --- | --- | --- | --- |
| dev | A | 5 | 15/15 | 15/15 | 15/15 |
| dev | B | 5 | 9/15 | 9/15 | 9/15 |
| held-out | A | 4 | 6/12 | 6/12 | 6/12 |
| held-out | B | 4 | 6/12 | 5/12 | 6/12 |
| blind | A | 2 | 3/6 | 3/6 | 3/6 |
| blind | B | 2 | 3/6 | 3/6 | 3/6 |
| control | A | 2 | 6/6 | 6/6 | 6/6 |
| control | B | 2 | 3/6 | 6/6 | 6/6 |

![Accuracy chart](backend/bench/report.svg)

<details>
<summary>Per case (correct runs after questions / 3 runs)</summary>

| Case | Group | A: plain LLM | A: engine | B: plain LLM | B: engine |
| --- | --- | --- | --- | --- | --- |
| case_001 | dev | 3/3 | 3/3 | 0/3 | 0/3 |
| case_002 | dev | 3/3 | 3/3 | 3/3 | 3/3 |
| case_003 | dev | 3/3 | 3/3 | 3/3 | 3/3 |
| case_004 | dev | 3/3 | 3/3 | 3/3 | 3/3 |
| case_011 | dev | 3/3 | 3/3 | 0/3 | 0/3 |
| case_006 | held-out | 3/3 | 3/3 | 3/3 | 3/3 |
| case_007 | held-out | 0/3 | 0/3 | 0/3 | 0/3 |
| case_008 | held-out | 3/3 | 3/3 | 3/3 | 3/3 |
| case_010 | held-out | 0/3 | 0/3 | 0/3 | 0/3 |
| case_101 | blind | 3/3 | 3/3 | 3/3 | 3/3 |
| case_102 | blind | 0/3 | 0/3 | 0/3 | 0/3 |
| case_012 | control | 3/3 | 3/3 | 3/3 | 3/3 |
| case_013 | control | 3/3 | 3/3 | 0/3 | 3/3 |

</details>

### Process (bias 25%, explainability 20%, technical 20%)

| Criterion | Metric (engine) | Result |
| --- | --- | --- |
| Overcoming bias | Obvious diagnosis explicitly tested | 100% |
| Overcoming bias | Hidden cause among the hypotheses | 73% |
| Overcoming bias | Control cases: correct obvious diagnosis kept | 100% |
| Overcoming bias | First question targets the deciding fact | 47% |
| Overcoming bias | Deciding fact reached within two questions | 62% |
| Explainability | Linked facts with a verbatim-checked quote | 100% |
| Explainability | Reasoning steps that cite facts | 100% |
| Explainability | Runs passing all consistency guards | 100% |
| Technical | Failed runs | 0 of 156 |
| Technical | Median time: first analysis / each answer / plain LLM | 64 s / 22 s / 2 s |

Tables generated by `uv run python -m bench.report bench/results_dev.json:dev bench/results_heldout.json:held-out`.

### What the numbers say

- **Accuracy is a tie.** Over 13 cases, 2 settings and 3 runs, the engine and a single prompt to
  the same model are correct equally often, except in one control case. When the record or the
  patient's words contain enough to recognise the cause, a strong model finds it in one prompt.
  We report that as it is.
- **The engine keeps a correct obvious diagnosis.** In the first-contact control case 013 the plain
  LLM answered "iron deficiency anaemia" without a cause (judged wrong, 0/3); the engine named the
  heavy periods behind it (3/3).
- **The engine asks what the record does not say.** In case 007 at first contact the engine asked
  whether an antibiotic had been given for the sinus infection, learned it was clarithromycin, and
  concluded "clarithromycin–statin interaction". The plain LLM said "statin myopathy". The judge
  rejected both: the reference names simvastatin, which the patient never named ("cholesterol
  tablets"). We kept the verdict.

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
uv run python -m bench.run_benchmark      # full benchmark (see BENCHMARK.md); 30+ min, depends on API load
uv run python -m bench.run_benchmark --resume   # continue an interrupted run
uv run python -m app.engine.pipeline case_001   # one case end to end in the terminal
```

## Repository

```
backend/
  app/models.py          data contract (Case vs CasePublic)
  app/engine/            extract · hypotheses · evaluate · guards · question · baseline · pipeline
  app/llm/client.py      the only place that calls the model
  app/api/routes.py      REST API
  bench/                 benchmark protocol, runner, report, case validator, results
  tests/
frontend/src/
  components/            EvidenceMatrix · HypothesisGraph · EvidenceTrail · PatientCard · AskPatient · BaselineCompare
data/
  README.md              case groups and how the cases were written
  cases/                 synthetic cases, criteria, medical sources
```

## Limitations

- Synthetic cases written by the team and checked against open medical sources; 13 cases
  (5 dev, 4 held-out, 2 blind, 2 control). Not validated on real patient data.
- **A decisive answer does not always change the conclusion.** In one first-contact run of
  case 001 the patient confirmed that the cough began after lisinopril, but the engine kept
  allergic rhinitis as the leading hypothesis.
- **Medicines from another prescriber.** Once any medicine is known (from the record or the
  patient's words), the engine does not ask about others. It missed a drug given outside the GP record in cases 007 (full record)
  and 010.
- **Decoys in the patient's own words.** In blind case 102 both systems blamed the damp bathroom
  the patient mentioned (mould) instead of the new feather bedding; the engine learned that the
  symptoms ease away from home but did not ask what else had changed at home.
- The model is not fully deterministic; the benchmark runs every case 3 times and reports every run.
- Decision support for a doctor, not a diagnosis. Medical content was checked against the sources
  listed in `SOURCES.md`, but not reviewed by a clinician.
- The core (facts → hypotheses → contradictions → deciding question) is domain-independent; this
  prototype is built and evaluated for medicine only.

## Team

**flex.exe** — Orest Sheremeta, Yurii Chechur. Built at Hackathon 2026, Košice, 28–29 November 2026.