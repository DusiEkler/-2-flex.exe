"""HTTP API. Interactive documentation is generated at `/docs`."""

import json
from functools import lru_cache

from fastapi import APIRouter, HTTPException

from app.config import settings
from app.mock import mock_analysis, mock_baseline
from app.models import (
    Analysis,
    AnswerRequest,
    BaselineResult,
    Case,
    CasePublic,
    CaseSummary,
)

router = APIRouter()

# Answers collected per case during a session (in memory, demo scope).
_answers: dict[str, list[AnswerRequest]] = {}


@lru_cache
def _load_cases() -> dict[str, Case]:
    cases = {}
    for path in sorted(settings.cases_dir.glob("*.json")):
        case = Case.model_validate(json.loads(path.read_text(encoding="utf-8")))
        cases[case.id] = case
    return cases


def _get_case(case_id: str) -> Case:
    case = _load_cases().get(case_id)
    if case is None:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found")
    return case


@router.get("/cases", response_model=list[CaseSummary])
def list_cases() -> list[CaseSummary]:
    """List all available cases."""
    return [CaseSummary(id=c.id, title=c.title) for c in _load_cases().values()]


@router.get("/cases/{case_id}", response_model=CasePublic)
def get_case(case_id: str) -> CasePublic:
    """Return a case without evaluation-only fields."""
    return _get_case(case_id).to_public()


@router.post("/cases/{case_id}/analyze", response_model=Analysis)
def analyze(case_id: str) -> Analysis:
    """Run the reasoning engine on a case from scratch."""
    _get_case(case_id)
    _answers[case_id] = []
    if settings.use_mock:
        return mock_analysis(answered=False)
    raise HTTPException(status_code=501, detail="Engine not implemented yet")


@router.post("/cases/{case_id}/answer", response_model=Analysis)
def answer(case_id: str, body: AnswerRequest) -> Analysis:
    """Add the patient's answer and re-run the analysis."""
    _get_case(case_id)
    _answers.setdefault(case_id, []).append(body)
    if settings.use_mock:
        return mock_analysis(answered=True)
    raise HTTPException(status_code=501, detail="Engine not implemented yet")


@router.post("/cases/{case_id}/baseline", response_model=BaselineResult)
def baseline(case_id: str) -> BaselineResult:
    """What a single plain LLM prompt concludes, for comparison."""
    _get_case(case_id)
    if settings.use_mock:
        return mock_baseline(case_id)
    raise HTTPException(status_code=501, detail="Baseline not implemented yet")