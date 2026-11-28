"""Step 4: ask the single question that best separates the top two hypotheses.

Criterion: hypothesis testing. This is the "order a test" moment: instead of
guessing, the system asks for the one piece of information that decides.

Before that, the basics: if nothing is known about the patient's medicines yet (e.g. a
first contact without a record), the engine first takes a medication history, the way a
doctor would. A cause the hypotheses have not considered yet, such as a new drug, can
only be found this way.
"""

from pydantic import BaseModel

from app.engine.render import render_facts
from app.llm.client import complete_json
from app.models import Fact, Hypothesis, Question

SYSTEM = """You are an experienced diagnostician talking to a patient.
Two hypotheses remain. Ask the one question that would best tell them apart.

Rules:
- Ask the patient directly, in plain everyday language, one short question.
- The answer must make one hypothesis clearly more likely than the other
  (e.g. timing of a medication, an exposure, a symptom one cause predicts and the other does not).
- Do not repeat a question that was already asked.
- If no question to the patient would help, return null."""


MEDICATION_HISTORY_QUESTION = (
    "Are you taking any medicines at the moment, including over-the-counter drugs, eye or "
    "nose drops, creams or supplements, and have you started or stopped anything in the last "
    "few weeks?"
)


class ProposedQuestion(BaseModel):
    question: str | None = None


def _score(h: Hypothesis) -> int:
    return len(h.explains) - 2 * len(h.contradicts)


def _top_two(hypotheses: list[Hypothesis]) -> tuple[Hypothesis, Hypothesis] | None:
    """The leading hypothesis and its strongest rival, or the two strongest alternatives."""
    open_ = [h for h in hypotheses if h.status != "rejected"]
    if len(open_) < 2:
        return None
    ranked = sorted(open_, key=lambda h: (h.status != "leading", -_score(h)))
    return ranked[0], ranked[1]


def next_question(
    facts: list[Fact],
    hypotheses: list[Hypothesis],
    asked: list[str],
) -> Question | None:
    """Return the question to ask next, or None when no open rival is left."""
    pair = _top_two(hypotheses)
    if pair is None:
        return None
    first, second = pair

    # Take a medication history first if no medicine is known yet and it was not asked.
    knows_medicines = any(f.kind == "medication" for f in facts)
    if not knows_medicines and MEDICATION_HISTORY_QUESTION not in asked:
        return Question(text=MEDICATION_HISTORY_QUESTION, distinguishes=[first.id, second.id])

    already = "\n".join(f"- {q}" for q in asked) or "- (none)"
    user = (
        f"## Facts\n{render_facts(facts)}\n\n"
        f"## Hypotheses to separate\n"
        f"- {first.id}: {first.name} ({first.status})\n"
        f"- {second.id}: {second.name} ({second.status})\n\n"
        f"## Questions already asked\n{already}"
    )
    result = complete_json(SYSTEM, user, ProposedQuestion)
    if not result.question or not result.question.strip():
        return None
    return Question(text=result.question.strip(), distinguishes=[first.id, second.id])