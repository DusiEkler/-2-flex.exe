"""Baseline: what a single plain prompt concludes from the same case.

Used for the side-by-side comparison in the UI and in the benchmark. It gets the
same case text and the same model as the engine, just without the pipeline.
"""

from pydantic import BaseModel

from app.engine.render import render_case
from app.llm.client import complete_json
from app.models import BaselineResult, CasePublic

SYSTEM = """You are a general practitioner. Read the case and give the single most
likely diagnosis and a short explanation of at most two sentences."""


class _Diagnosis(BaseModel):
    diagnosis: str
    explanation: str


def run_baseline(case: CasePublic) -> BaselineResult:
    result = complete_json(SYSTEM, render_case(case), _Diagnosis)
    return BaselineResult(
        case_id=case.id, diagnosis=result.diagnosis, explanation=result.explanation
    )