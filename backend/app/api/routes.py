"""HTTP API. Interactive documentation is generated at `/docs`."""

import json
from functools import lru_cache

from fastapi import APIRouter, HTTPException

from app import state
from app.config import settings
from app.engine.baseline import run_baseline
from app.engine.pipeline import run_pipeline
from app.llm.client import LLMError
from app.mock import mock_analysis, mock_baseline
from app.models import (
    Analysis,
    AnswerRequest,
    BaselineResult,
    Case,
    CasePublic,
    CaseSummary,
    CustomCaseRequest,
    MedicalRecord,
    PatientInfo,
)

router = APIRouter()


@lru_cache
def _file_cases() -> dict[str, Case]:
    cases = {}
    for path in sorted(settings.cases_dir.glob("*.json")):
        case = Case.model_validate(json.loads(path.read_text(encoding="utf-8")))
        cases[case.id] = case
    return cases


def _all_cases() -> dict[str, Case]:
    return {**_file_cases(), **state.custom_cases()}


def _get_case(case_id: str) -> Case:
    case = _all_cases().get(case_id)
    if case is None:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found")
    return case


@router.get("/cases", response_model=list[CaseSummary])
def list_cases() -> list[CaseSummary]:
    """List all cases: prepared ones from disk and custom ones created in this session."""
    return [CaseSummary(id=c.id, title=c.title) for c in _all_cases().values()]


@router.post("/cases/custom", response_model=CasePublic)
def create_custom_case(body: CustomCaseRequest) -> CasePublic:
    """Create a case from a free-text description, e.g. typed in by a judge."""
    case = Case(
        id=state.next_custom_case_id(),
        title=body.title,
        patient=PatientInfo(age=body.age, sex=body.sex),
        record=MedicalRecord(),
        narrative=body.description,
    )
    state.add_custom_case(case)
    return case.to_public()


@router.get("/cases/{case_id}", response_model=CasePublic)
def get_case(case_id: str) -> CasePublic:
    """Return a case without evaluation-only fields."""
    return _get_case(case_id).to_public()


def _model_failed(err: LLMError) -> HTTPException:
    return HTTPException(status_code=502, detail=f"The language model failed: {err}")


@router.post("/cases/{case_id}/analyze", response_model=Analysis)
def analyze(case_id: str) -> Analysis:
    """Run the reasoning engine from scratch (revision 0) and drop previous answers."""
    case = _get_case(case_id).to_public()
    session = state.reset_session(case_id)
    if settings.use_mock:
        session.analysis = mock_analysis(case_id, revision=0)
        return session.analysis
    try:
        session.analysis = run_pipeline(case, answers=[], previous=None)
    except LLMError as err:
        raise _model_failed(err) from err
    return session.analysis


@router.post("/cases/{case_id}/answer", response_model=Analysis)
def answer(case_id: str, body: AnswerRequest) -> Analysis:
    """Add an answer or a free piece of information and re-run the analysis (revision + 1)."""
    case = _get_case(case_id).to_public()
    session = state.get_session(case_id)
    if session.analysis is None:
        raise HTTPException(status_code=409, detail="Run /analyze before adding answers")
    if settings.use_mock:
        session.answers.append(body)
        session.analysis = mock_analysis(case_id, revision=len(session.answers))
        return session.analysis
    try:
        session.analysis = run_pipeline(
            case, answers=[*session.answers, body], previous=session.analysis
        )
    except LLMError as err:
        raise _model_failed(err) from err
    # Store the answer only after a successful run, so a failure can simply be retried.
    session.answers.append(body)
    return session.analysis


@router.post("/cases/{case_id}/baseline", response_model=BaselineResult)
def baseline(case_id: str) -> BaselineResult:
    """What a single plain LLM prompt concludes, for comparison."""
    case = _get_case(case_id).to_public()
    if settings.use_mock:
        return mock_baseline(case_id)
    try:
        return run_baseline(case)
    except LLMError as err:
        raise _model_failed(err) from err