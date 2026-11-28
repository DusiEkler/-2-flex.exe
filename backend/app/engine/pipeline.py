"""Orchestration of the reasoning engine: extract -> hypotheses -> evaluate -> guards -> question."""

import logging

from app.engine.evaluate import evaluate
from app.engine.extract import extract_facts
from app.engine.guards import check_analysis
from app.engine.hypotheses import generate_hypotheses
from app.engine.question import next_question
from app.models import Analysis, AnswerRequest, CasePublic

logger = logging.getLogger(__name__)


def run_pipeline(
    case: CasePublic,
    answers: list[AnswerRequest],
    previous: Analysis | None,
) -> Analysis:
    """Build the analysis for the current revision.

    The revision equals the number of answers. With `previous`, facts and hypotheses
    keep their IDs and only the new answers are processed.
    """
    revision = len(answers)
    previous_revision = previous.revision if previous else 0

    facts = extract_facts(
        case,
        answers,
        previous=previous.facts if previous else None,
        previous_revision=previous_revision,
    )
    new_fact_ids = [f.id for f in facts if previous and f.added_in > previous_revision]
    hypotheses = generate_hypotheses(
        facts,
        previous=previous.hypotheses if previous else None,
        new_fact_ids=new_fact_ids,
    )

    def build(feedback: list[str] | None = None) -> Analysis:
        evaluated, trail, conclusion = evaluate(
            facts, hypotheses, feedback=feedback, new_fact_ids=new_fact_ids
        )
        return Analysis(
            case_id=case.id,
            revision=revision,
            facts=facts,
            hypotheses=evaluated,
            trail=trail,
            conclusion=conclusion,
        )

    analysis = build()
    problems = check_analysis(analysis, previous)
    if problems:
        logger.info("Guards found %d problem(s), retrying evaluation: %s", len(problems), problems)
        analysis = build(feedback=problems)
        remaining = check_analysis(analysis, previous)
        if remaining:
            logger.warning("Analysis still has problems after retry: %s", remaining)

    asked = [a.question for a in answers if a.question]
    analysis.next_question = next_question(analysis.facts, analysis.hypotheses, asked)
    return analysis


if __name__ == "__main__":
    # Full run against the real model, with one simulated answer:
    # uv run python -m app.engine.pipeline case_001
    import json
    import sys
    import time

    from app.config import settings
    from app.models import Case

    logging.basicConfig(level=logging.INFO)
    case_id = sys.argv[1] if len(sys.argv) > 1 else "case_001"
    path = next(settings.cases_dir.glob(f"{case_id}*.json"))
    full = Case.model_validate(json.loads(path.read_text(encoding="utf-8")))
    case = full.to_public()

    def show(a: Analysis, seconds: float) -> None:
        print(f"\n=== revision {a.revision} ({seconds:.0f} s, {len(a.facts)} facts) ===")
        for h in a.hypotheses:
            mark = " (obvious)" if h.is_obvious else ""
            print(f"{h.id:>3} {h.status.upper():<11} {h.name}{mark}")
        print(f"Conclusion: {a.conclusion}")
        print(f"Next question: {a.next_question.text if a.next_question else None}")

    start = time.perf_counter()
    first = run_pipeline(case, [], None)
    show(first, time.perf_counter() - start)

    if first.next_question and full.hidden_answers:
        reply = next(iter(full.hidden_answers.values()))
        print(f'\nPatient answers: "{reply}"')
        answers = [AnswerRequest(question=first.next_question.text, answer=reply)]
        start = time.perf_counter()
        second = run_pipeline(case, answers, first)
        show(second, time.perf_counter() - start)
        new = [f for f in second.facts if f.added_in == second.revision]
        print("New facts:", [(f.id, f.text) for f in new])