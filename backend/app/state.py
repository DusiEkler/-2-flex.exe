"""In-memory server state: custom cases and one session per case.

Everything here lives only as long as the process. That is enough for a demo;
a restart simply starts every case from scratch.
"""

from dataclasses import dataclass, field

from app.models import Analysis, AnswerRequest, Case


@dataclass
class Session:
    """Answers collected for a case and the latest analysis built from them."""

    answers: list[AnswerRequest] = field(default_factory=list)
    analysis: Analysis | None = None  # Needed to keep fact and hypothesis IDs stable


_sessions: dict[str, Session] = {}
_custom_cases: dict[str, Case] = {}


def get_session(case_id: str) -> Session:
    return _sessions.setdefault(case_id, Session())


def reset_session(case_id: str) -> Session:
    _sessions[case_id] = Session()
    return _sessions[case_id]


def add_custom_case(case: Case) -> None:
    _custom_cases[case.id] = case


def custom_cases() -> dict[str, Case]:
    return dict(_custom_cases)


def next_custom_case_id() -> str:
    return f"custom_{len(_custom_cases) + 1:03d}"