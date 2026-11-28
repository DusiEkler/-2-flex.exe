"""Hard-coded analyses for `case_001`, used while the real engine is in progress.

They let the frontend build the full UI against realistic data. Enabled with
`USE_MOCK=true`.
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
    Fact(id="f5", text="No improvement on antibiotics", kind="history",
         source="narrative", quote="The antibiotics did nothing"),
    Fact(id="f6", text="Bathroom renovation with dust in September", kind="exposure",
         source="narrative", quote="We redid our bathroom in September, there was dust everywhere"),
]

_INITIAL = Analysis(
    case_id="case_001",
    facts=_FACTS,
    hypotheses=[
        Hypothesis(id="h1", name="Acute bronchitis", is_obvious=True,
                   explains=["f1"], contradicts=["f2", "f3", "f5"], status="rejected",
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
        Step(order=1, text="The first explanation was acute bronchitis.", hypothesis_ids=["h1"]),
        Step(order=2, text="Bronchitis does not explain seven weeks without fever and normal "
                           "inflammatory markers.", fact_ids=["f2", "f3"], hypothesis_ids=["h1"]),
        Step(order=3, text="Antibiotics had no effect, which further argues against an "
                           "infection.", fact_ids=["f5"], hypothesis_ids=["h1"]),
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

_AFTER_ANSWER = _INITIAL.model_copy(deep=True)
_AFTER_ANSWER.facts.append(
    Fact(id="f7", text="Cough began 2-3 weeks after starting lisinopril; renovation ended "
                       "in September", kind="history", source="answer",
         quote="the cough started maybe two or three weeks after I began the new blood "
               "pressure tablets"),
)
_AFTER_ANSWER.hypotheses[1].status = "rejected"
_AFTER_ANSWER.hypotheses[1].contradicts = ["f7"]
_AFTER_ANSWER.hypotheses[1].reasoning = "The exposure ended weeks ago, but the cough persists."
_AFTER_ANSWER.hypotheses[2].explains.append("f7")
_AFTER_ANSWER.trail.append(
    Step(order=6, text="The patient confirmed the timing: the cough followed the new "
                       "medication, and the dust exposure has ended.",
         fact_ids=["f7"], hypothesis_ids=["h2", "h3"]),
)
_AFTER_ANSWER.next_question = None
_AFTER_ANSWER.conclusion = ("Hidden cause: ACE inhibitor induced cough (lisinopril). Suggest "
                            "the doctor reviews the antihypertensive medication.")


def mock_analysis(answered: bool) -> Analysis:
    return (_AFTER_ANSWER if answered else _INITIAL).model_copy(deep=True)


def mock_baseline(case_id: str) -> BaselineResult:
    return BaselineResult(
        case_id=case_id,
        diagnosis="Post-viral cough or bronchitis",
        explanation="A persistent dry cough after a respiratory infection is common and "
                    "usually resolves on its own.",
    )