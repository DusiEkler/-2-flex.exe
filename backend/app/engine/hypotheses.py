"""Step 2: propose the obvious explanation and the alternatives worth testing.

Criterion: overcoming bias. The first intuitive guess is named explicitly so the
next step can challenge it instead of silently adopting it.
"""

import re

from pydantic import BaseModel, Field

from app.engine.ids import next_ids
from app.engine.render import render_facts, render_hypotheses
from app.llm.client import complete_json
from app.models import Fact, Hypothesis

INITIAL_SYSTEM = """You are an experienced diagnostician known for catching what others miss.
Given the facts of a case, propose the hypotheses worth testing. Do not judge them yet.

1. First, name the obvious explanation: the diagnosis a busy clinician would give at
   first sight, or the one already written in the record. Mark it is_obvious=true.
2. Then propose 2 to 4 alternatives, prioritising causes that would also explain the
   facts the obvious one does not. Look deliberately at medication side effects and
   interactions, environmental and occupational exposures, recent travel, and the
   timing of events relative to when symptoms began.

Each hypothesis is one specific cause (e.g. "ACE inhibitor induced cough"),
not a category (e.g. "medication problem").

Never merge two independent causes into one hypothesis (e.g. "combined X and Y toxicity",
"additive X and Y toxicity"):
propose X and Y as separate hypotheses so they can be tested against each other. A single
mechanism that needs two drugs, such as a drug interaction, is one cause and is allowed."""

UPDATE_SYSTEM = """You are an experienced diagnostician known for catching what others miss.
New facts were added to a case that already has hypotheses. Propose new hypotheses only
if the new facts point to a cause that none of the existing hypotheses covers.
Usually the right answer is an empty list. Never repeat an existing hypothesis.
Each hypothesis is one specific cause, not a category. Set is_obvious=false.

Never merge two independent causes into one hypothesis (e.g. "combined X and Y toxicity",
"additive X and Y toxicity"):
propose X and Y as separate hypotheses so they can be tested against each other. A single
mechanism that needs two drugs, such as a drug interaction, is one cause and is allowed."""


class ProposedHypothesis(BaseModel):
    """A hypothesis as returned by the model, before an ID is assigned."""

    name: str
    is_obvious: bool = False


class ProposedHypotheses(BaseModel):
    hypotheses: list[ProposedHypothesis] = Field(max_length=5)


# Names that hedge between two independent causes instead of committing to one.
# "X combined with Y" usually names one interaction and is kept; "combined X and Y" is a hedge.
_MERGED = re.compile(
    r"\b(additive|mixed|dual|concurrent|overlapping)\b|\bcombined\b(?!\s+with)", re.IGNORECASE
)


def _is_merged(name: str) -> bool:
    return bool(_MERGED.search(name))


def _new_hypotheses(
    proposed: list[ProposedHypothesis], existing: list[Hypothesis]
) -> list[Hypothesis]:
    """Drop duplicates by name, assign IDs and leave status to the evaluation step."""
    known = {h.name.strip().lower() for h in existing}
    unique = []
    for item in proposed:
        key = item.name.strip().lower()
        if key and key not in known and not _is_merged(key):
            known.add(key)
            unique.append(item)

    ids = next_ids("h", [h.id for h in existing], len(unique))
    return [
        Hypothesis(
            id=hyp_id,
            name=item.name.strip(),
            is_obvious=item.is_obvious,
            status="alternative",
            reasoning="Not evaluated yet.",
        )
        for hyp_id, item in zip(ids, unique, strict=True)
    ]


def _ensure_one_obvious(hypotheses: list[Hypothesis]) -> list[Hypothesis]:
    """Exactly one hypothesis is the obvious one: the first flagged, or else the first."""
    flagged = [h for h in hypotheses if h.is_obvious]
    keep = flagged[0].id if flagged else (hypotheses[0].id if hypotheses else None)
    for h in hypotheses:
        h.is_obvious = h.id == keep
    return hypotheses


def generate_hypotheses(
    facts: list[Fact],
    previous: list[Hypothesis] | None,
    new_fact_ids: list[str] | None = None,
) -> list[Hypothesis]:
    """Return all hypotheses for the current revision.

    Without `previous`, the model proposes the obvious hypothesis plus alternatives.
    With `previous`, those hypotheses are kept with their IDs (never removed) and the
    model may only add new ones prompted by the facts in `new_fact_ids`.
    """
    if previous is None:
        result = complete_json(
            INITIAL_SYSTEM, f"## Facts\n{render_facts(facts)}", ProposedHypotheses
        )
        return _ensure_one_obvious(_new_hypotheses(result.hypotheses, []))

    hypotheses = [h.model_copy(deep=True) for h in previous]
    new_facts = [f for f in facts if f.id in set(new_fact_ids or [])]
    if not new_facts:
        return hypotheses

    user = (
        f"## All facts\n{render_facts(facts)}\n\n"
        f"## New facts in this revision\n{render_facts(new_facts)}\n\n"
        f"## Existing hypotheses\n{render_hypotheses(hypotheses)}"
    )
    result = complete_json(UPDATE_SYSTEM, user, ProposedHypotheses)
    for item in result.hypotheses:
        item.is_obvious = False
    return hypotheses + _new_hypotheses(result.hypotheses, hypotheses)


if __name__ == "__main__":
    # Manual check against the real model: uv run python -m app.engine.hypotheses case_001
    import json
    import sys

    from app.config import settings
    from app.engine.extract import extract_facts
    from app.models import Case

    case_id = sys.argv[1] if len(sys.argv) > 1 else "case_001"
    path = next(settings.cases_dir.glob(f"{case_id}*.json"))
    case = Case.model_validate(json.loads(path.read_text(encoding="utf-8"))).to_public()

    facts = extract_facts(case, answers=[], previous=None)
    print(f"{len(facts)} facts extracted\n")
    for h in generate_hypotheses(facts, previous=None):
        mark = "  <- obvious" if h.is_obvious else ""
        print(f"{h.id:>3}  {h.name}{mark}")