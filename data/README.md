# Data

Synthetic patient cases for the flex.exe benchmark and demo. **No real patients.** This is a
research prototype, not medical advice.

| Path                    | What it is                                                             |
| ----------------------- | ---------------------------------------------------------------------- |
| `cases/case_NNN_*.json` | one case per file, in the `Case` format from `backend/app/models.py`   |
| `cases/CRITERIA.md`     | the difficulty criteria (v1, v2), written before the cases were tested |
| `cases/SOURCES.md`      | one open medical source per case, used to check the medicine           |
| `records/`              | a background record converted from Synthea (see "Synthea" below)       |

## What a case contains

A case is what a doctor would see, plus what only the benchmark may see.

| Field                                                                               | Seen by the engine             | Purpose                                                                 |
| ----------------------------------------------------------------------------------- | ------------------------------ | ----------------------------------------------------------------------- |
| `patient`, `record` (conditions, medications, labs, encounters, notes), `narrative` | yes                            | the record with realistic noise, and the patient's own words            |
| `hidden_answers`                                                                    | no, only the patient simulator | how the patient answers follow-up questions                             |
| `ground_truth`, `ground_truth_aliases`                                              | no, only the judge             | the real cause and acceptable names for it                              |
| `deciding_answer_keys`                                                              | no, only the scoring           | which hidden answers separate the hidden cause from the strongest decoy |

The engine and the API only ever receive `CasePublic` (`Case.to_public()`), so the answer cannot
leak into the reasoning.

## How the cases were written

Each case has a hidden cause, an obvious first diagnosis that the doctor in the notes believes,
two or more decoys, realistic noise (unrelated conditions, routine visits, normal labs), and at
least 18 months of history. Under criteria v2 (from case 002) the fact that decides between the
hidden cause and the strongest decoy is only in `hidden_answers`: it can be learned only by asking.

Honesty rules (see `cases/CRITERIA.md` and `backend/bench/BENCHMARK.md`):

1. Difficulty criteria are fixed before testing and enforced by `backend/bench/validate_cases.py`.
2. Every case is committed **before** its first run. The git history shows this.
3. Cases are not edited to change a result. Only real errors are fixed, each in its own
   `fix(data):` commit with the reason (so far: one lab interpretation in case 001).
4. Every committed case is in the benchmark; none is left out after seeing results.
5. `deciding_answer_keys` were chosen from each case's design, not from the questions the engine asked.

## The cases

| ID  | Complaint (`title`)                         | Obvious first diagnosis                             | Hidden cause                                                               | Group            |
| --- | ------------------------------------------- | --------------------------------------------------- | -------------------------------------------------------------------------- | ---------------- |
| 001 | Persistent dry cough                        | acute bronchitis                                    | ACE inhibitor cough (lisinopril)                                           | dev, criteria v1 |
| 002 | Morning headaches                           | tension headache / migraine                         | carbon monoxide from a gas boiler                                          | dev              |
| 003 | Fatigue and abdominal pain                  | NSAID gastritis, iron deficiency                    | lead from stripping old paint                                              | dev              |
| 004 | Low mood and tiredness                      | postnatal depression                                | postpartum thyroiditis (hypothyroid phase)                                 | dev              |
| 011 | Racing heart and blurred vision             | viral illness / arrhythmia                          | anticholinergic toxicity from atropine eye drops (the organisers' example) | dev              |
| 006 | Episodes of breathlessness and racing heart | panic disorder relapse                              | pulmonary embolism after a long-haul flight on the combined pill           | held-out         |
| 007 | Muscle aches and weakness                   | exertional muscle injury after a new gym            | simvastatin + clarithromycin interaction (antibiotic not in the GP record) | held-out         |
| 008 | Flu that won't go away                      | post-viral illness                                  | early disseminated Lyme disease with carditis                              | held-out         |
| 010 | Dizziness and confusion                     | urinary infection, thiazide hyponatraemia, dementia | citalopram-induced SIADH on a thiazide (SSRI not in the GP record)         | held-out         |
| 012 | Cough and fever                             | community-acquired pneumonia                        | **the same** (control)                                                     | control          |
| 013 | Tiredness and breathlessness on stairs      | iron deficiency from heavy periods                  | **the same** (control)                                                     | control          |

**Groups.**

- **dev:** the engine's prompts were changed after looking at results on these cases
