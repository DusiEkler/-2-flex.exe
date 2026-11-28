"""Hard-coded analyses for `case_001`, used while the real engine is in progress.

They let the frontend build the full UI, including the graph animation between
revisions, against realistic data. Enabled with `USE_MOCK=true`.
"""

from app.models import Analysis, BaselineResult, Fact, Hypothesis, Question, Step

_FACTS = [
    Fact(id="f1", text="Dry cough for about seven weeks", kind="symptom",
         source="narrative", quote="I've had this dry, tickly cough for about seven weeks now"),
    Fact(id="f2", text="No fever", kind="symptom", source="narrative", quote="No fever"),
    Fact(id="f3", text="Normal CRP and white blood cell count", kind="lab",
         source="record.labs"),
    Fact(id="f4", text="Started lisinopril (ACE inhibitor) on 2026-09-02", kind="medication",
         source="record.medications"),
    Fact(id="f5", text="No improvement after a full course of antibiotics", kind="history",
         source="record.notes", quote="Cough persists despite completed antibiotic course"),
    Fact(id="f6", text="Bathroom renovation with dust in September", kind="exposure",
         source="narrative", quote="We redid our bathroom in September, there was dust everywhere"),
    Fact(id="f7", text="Initial diagnosis: acute bronchitis", kind="history",
         source="record.notes", quote="Dx: acute bronchitis"),
]

_REVISION_0 = Analysis(
    case_id="case_001",
    revision=0,
    facts=_FACTS,
    hypotheses=[
        Hypothesis(id="h1", name="Acute bronchitis", is_obvious=True,
                   explains=["f1", "f7"], contradicts=["f2", "f3", "f5"], status="rejected",
                   reasoning="Seven weeks without fever, normal inflammatory markers and no "
                             "response to antibiotics do not fit an infection."),
        Hypothesis(id="h2", name="Irritation from renovation dust", is_obvious=False,
                   explains=["f1", "f6"], contradicts=[], status="alternative",
                   reasoning="Matches the timing, but only if exposure is still ongoing."),
        Hypothesis(id="h3", name="ACE inhibitor induced cough", is_obvious=False,
                   explains=["f1", "f2", "f3", "f4", "f5"], contradicts=[], status="leading",
                   reasoning="Dry cough is a well-known side effect of ACE inhibitors and "
                             "explains every finding, including the lack of response to "
                             "antibiotics."),
    ],
    trail=[
        Step(order=1, text="The GP's first explanation was acute bronchitis.",
             fact_ids=["f7"], hypothesis_ids=["h1"]),
        Step(order=2, text="Bronchitis does not explain seven weeks without fever and normal "
                           "inflammatory markers.", fact_ids=["f2", "f3"], hypothesis_ids=["h1"]),
        Step(order=3, text="A full course of antibiotics had no effect, which further argues "
                           "against an infection.", fact_ids=["f5"], hypothesis_ids=["h1"]),
        Step(order=4, text="The record shows an ACE inhibitor started shortly before the "
                           "cough began.", fact_ids=["f4", "f1"], hypothesis_ids=["h3"]),
        Step(order=5, text="Renovation dust is the patient's own explanation and remains "
                           "a plausible alternative.", fact_ids=["f6"], hypothesis_ids=["h2"]),
    ],
    next_question=Question(
        text="Did the cough start after you began taking the new blood pressure tablets, "
             "and is the renovation finished?",
        distinguishes=["h3", "h2"],
    ),
    conclusion="Leading hypothesis: ACE inhibitor induced cough. One question can rule out "
               "renovation dust.",
)

# Revision 1: the patient answered. One new fact appears, one hypothesis changes status.
_REVISION_1 = _REVISION_0.model_copy(deep=True)
_REVISION_1.revision = 1
_REVISION_1.facts.append(
    Fact(id="f8", text="Cough began 2-3 weeks after starting lisinopril; renovation ended "
                       "in September", kind="history", source="answer.patient",
         quote="the cough started maybe two or three weeks after I began the new blood "
               "pressure tablets", added_in=1),
)
_REVISION_1.hypotheses[1].status = "rejected"
_REVISION_1.hypotheses[1].contradicts = ["f8"]
_REVISION_1.hypotheses[1].reasoning = "The exposure ended weeks ago, but the cough persists."
_REVISION_1.hypotheses[2].explains.append("f8")
_REVISION_1.trail.append(
    Step(order=6, text="The patient confirmed the timing: the cough followed the new "
                       "medication, and the dust exposure has ended.",
         fact_ids=["f8"], hypothesis_ids=["h2", "h3"]),
)
_REVISION_1.next_question = None
_REVISION_1.conclusion = ("Hidden cause: ACE inhibitor induced cough (lisinopril). Suggest "
                          "the doctor reviews the antihypertensive medication.")


def mock_analysis(case_id: str, revision: int) -> Analysis:
    """Revision 0 before any answer; the revision-1 content for every later revision."""
    analysis = (_REVISION_0 if revision == 0 else _REVISION_1).model_copy(deep=True)
    analysis.case_id = case_id
    analysis.revision = revision
    return analysis


def mock_baseline(case_id: str) -> BaselineResult:
    return BaselineResult(
        case_id=case_id,
        diagnosis="Post-viral cough or bronchitis",
        explanation="A persistent dry cough after a respiratory infection is common and "
                    "usually resolves on its own.",
    )