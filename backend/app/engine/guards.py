"""Checks that keep the model's analysis consistent with the data contract.

The model makes the judgement; these checks catch answers that break basic logic.
Each problem is returned as a short sentence the model can read and fix.
"""

from app.models import Analysis

# Fact kinds that a leading hypothesis is not allowed to contradict.
_HARD_EVIDENCE = {"symptom", "lab"}
_NOT_EVALUATED = "Not evaluated yet."


def check_analysis(analysis: Analysis, previous: Analysis | None = None) -> list[str]:
    """Return a list of contract violations; an empty list means the analysis is valid."""
    problems: list[str] = []
    facts = {f.id: f for f in analysis.facts}
    hyp_ids = {h.id for h in analysis.hypotheses}

    # References point to things that exist.
    for h in analysis.hypotheses:
        for fact_id in h.explains + h.contradicts:
            if fact_id not in facts:
                problems.append(f"{h.id} refers to unknown fact {fact_id}.")
    for step in analysis.trail:
        for fact_id in step.fact_ids:
            if fact_id not in facts:
                problems.append(f"Trail step {step.order} refers to unknown fact {fact_id}.")
        for hyp_id in step.hypothesis_ids:
            if hyp_id not in hyp_ids:
                problems.append(f"Trail step {step.order} refers to unknown hypothesis {hyp_id}.")
    if analysis.next_question:
        for hyp_id in analysis.next_question.distinguishes:
            if hyp_id not in hyp_ids:
                problems.append(f"The question refers to unknown hypothesis {hyp_id}.")

    # Exactly one obvious hypothesis, at most one leading.
    obvious = [h.id for h in analysis.hypotheses if h.is_obvious]
    if len(obvious) != 1:
        problems.append(f"Exactly one hypothesis must be the obvious one, found {obvious}.")
    leading = [h for h in analysis.hypotheses if h.status == "leading"]
    if len(leading) > 1:
        problems.append(f"At most one hypothesis may be leading, found {[h.id for h in leading]}.")

    for h in analysis.hypotheses:
        # Every hypothesis was evaluated.
        if h.reasoning == _NOT_EVALUATED:
            problems.append(f"{h.id} ({h.name}) was not evaluated.")
        # A fact cannot both support and contradict the same hypothesis.
        both = sorted(set(h.explains) & set(h.contradicts))
        if both:
            problems.append(f"{h.id} lists {both} both in explains and contradicts.")

    # The leading hypothesis is not contradicted by symptoms or lab results.
    for h in leading:
        hard = [i for i in h.contradicts if i in facts and facts[i].kind in _HARD_EVIDENCE]
        if hard:
            problems.append(
                f"Leading hypothesis {h.id} is contradicted by symptom or lab facts {hard}; "
                "either it is not leading or those facts do not contradict it."
            )

    # Nothing from the previous revision disappeared.
    if previous is not None:
        missing_facts = sorted({f.id for f in previous.facts} - set(facts))
        missing_hyps = sorted({h.id for h in previous.hypotheses} - hyp_ids)
        if missing_facts:
            problems.append(f"Facts from the previous revision are missing: {missing_facts}.")
        if missing_hyps:
            problems.append(f"Hypotheses from the previous revision are missing: {missing_hyps}.")

    return list(dict.fromkeys(problems))