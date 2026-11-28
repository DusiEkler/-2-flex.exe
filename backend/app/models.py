"""Data contract shared by the backend and the frontend.

Every structure the UI renders is defined here. The frontend mirrors these
types in `frontend/src/types.ts`; keep both files in sync.
"""

from typing import Literal

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Case input
# ---------------------------------------------------------------------------


class PatientInfo(BaseModel):
    """Basic demographics of the patient."""

    age: int
    sex: Literal["male", "female", "other"]


class MedicalRecord(BaseModel):
    """Structured part of the case, as it would appear in a medical record.

    Dates follow one format: "(started YYYY-MM-DD)" for medications,
    "(..., YYYY-MM-DD)" at the end of lab values and "YYYY-MM-DD: " at the
    start of encounters and notes.
    """

    conditions: list[str] = []  # Known diagnoses, e.g. "Hypertension"
    medications: list[str] = []  # e.g. "Lisinopril 10 mg daily (started 2026-09-02)"
    labs: dict[str, str] = {}  # e.g. {"CRP": "3 mg/L (normal, 2026-10-01)"}
    encounters: list[str] = []  # e.g. "2026-09-15: GP visit, routine BP check"
    notes: list[str] = []  # Clinical notes, e.g. "2026-10-01: Dry cough 3 weeks, ..."


class CasePublic(BaseModel):
    """Everything about a case that the reasoning engine and the UI may see."""

    id: str
    title: str  # Short label for the case list, e.g. "Persistent dry cough"
    patient: PatientInfo
    record: MedicalRecord
    narrative: str  # What the patient said in their own words


class Case(CasePublic):
    """Full case as stored on disk, including evaluation-only fields.

    Never pass a `Case` to the reasoning engine or return it from the API.
    Use `to_public()` to strip the evaluation-only fields.
    """

    # How the simulated patient answers follow-up questions (benchmark only).
    hidden_answers: dict[str, str] = {}
    # The real hidden cause, used only to score the benchmark.
    ground_truth: str | None = None
    # Other acceptable names for the hidden cause, given to the benchmark judge.
    ground_truth_aliases: list[str] = []
    # Keys in `hidden_answers` that hold a deciding fact (benchmark only).
    deciding_answer_keys: list[str] = []

    def to_public(self) -> CasePublic:
        return CasePublic.model_validate(self.model_dump(include=set(CasePublic.model_fields)))


class CaseSummary(BaseModel):
    """Lightweight entry for the case list."""

    id: str
    title: str


# ---------------------------------------------------------------------------
# Reasoning output
# ---------------------------------------------------------------------------

FactKind = Literal["symptom", "medication", "lab", "exposure", "history", "other"]
HypothesisStatus = Literal["leading", "alternative", "rejected"]


class Fact(BaseModel):
    """A single piece of evidence extracted from the case.

    IDs are assigned by code, not by the model, and stay stable across revisions.
    """

    id: str  # e.g. "f1"
    text: str  # Normalized statement, e.g. "Worked with roof insulation in the 1980s"
    kind: FactKind
    # Where it came from: "narrative", "record.conditions", "record.medications",
    # "record.labs", "record.encounters", "record.notes", "answer.patient", "answer.doctor"
    source: str
    quote: str | None = None  # Exact source wording, highlighted in the UI
    added_in: int = 0  # Revision in which the fact first appeared (0 = initial analysis)


class Hypothesis(BaseModel):
    """A candidate explanation for the patient's symptoms.

    IDs are assigned by code and stay stable across revisions. Hypotheses are
    never removed; they only change status.
    """

    id: str  # e.g. "h1"
    name: str  # e.g. "Acute bronchitis"
    is_obvious: bool  # True for the first, intuitive explanation
    explains: list[str] = []  # IDs of facts this hypothesis accounts for
    contradicts: list[str] = []  # IDs of facts that argue against it
    status: HypothesisStatus
    reasoning: str  # Why it has this status


class Step(BaseModel):
    """One step of the reasoning trail shown to the user."""

    order: int
    text: str  # e.g. "Bronchitis does not explain six months without fever"
    fact_ids: list[str] = []  # Facts this step relies on
    hypothesis_ids: list[str] = []  # Hypotheses this step affects


class Question(BaseModel):
    """The follow-up question that best separates the top hypotheses."""

    text: str  # e.g. "Did you work with building materials before 1990?"
    distinguishes: list[str] = Field(min_length=2, max_length=2)  # Two hypothesis IDs


class Analysis(BaseModel):
    """Complete result of one reasoning run."""

    case_id: str
    revision: int  # 0 = initial analysis, +1 after each added answer or piece of information
    facts: list[Fact]
    hypotheses: list[Hypothesis]
    trail: list[Step]
    next_question: Question | None = None  # None when no further question helps
    conclusion: str


# ---------------------------------------------------------------------------
# API requests and responses
# ---------------------------------------------------------------------------


class AnswerRequest(BaseModel):
    """New information for the case: an answer to the engine's question or a free addition."""

    question: str | None = None  # None = information the engine did not ask for
    answer: str
    source: Literal["patient", "doctor"] = "patient"


class CustomCaseRequest(BaseModel):
    """A case typed in live, e.g. by a judge. It has no ground truth."""

    title: str = "Custom case"
    age: int
    sex: Literal["male", "female", "other"]
    description: str  # Free text; stored as the case narrative, the record stays empty


class BaselineResult(BaseModel):
    """What a single plain LLM prompt concludes, for side-by-side comparison."""

    case_id: str
    diagnosis: str
    explanation: str