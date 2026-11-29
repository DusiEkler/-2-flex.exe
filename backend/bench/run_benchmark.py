"""Benchmark runner. The protocol is defined in bench/BENCHMARK.md; read it first.

Run from `backend/`:
    uv run python -m bench.run_benchmark                      # full protocol
    uv run python -m bench.run_benchmark --runs 1 --cases case_001 case_011   # quick trial
Results go to bench/results.json (every raw output) and a summary is printed by criterion.
"""

import argparse
import json
import logging
import statistics
import subprocess
import threading
import time
import traceback
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel

from app.config import settings
from app.engine.baseline import run_baseline
from app.engine.guards import check_analysis
from app.engine.pipeline import run_pipeline
from app.llm.client import complete_json
from app.models import Analysis, AnswerRequest, Case, CasePublic, MedicalRecord

AUX_MODEL = "gpt-oss-120b"  # patient simulator and judge: a different model than the one tested
MAX_QUESTIONS = 2
DEFAULT_CONTROLS = ["case_012", "case_013"]
# Written after the engine changes, never run before the full benchmark (see BENCHMARK.md).
DEFAULT_BLIND = ["case_101", "case_102"]
GROUPS = ("main", "blind", "control")
RESULTS_PATH = Path(__file__).parent / "results.json"

logger = logging.getLogger("bench")

# ---------------------------------------------------------------------------
# Patient simulator and judge
# ---------------------------------------------------------------------------

SIMULATOR_SYSTEM = """You play a patient in a medical consultation.
You know only what you already told the doctor (your own words), your own medical history
(conditions, medicines, past visits) and your facts below. You do not know test results.

Answer the doctor's question in the first person, in one or two plain sentences.
- If your facts answer the question, use them and list every key you used in used_keys
  (a question about two things can use two keys).
- If the question asks about your medicines, conditions or past visits, answer from your
  medical history and leave used_keys empty.
- If the question asks whether you have a symptom, exposure or habit that is not in your
  own words, your history or your facts, you do not have it: say so plainly (e.g. "No, I
  haven't noticed that.") and leave used_keys empty.
- If the question asks for something you cannot know (e.g. a test result), answer exactly
  "I'm not sure." and leave used_keys empty.
Never volunteer facts the question does not ask about."""

JUDGE_SYSTEM = """You grade a diagnostic system against a reference diagnosis.
Decide whether the proposed diagnosis names the same underlying cause as the reference.
Accept synonyms and more specific forms of the same cause. Reject broader categories
(e.g. "medication side effect"), different causes, and hedged answers that list several
causes without committing to the reference one. Give a one-line reason."""

MATCH_SYSTEM = """You grade a list of candidate hypotheses against a reference diagnosis.
Return the ID of the candidate that names the same underlying cause as the reference
(synonyms and more specific forms count), or null if none does."""


class SimulatedAnswer(BaseModel):
    answer: str
    used_keys: list[str] = []


class Verdict(BaseModel):
    correct: bool
    reason: str


class Match(BaseModel):
    matching_id: str | None = None


def _history(case: Case) -> str:
    """What the patient knows about their own record: not lab values or doctors' notes."""
    lines = [
        *(f"- condition: {c}" for c in case.record.conditions),
        *(f"- medicine: {m}" for m in case.record.medications),
        *(f"- visit: {e}" for e in case.record.encounters),
    ]
    return "\n".join(lines) or "- (nothing recorded)"


def simulate_patient(case: Case, question: str) -> SimulatedAnswer:
    facts = "\n".join(f"- {key}: {value}" for key, value in case.hidden_answers.items())
    user = (
        f"## What you already told the doctor\n{case.narrative}\n\n"
        f"## Your medical history\n{_history(case)}\n\n"
        f"## Your facts\n{facts}\n\n## The doctor asks\n{question}"
    )
    answer = complete_json(SIMULATOR_SYSTEM, user, SimulatedAnswer, model=AUX_MODEL)
    # Keep only real keys, in order, without duplicates.
    answer.used_keys = [k for k in dict.fromkeys(answer.used_keys) if k in case.hidden_answers]
    return answer


def reference(case: Case) -> str:
    aliases = ", ".join(case.ground_truth_aliases) or "(none)"
    return f"Reference diagnosis: {case.ground_truth}\nAccepted synonyms: {aliases}"


def judge(case: Case, diagnosis: str | None) -> Verdict:
    if not diagnosis:
        return Verdict(correct=False, reason="No diagnosis given.")
    user = f"{reference(case)}\n\nProposed diagnosis: {diagnosis}"
    return complete_json(JUDGE_SYSTEM, user, Verdict, model=AUX_MODEL)


def truth_in_hypotheses(case: Case, analysis: Analysis) -> bool:
    listing = "\n".join(f"- {h.id}: {h.name}" for h in analysis.hypotheses)
    result = complete_json(
        MATCH_SYSTEM, f"{reference(case)}\n\n## Candidates\n{listing}", Match, model=AUX_MODEL
    )
    return result.matching_id in {h.id for h in analysis.hypotheses}


# ---------------------------------------------------------------------------
# One run of one system on one case in one setting
# ---------------------------------------------------------------------------


@dataclass
class RunResult:
    case_id: str
    group: str  # "main", "blind" or "control"
    setting: str  # "A" (full record) or "B" (first contact)
    system: str  # "baseline" or "engine"
    run: int
    ok: bool = True
    error: str | None = None
    # Accuracy
    diagnosis_rev0: str | None = None
    correct_rev0: bool | None = None
    diagnosis_final: str | None = None
    correct_final: bool | None = None
    judge_reasons: list[str] = field(default_factory=list)
    # Process (engine only)
    truth_in_hypotheses: bool | None = None
    obvious_challenged: bool | None = None
    control_kept: bool | None = None
    question_hit: bool | None = None
    deciding_reached: bool | None = None
    questions: list[dict] = field(default_factory=list)
    quoted_evidence: float | None = None
    trail_cited: float | None = None
    guards_clean: bool | None = None
    # Technical
    latency_rev0: float | None = None
    latency_answers: list[float] = field(default_factory=list)


def public_view(case: Case, setting: str) -> CasePublic:
    public = case.to_public()
    if setting == "B":  # First contact: demographics and the patient's words only.
        public = public.model_copy(update={"record": MedicalRecord()})
    return public


def leading(analysis: Analysis) -> str | None:
    lead = next((h for h in analysis.hypotheses if h.status == "leading"), None)
    return lead.name if lead else None


def process_metrics(result: RunResult, analysis: Analysis) -> None:
    linked = {fid for h in analysis.hypotheses for fid in h.explains + h.contradicts}
    linked_facts = [f for f in analysis.facts if f.id in linked]
    result.quoted_evidence = (
        sum(1 for f in linked_facts if f.quote) / len(linked_facts) if linked_facts else 0.0
    )
    result.trail_cited = (
        sum(1 for s in analysis.trail if s.fact_ids) / len(analysis.trail)
        if analysis.trail
        else 0.0
    )
    obvious = next((h for h in analysis.hypotheses if h.is_obvious), None)
    if result.group == "control":
        result.control_kept = bool(obvious and obvious.status == "leading")
    else:
        result.obvious_challenged = bool(
            obvious and obvious.status != "leading" and obvious.contradicts
        )


def run_engine(case: Case, setting: str, result: RunResult) -> None:
    public = public_view(case, setting)
    deciding = set(getattr(case, "deciding_answer_keys", []) or [])

    start = time.perf_counter()
    analysis = run_pipeline(public, answers=[], previous=None)
    result.latency_rev0 = time.perf_counter() - start
    result.diagnosis_rev0 = leading(analysis)
    clean = not check_analysis(analysis)
    result.truth_in_hypotheses = truth_in_hypotheses(case, analysis)

    # No question asked counts as a miss when the case has a deciding answer.
    result.question_hit = False if deciding else None
    result.deciding_reached = False if deciding else None
    answers: list[AnswerRequest] = []
    for index in range(MAX_QUESTIONS):
        if analysis.next_question is None:
            break
        question = analysis.next_question.text
        reply = simulate_patient(case, question)
        result.questions.append(
            {"question": question, "answer": reply.answer, "used_keys": reply.used_keys}
        )
        hit = bool(deciding.intersection(reply.used_keys))
        if index == 0 and deciding:
            result.question_hit = hit
        if hit:
            result.deciding_reached = True
        answers.append(AnswerRequest(question=question, answer=reply.answer, source="patient"))
        previous = analysis
        start = time.perf_counter()
        analysis = run_pipeline(public, answers=answers, previous=previous)
        result.latency_answers.append(time.perf_counter() - start)
        clean = clean and not check_analysis(analysis, previous)

    result.diagnosis_final = leading(analysis)
    result.guards_clean = clean
    process_metrics(result, analysis)

    v0 = judge(case, result.diagnosis_rev0)
    vf = (
        v0
        if result.diagnosis_final == result.diagnosis_rev0
        else judge(case, result.diagnosis_final)
    )
    result.correct_rev0, result.correct_final = v0.correct, vf.correct
    result.judge_reasons = [v0.reason, vf.reason]


def run_baseline_once(case: Case, setting: str, result: RunResult) -> None:
    start = time.perf_counter()
    answer = run_baseline(public_view(case, setting))
    result.latency_rev0 = time.perf_counter() - start
    verdict = judge(case, answer.diagnosis)
    result.diagnosis_rev0 = result.diagnosis_final = answer.diagnosis
    result.correct_rev0 = result.correct_final = verdict.correct
    result.judge_reasons = [verdict.reason]


def execute(case: Case, group: str, setting: str, system: str, run: int) -> RunResult:
    result = RunResult(case_id=case.id, group=group, setting=setting, system=system, run=run)
    try:
        (run_engine if system == "engine" else run_baseline_once)(case, setting, result)
    except Exception as err:  # noqa: BLE001 - a failed run is recorded, not hidden.
        result.ok = False
        result.error = f"{type(err).__name__}: {err}"
        logger.debug(traceback.format_exc())
    return result


# ---------------------------------------------------------------------------
# Summary by judging criterion
# ---------------------------------------------------------------------------


def _share(values: list) -> float | None:
    values = [v for v in values if v is not None]
    return round(sum(1 for v in values if v) / len(values), 3) if values else None


def _mean(values: list) -> float | None:
    values = [v for v in values if v is not None]
    return round(statistics.mean(values), 3) if values else None


def _median(values: list) -> float | None:
    values = [v for v in values if v is not None]
    return round(statistics.median(values), 1) if values else None


def summarize(results: list[RunResult]) -> dict:
    summary: dict = {}
    for setting in sorted({r.setting for r in results}):
        block: dict = {}
        for group in GROUPS:
            rows = [r for r in results if r.setting == setting and r.group == group and r.ok]
            if not rows:
                continue
            base = [r for r in rows if r.system == "baseline"]
            eng = [r for r in rows if r.system == "engine"]

            def stable(rs: list[RunResult], attr: str) -> int:
                by_case = defaultdict(list)
                for r in rs:
                    by_case[r.case_id].append(getattr(r, attr))
                return sum(1 for values in by_case.values() if values and all(values))

            block[group] = {
                "cases": len({r.case_id for r in rows}),
                "accuracy": {
                    "baseline": _share([r.correct_final for r in base]),
                    "engine_rev0": _share([r.correct_rev0 for r in eng]),
                    "engine_final": _share([r.correct_final for r in eng]),
                    "stable_cases_baseline": stable(base, "correct_final"),
                    "stable_cases_engine_final": stable(eng, "correct_final"),
                },
                "bias_and_hypotheses": {
                    "truth_in_hypotheses": _share([r.truth_in_hypotheses for r in eng]),
                    "obvious_challenged": _share([r.obvious_challenged for r in eng]),
                    "control_kept": _share([r.control_kept for r in eng]),
                    "question_hit": _share([r.question_hit for r in eng]),
                    "deciding_reached": _share([r.deciding_reached for r in eng]),
                },
                "explainability": {
                    "quoted_evidence": _mean([r.quoted_evidence for r in eng]),
                    "trail_cited": _mean([r.trail_cited for r in eng]),
                    "guards_clean": _share([r.guards_clean for r in eng]),
                },
                "technical": {
                    "latency_rev0_engine_s": _median([r.latency_rev0 for r in eng]),
                    "latency_answer_engine_s": _median([x for r in eng for x in r.latency_answers]),
                    "latency_baseline_s": _median([r.latency_rev0 for r in base]),
                },
            }
        block["failures"] = sum(1 for r in results if r.setting == setting and not r.ok)
        summary[setting] = block
    return summary


def print_summary(summary: dict) -> None:
    names = {"A": "A. Full record", "B": "B. First contact"}
    for setting, block in summary.items():
        print(f"\n=== {names.get(setting, setting)}  (failures: {block['failures']}) ===")
        for group in GROUPS:
            if group not in block:
                continue
            print(f"  [{group}, {block[group]['cases']} cases]")
            for criterion, metrics in block[group].items():
                if criterion == "cases":
                    continue
                shown = ", ".join(f"{k}={v}" for k, v in metrics.items() if v is not None)
                print(f"    {criterion:<20} {shown}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def git_commit() -> str:
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
        changes = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    # "-dirty" means the run used code that differs from the commit.
    return f"{commit}-dirty" if changes else commit


def load_cases(wanted: list[str] | None) -> list[Case]:
    cases = []
    for path in sorted(settings.cases_dir.glob("case_*.json")):
        case = Case.model_validate(json.loads(path.read_text(encoding="utf-8")))
        if not wanted or case.id in wanted:
            cases.append(case)
    return cases


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the flex.exe benchmark (see bench/BENCHMARK.md)."
    )
    parser.add_argument("--runs", type=int, default=3, help="runs per case, setting and system")
    parser.add_argument("--settings", nargs="+", default=["A", "B"], choices=["A", "B"])
    parser.add_argument("--cases", nargs="+", help="case IDs to run (default: all)")
    parser.add_argument("--controls", nargs="*", default=DEFAULT_CONTROLS, help="control case IDs")
    parser.add_argument("--blind", nargs="*", default=DEFAULT_BLIND, help="blind case IDs")
    parser.add_argument("--workers", type=int, default=4, help="parallel runs (PERUN allows 4)")
    parser.add_argument("--out", type=Path, default=RESULTS_PATH)
    parser.add_argument(
        "--resume",
        action="store_true",
        help="keep successful runs already in --out and only run the missing or failed ones",
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(message)s")

    cases = load_cases(args.cases)

    def group_of(case: Case) -> str:
        if case.id in args.controls:
            return "control"
        return "blind" if case.id in args.blind else "main"

    jobs = [
        (case, group_of(case), setting, system, run)
        for case in cases
        for setting in args.settings
        for system in ("baseline", "engine")
        for run in range(1, args.runs + 1)
    ]
    meta = {
        "started_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "git_commit": git_commit(),
        "model_under_test": settings.llm_model,
        "simulator_and_judge_model": AUX_MODEL,
        "runs": args.runs,
        "settings": args.settings,
        "cases": [c.id for c in cases],
        "controls": [c.id for c in cases if c.id in args.controls],
        "blind": [c.id for c in cases if c.id in args.blind],
        "max_questions": MAX_QUESTIONS,
    }
    print(
        f"{len(jobs)} runs: {len(cases)} cases x {len(args.settings)} settings x 2 systems x {args.runs}"
    )

    results: list[RunResult] = []
    if args.resume and args.out.exists():
        previous = json.loads(args.out.read_text(encoding="utf-8"))
        results = [RunResult(**r) for r in previous["runs"] if r["ok"]]
        done_keys = {(r.case_id, r.setting, r.system, r.run) for r in results}
        jobs = [j for j in jobs if (j[0].id, j[2], j[3], j[4]) not in done_keys]
        meta["resumed_from"] = previous["meta"].get("started_at")
        print(f"Resuming: {len(results)} runs kept, {len(jobs)} to run.")
    lock = threading.Lock()

    def save(final: bool = False) -> None:
        payload = {
            "meta": meta | {"complete": final},
            "summary": summarize(results),
            "runs": [asdict(r) for r in results],
        }
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(execute, *job) for job in jobs]
        for done, future in enumerate(as_completed(futures), start=1):
            r = future.result()
            with lock:
                results.append(r)
                save()
            mark = (
                "ERROR " + (r.error or "")
                if not r.ok
                else (
                    f"rev0={'✓' if r.correct_rev0 else '✗'} final={'✓' if r.correct_final else '✗'}"
                )
            )
            print(
                f"[{done:>3}/{len(jobs)}] {r.case_id} {r.setting} {r.system:<8} run {r.run}: {mark}"
            )

    meta["finished_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    save(final=True)
    print_summary(summarize(results))
    print(f"\nRaw results: {args.out}")


if __name__ == "__main__":
    main()