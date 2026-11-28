"""Step 1: turn the case and new answers into atomic facts with verified quotes.

Criterion: explainability. Every later conclusion points back to these facts.
"""

import logging
import re

from pydantic import BaseModel

from app.engine.ids import next_ids
from app.engine.render import render_case, render_facts
from app.llm.client import complete_json
from app.models import AnswerRequest, CasePublic, Fact, FactKind

logger = logging.getLogger(__name__)

CASE_SYSTEM = """You are a meticulous clinical documentation analyst.
Extract every clinically meaningful fact from the case as a list of atomic facts.

Rules:
- One fact = one statement. Split compound sentences.
- Do not diagnose, interpret or connect facts. Only record what is stated.
- Include facts that look irrelevant: every medication with its start date, every
  exposure, habit, prior diagnosis, normal lab result and negative finding (e.g. "no fever").
  Hidden causes often sit in details that seem unimportant.
- Keep dates and durations in the fact text.
- If two sections state the same thing, record it once, from the most specific source.
- kind: symptom (what the patient feels or shows), medication, lab, exposure
  (environment, work, travel, substances), history (past events, diagnoses, treatments
  and their effect), other.
- source: the section name exactly as written in the case headers, e.g.
  "record.medications", "record.notes" or "narrative".
- quote: copy the exact words from the source as a verbatim substring, at most 20 words.
  Use null if no short verbatim quote fits."""

ANSWER_SYSTEM = """You are a meticulous clinical documentation analyst.
New information was added to a case. Extract only the new atomic facts it contains.

Rules:
- One fact = one statement. Do not diagnose or interpret.
- Skip anything already covered by the existing facts.
- Negative answers are facts too (e.g. "Renovation finished in September, no ongoing dust").
- Extract facts only from what was said in the new information. The question is context
  only: never turn the question into a fact. If the answer does not address the question,
  do not record an answer to it.
- quote: required. Copy the exact words from the new information that state the fact,
  as a verbatim substring, at most 20 words."""


class ExtractedFact(BaseModel):
    """A fact as returned by the model, before an ID is assigned."""

    text: str
    kind: FactKind
    source: str
    quote: str | None = None


class ExtractedFacts(BaseModel):
    facts: list[ExtractedFact]


class ExtractedAnswerFact(BaseModel):
    """A fact from new information; its source is set by code, not by the model."""

    text: str
    kind: FactKind
    quote: str


class ExtractedAnswerFacts(BaseModel):
    facts: list[ExtractedAnswerFact]


_VALID_SOURCES = {
    "narrative",
    "record.conditions",
    "record.medications",
    "record.labs",
    "record.encounters",
    "record.notes",
}


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def _verified_quote(quote: str | None, source_text: str) -> str | None:
    """Keep the quote only if it really appears in the source; models invent quotes."""
    if quote and _normalize(quote) in _normalize(source_text):
        return " ".join(quote.split())
    return None


def _from_case(case: CasePublic) -> list[Fact]:
    case_text = render_case(case)
    result = complete_json(CASE_SYSTEM, case_text, ExtractedFacts)
    ids = next_ids("f", [], len(result.facts))
    return [
        Fact(
            id=fact_id,
            text=item.text,
            kind=item.kind,
            source=item.source if item.source in _VALID_SOURCES else "narrative",
            quote=_verified_quote(item.quote, case_text),
            added_in=0,
        )
        for fact_id, item in zip(ids, result.facts, strict=True)
    ]


def _from_answer(answer: AnswerRequest, known: list[Fact], revision: int) -> list[Fact]:
    asked = f'In reply to the question: "{answer.question}"\n' if answer.question else ""
    user = (
        f"## Existing facts\n{render_facts(known)}\n\n"
        f"## New information from the {answer.source}\n{asked}{answer.answer}"
    )
    result = complete_json(ANSWER_SYSTEM, user, ExtractedAnswerFacts)

    # A fact from an answer must be backed by the answer's own words. This drops facts
    # the model derived from the question instead of from what was actually said.
    grounded = []
    for item in result.facts:
        quote = _verified_quote(item.quote, answer.answer)
        if quote is None:
            logger.info("Dropped a fact not backed by the answer text: %r", item.text)
            continue
        grounded.append((item, quote))

    ids = next_ids("f", [f.id for f in known], len(grounded))
    return [
        Fact(
            id=fact_id,
            text=item.text,
            kind=item.kind,
            source=f"answer.{answer.source}",
            quote=quote,
            added_in=revision,
        )
        for fact_id, (item, quote) in zip(ids, grounded, strict=True)
    ]


def extract_facts(
    case: CasePublic,
    answers: list[AnswerRequest],
    previous: list[Fact] | None,
    previous_revision: int = 0,
) -> list[Fact]:
    """Return all facts for the current revision.

    Without `previous`, facts are extracted from the case and then from every answer.
    With `previous`, those facts are kept unchanged and only answers added after
    `previous_revision` are processed. Answer number N (1-based) creates revision N.
    """
    if previous is None:
        facts = _from_case(case)
        start = 0
    else:
        facts = list(previous)
        start = previous_revision

    for index in range(start, len(answers)):
        facts += _from_answer(answers[index], facts, revision=index + 1)
    return facts


if __name__ == "__main__":
    # Manual check against the real model: uv run python -m app.engine.extract case_001
    import json
    import sys

    from app.config import settings
    from app.models import Case

    case_id = sys.argv[1] if len(sys.argv) > 1 else "case_001"
    path = next(settings.cases_dir.glob(f"{case_id}*.json"))
    case = Case.model_validate(json.loads(path.read_text(encoding="utf-8"))).to_public()

    for fact in extract_facts(case, answers=[], previous=None):
        quote = f'  "{fact.quote}"' if fact.quote else ""
        print(f"{fact.id:>4} [{fact.kind:<10}] {fact.source:<20} {fact.text}{quote}")