"""Step 3: test every hypothesis against the facts and build the reasoning trail.

Criteria: accuracy, working with hypotheses, explainability. The model judges;
code keeps the result consistent with the facts and hypotheses that actually exist.
"""

from pydantic import BaseModel

from app.engine.render import render_facts, render_hypotheses
from app.llm.client import complete_json
from app.models import Fact, Hypothesis, HypothesisStatus, Step

# Upper bound for explains/contradicts per hypothesis; keeps the graph readable.
MAX_LINKS = 6

SYSTEM = """You are an experienced diagnostician reviewing a case for a colleague.
Test every hypothesis against the facts. Be sceptical of the obvious hypothesis.

For each hypothesis:
- explains: IDs of the key facts it actively accounts for (symptoms, their timing,
  telling findings), most important first, at most 6. Not every fact that merely fits.
- contradicts: IDs of facts that argue against it (e.g. a normal lab where the cause
  predicts an abnormal one, no response to a treatment that should work, wrong timing),
  most important first, at most 6.
- A fact never appears in both lists of the same hypothesis.
- status:
  - "leading": the single hypothesis that explains the key facts best, including their
    timing, and is not contradicted by any symptom or lab fact. At most one.
  - "rejected": contradicted by key facts, or clearly explains far less than another.
  - "alternative": plausible but not yet confirmed.
- reasoning: one or two sentences that cite fact IDs in brackets, e.g. "[f3]".

Then write the reasoning trail: 4 to 7 short steps a doctor can follow.
Start with the obvious hypothesis and what it fails to explain, end with the leading
one. Every step lists the fact IDs and hypothesis IDs it relies on.

Finally, the conclusion: one or two sentences naming the leading hypothesis and the
next practical step for the doctor. This is decision support, not a final diagnosis.

A discriminating fact is one that one hypothesis predicts and another predicts the
opposite of (e.g. dry skin is expected in anticholinergic toxicity, sweating in a
sympathomimetic one). Put it in `explains` of the first and `contradicts` of the second.
If the case lists new facts, check each new fact against every hypothesis and update
the statuses: a hypothesis contradicted by a new discriminating symptom is "rejected".

Use only the fact and hypothesis IDs listed. Ignore facts that are just noise."""


class HypothesisAssessment(BaseModel):
    id: str
    explains: list[str] = []
    contradicts: list[str] = []
    status: HypothesisStatus
    reasoning: str


class TrailStep(BaseModel):
    text: str
    fact_ids: list[str] = []
    hypothesis_ids: list[str] = []


class Evaluation(BaseModel):
    assessments: list[HypothesisAssessment]
    trail: list[TrailStep]
    conclusion: str


def _known(
    ids: list[str], valid: set[str], limit: int | None = None, keep: set[str] | None = None
) -> list[str]:
    """Keep only IDs that exist, without duplicates, up to `limit`.

    IDs in `keep` (facts added in this revision) go first, so the limit never drops them.
    """
    unique = list(dict.fromkeys(i for i in ids if i in valid))
    if keep:
        unique = [i for i in unique if i in keep] + [i for i in unique if i not in keep]
    return unique[:limit]


def evaluate(
    facts: list[Fact],
    hypotheses: list[Hypothesis],
    feedback: list[str] | None = None,
    new_fact_ids: list[str] | None = None,
) -> tuple[list[Hypothesis], list[Step], str]:
    """Fill explains/contradicts and statuses, and build the trail and the conclusion.

    `feedback` lists problems found by the guards in a previous attempt; the model
    sees them and is asked to fix them. `new_fact_ids` are the facts added in this
    revision; the model must check each of them against every hypothesis.
    """
    user = f"## Facts\n{render_facts(facts)}\n\n## Hypotheses\n{render_hypotheses(hypotheses)}"
    new_facts = [f for f in facts if f.id in set(new_fact_ids or [])]
    if new_facts:
        user += (
            "\n\n## New facts in this revision, check each against every hypothesis\n"
            f"{render_facts(new_facts)}"
        )
    if feedback:
        problems = "\n".join(f"- {p}" for p in feedback)
        user += f"\n\n## Your previous answer had these problems, fix them\n{problems}"

    result = complete_json(SYSTEM, user, Evaluation)

    fact_ids = {f.id for f in facts}
    hyp_ids = {h.id for h in hypotheses}
    assessments = {a.id: a for a in result.assessments if a.id in hyp_ids}

    evaluated = []
    for hypothesis in hypotheses:
        updated = hypothesis.model_copy(deep=True)
        assessment = assessments.get(hypothesis.id)
        if assessment is not None:
            new_ids = {f.id for f in new_facts}
            updated.explains = _known(assessment.explains, fact_ids, MAX_LINKS, new_ids)
            updated.contradicts = _known(assessment.contradicts, fact_ids, MAX_LINKS, new_ids)
            updated.status = assessment.status
            updated.reasoning = assessment.reasoning
        evaluated.append(updated)

    trail = [
        Step(
            order=index,
            text=step.text,
            fact_ids=_known(step.fact_ids, fact_ids),
            hypothesis_ids=_known(step.hypothesis_ids, hyp_ids),
        )
        for index, step in enumerate(result.trail, start=1)
    ]
    return evaluated, trail, result.conclusion


if __name__ == "__main__":
    # Manual check against the real model: uv run python -m app.engine.evaluate case_001
    import json
    import sys

    from app.config import settings
    from app.engine.extract import extract_facts
    from app.engine.hypotheses import generate_hypotheses
    from app.models import Case

    case_id = sys.argv[1] if len(sys.argv) > 1 else "case_001"
    path = next(settings.cases_dir.glob(f"{case_id}*.json"))
    case = Case.model_validate(json.loads(path.read_text(encoding="utf-8"))).to_public()

    facts = extract_facts(case, answers=[], previous=None)
    hypotheses, trail, conclusion = evaluate(facts, generate_hypotheses(facts, previous=None))

    for h in hypotheses:
        mark = " (obvious)" if h.is_obvious else ""
        print(f"{h.id:>3} {h.status.upper():<11} {h.name}{mark}")
        print(f"      explains={h.explains} contradicts={h.contradicts}")
        print(f"      {h.reasoning}")
    print("\nTrail:")
    for step in trail:
        print(f"  {step.order}. {step.text}  {step.fact_ids} {step.hypothesis_ids}")
    print(f"\nConclusion: {conclusion}")