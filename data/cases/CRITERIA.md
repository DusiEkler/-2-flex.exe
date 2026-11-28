# Case criteria

## v1 (2026-11-28 16:55) — applies to case_001
Realistic noisy record; enforced by `bench/validate_cases.py`.

## v2 (2026-11-28 17:50) — applies to case_002 and later
Added after case_001 v1 showed that a single-prompt baseline solves a well-known
association even in a noisy record (3/3 runs). case_001 stays unchanged in the benchmark.

1. The record makes the hidden cause plausible but does not separate it from the strongest
   decoy. The deciding fact exists only in `hidden_answers` and can be learned only by asking.
2. At least one decoy explains the record as well as the hidden cause does.
3. Prefer non-textbook links: interactions between drugs from different prescribers,
   symptom clusters in a household, exposures through hobbies or work.

The benchmark reports revision-0 accuracy (same information as the baseline) and
accuracy after up to two questions separately.