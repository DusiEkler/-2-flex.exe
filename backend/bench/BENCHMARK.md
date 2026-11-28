# Benchmark protocol

Written on 2026-11-28 at 21:20, **before** the benchmark was run. Changes to this protocol after
the first run are listed in the change log at the bottom, with the reason.

## Why the benchmark looks like this

On the first five cases (001, 002, 003, 004, 011) a single-prompt baseline using the same model
found the hidden cause from the full record in every case, and so did the engine. A strong model
already has the medical knowledge. The benchmark therefore measures two things separately:

1. **Accuracy** in two settings: with the full record, and at first contact, when the record is
   not available and the deciding information has to be asked for.
2. **The process** the challenge asks for: challenging the obvious hypothesis, testing
   hypotheses with a question, and an explainable, evidence-backed reasoning trail. The baseline
   cannot be scored on these, because it does not produce them.

## Systems

| System | What it gets | What it does |
|---|---|---|
| **Baseline** | the same case text as the engine | one prompt: most likely diagnosis + two-sentence explanation. Cannot ask questions. |
| **Engine** | the same case text | extract → hypotheses → evaluate → guards → question; may ask up to **2** questions to the simulated patient |

Both use the same model: `deepseek-v4.1-flash` on the PERUN platform, temperature 0.

## Roles that see hidden data

| Role | Sees | Model |
|---|---|---|
| Engine and baseline | `CasePublic` only (never `ground_truth`, `ground_truth_aliases`, `hidden_answers`) | `deepseek-v4.1-flash` |
| **Patient simulator** | the question + the patient's own words (`narrative`) + their own history (conditions, medicines, visits; not lab values or doctors' notes) + `hidden_answers`; symptoms not in them are answered "no", things a patient cannot know "I'm not sure" | `gpt-oss-120b` |
| **Judge** | a diagnosis + `ground_truth` + `ground_truth_aliases` → correct yes/no + one-line reason | `gpt-oss-120b` |

The simulator and judge use a different model than the systems under test, to reduce self-agreement.
All raw inputs and outputs of the simulator and judge are saved in `results.json`.

## Settings

- **A. Full record:** the case as written (record + narrative).
- **B. First contact:** demographics + narrative only; the record is withheld. This is the situation
  at a first visit or phone triage. The cases are not changed: the same files are used, the record
  is removed by the benchmark script.

## Cases

- Every committed case in `data/cases/` is included. None is left out after seeing results.
- **Control cases** (the obvious diagnosis is the correct one) are reported separately.
- **Blind cases**, written by a team member who did not tune the prompts on them, are reported
  separately if they exist.

## Runs

- Each case × setting × system is run **3 times** (the model is not fully deterministic).
- A case counts as correct in a run if the judge says so; we report the share over all runs and
  the number of cases correct in all 3 runs (stability).

## Metrics, grouped by the judging criteria

### Accuracy in finding the hidden cause (35%)
| Metric | Definition |
|---|---|
| `acc_A_baseline` | baseline correct, setting A |
| `acc_A_engine_rev0` | engine leading hypothesis correct before any question, setting A |
| `acc_A_engine_final` | engine leading hypothesis correct after up to 2 questions, setting A |
| `acc_B_baseline`, `acc_B_engine_rev0`, `acc_B_engine_final` | the same, setting B |
| `stable_cases` | cases correct in all 3 runs (per system and setting) |

### Overcoming bias and working with hypotheses (25%)
| Metric | Definition |
|---|---|
| `truth_in_hypotheses` | the correct cause is among the engine's hypotheses at revision 0 |
| `obvious_challenged` | in non-control cases: the obvious hypothesis ends not leading, with at least one contradicting fact |
| `control_kept` | in control cases: the obvious hypothesis stays leading (no over-correction) |
| `question_hit` | the engine's first question makes the simulator answer from one of the case's deciding answers (`deciding_answer_keys`) |
| `deciding_reached` | any of the engine's questions (up to 2) makes the simulator answer from a deciding answer |

### Explainability and reasoning trail (20%)
| Metric | Definition |
|---|---|
| `quoted_evidence` | share of facts linked to a hypothesis that carry a verified verbatim quote |
| `trail_cited` | share of trail steps that cite at least one fact |
| `guards_clean` | share of analyses with no consistency violations left after the retry |

### Technical execution (20%)
| Metric | Definition |
|---|---|
| `latency_rev0`, `latency_answer` | median seconds for the first analysis and for each answer |
| `failures` | runs that ended with a model error |

## Optional: smaller model
If time allows, settings A and B are repeated with `gpt-oss-120b` for **both** systems, to see
whether the pipeline helps a smaller model more.

## Reporting rules
- The benchmark runs with one command: `uv run python -m bench.run_benchmark`.
- `bench/results.json` stores every raw output, the model names and the git commit of the code.
- Numbers in the README and on the slides come only from `results.json`.
- If the engine or prompts change after a run, the **whole** benchmark is run again and the new
  commit is recorded. No partial reruns of selected cases.
- Ties are reported as ties.

## Change log
- **2026-11-28 21:45, before the first full run.** A trial run on 2 cases (setting A, 1 run)
  showed the patient simulator answering "I'm not sure" to questions about symptoms the patient
  does not have (e.g. "Do you have a stiff neck?"). A real patient would say no. The simulator
  now also sees the patient's own words and answers "no" for symptoms, exposures and habits that
  are not in them or in `hidden_answers`; "I'm not sure" is kept for things a patient cannot know.
  Only the simulator changed; cases, engine, baseline and metrics are unchanged. The baseline
  asks no questions, so it is not affected.
- **2026-11-28 22:05, before the first full run.** `deciding_answer_key` became a list,
  `deciding_answer_keys`, because some cases have more than one answer that separates the hidden
  cause from the strongest decoy. `question_hit` counts an answer from any key in the list.
  The keys are chosen from the case design (what separates the hidden cause from the strongest
  decoy), not from the questions the engine happened to ask.
- **2026-11-28 23:30, before the first full run.** A trial in setting B (cases 002 and 011, 1 run)
  showed two issues.
  (1) Instrument: in setting B the simulator did not know the patient's own medicines, because
  they are only in the record; a question about eye drops would have been answered "no". A real
  patient knows their medicines. The simulator now also sees the patient's own history
  (conditions, medicines, visits), not lab values or doctors' notes.
  (2) Engine: it only asked questions that separate hypotheses it already had, so a cause it had
  not considered (a new drug) could not be found at first contact. The question step now takes a
  medication history first when no medicine is known yet, as a doctor would. This is a general
  rule, not specific to any case; blind cases test whether it generalises.
  Added `deciding_reached` next to the strict `question_hit`; both are reported.
- **2026-11-28 23:55, before the first full run.** A trial in setting B (cases 002 and 011,
  1 run) showed the simulator answering a two-part question ("dry mouth or trouble peeing?")
  from two of its facts but reporting no key, because it could report only one. `used_key`
  became a list, `used_keys`; `question_hit` and `deciding_reached` count a question when any
  key it used is in `deciding_answer_keys`. Only the instrument changed. The same trial showed
  run-to-run variation (case_002 engine final was wrong in the previous trial and right in
  this one), which is why the protocol uses 3 runs and reports stable cases.
- **2026-11-29 00:45, before the first full run.** Two blind cases added: case_101 and case_102.
  They were written by Orest and Claude after the last engine change (medication history first,
  23:30), to test whether that rule and the engine in general work on cases nobody tuned against.
  Yuriy, who changes the engine, has not read them. They follow criteria v2, pass
  `validate_cases`, and are committed before any run. They are run for the first time in the full
  benchmark and reported as a separate group, `blind`. The engine is not changed after that run,
  whatever the result. case_101 has a medicine as the hidden cause; case_102 does not, so it also
  shows what the medication-history question costs when medicines are not the answer.
  `git_commit` in the results now ends in `-dirty` when the run used uncommitted code.