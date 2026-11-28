"""Offline tests for the engine fixes; the model is replaced by fixed replies."""

from app.engine import extract, hypotheses
from app.models import AnswerRequest, Fact


def _fact(fact_id: str) -> Fact:
    return Fact(id=fact_id, text="Known fact", kind="symptom", source="narrative")


def test_answer_fact_derived_from_question_is_dropped(monkeypatch):
    """A fact that only restates the question has no quote in the answer and is dropped."""
    reply = extract.ExtractedAnswerFacts(
        facts=[
            extract.ExtractedAnswerFact(
                text="Husband has morning headaches too",
                kind="exposure",
                quote="my husband has been getting headaches in the mornings too",
            ),
            extract.ExtractedAnswerFact(
                text="Headaches get better away from the house",
                kind="symptom",
                quote="better when you are away from the house",
            ),
        ]
    )
    monkeypatch.setattr(extract, "complete_json", lambda *args: reply)
    answer = AnswerRequest(
        question="Do your headaches get better when you are away from the house?",
        answer="Actually yes, my husband has been getting headaches in the mornings too.",
    )

    facts = extract._from_answer(answer, [_fact("f1")], revision=1)

    assert [f.text for f in facts] == ["Husband has morning headaches too"]
    assert facts[0].id == "f2"
    assert facts[0].source == "answer.patient"
    assert facts[0].added_in == 1


def test_merged_hypotheses_are_dropped():
    proposed = [
        hypotheses.ProposedHypothesis(name="Viral illness", is_obvious=True),
        hypotheses.ProposedHypothesis(name="Combined atropine and pseudoephedrine toxidrome"),
        hypotheses.ProposedHypothesis(
            name="Additive anticholinergic and sympathomimetic toxicity from atropine plus pseudoephedrine"
        ),
        hypotheses.ProposedHypothesis(name="Atropine eye drop toxicity"),
        hypotheses.ProposedHypothesis(name="Serotonin syndrome from sertraline and tramadol"),
        hypotheses.ProposedHypothesis(name="Serotonin syndrome from sertraline combined with tramadol"),
    ]

    names = [h.name for h in hypotheses._new_hypotheses(proposed, [])]

    assert names == [
        "Viral illness",
        "Atropine eye drop toxicity",
        "Serotonin syndrome from sertraline and tramadol",
        "Serotonin syndrome from sertraline combined with tramadol",
    ]
