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
    """Structured part of the case, as it would appear in a medical record."""

    conditions: list[str] = []  # Known diagnoses, e.g. "Hypertension"
    medications: list[str] = []  # Current medications, e.g. "Lisinopril 10 mg daily"
    labs: dict[str, str] = {}  # Lab results, e.g. {"CRP": "3 mg/L (normal)"}
    encounters: list[str] = []  # Previous visits, e.g. "2026-09: GP, diagnosed bronchitis"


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
    """A single piece of evidence extracted from the case."""

    id: str  # Stable identifier, e.g. "f1"
    text: str  # Normalized statement, e.g. "Worked with roof insulation in the 1980s"
    kind: FactKind
    source: str  # Where it came from: "narrative", "record.medications", "answer", ...
    quote: str | None = None  # Exact source wording, highlighted in the UI


class Hypothesis(BaseModel):
    """A candidate explanation for the patient's symptoms."""

    id: str  # Stable identifier, e.g. "h1"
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
    facts: list[Fact]
    hypotheses: list[Hypothesis]
    trail: list[Step]
    next_question: Question | None = None  # None when no further question helps
    conclusion: str


# ---------------------------------------------------------------------------
# API requests and responses
# ---------------------------------------------------------------------------


class AnswerRequest(BaseModel):
    """The patient's answer to the engine's follow-up question."""

    question: str
    answer: str


class BaselineResult(BaseModel):
    """What a single plain LLM prompt concludes, for side-by-side comparison."""

    case_id: str
    diagnosis: str
    explanation: str