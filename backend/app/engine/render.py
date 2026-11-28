"""Plain-text rendering of cases and facts for prompts."""

from app.models import CasePublic, Fact, Hypothesis


def _section(title: str, lines: list[str]) -> str:
    body = "\n".join(f"- {line}" for line in lines) if lines else "- (none)"
    return f"## {title}\n{body}"


def render_case(case: CasePublic) -> str:
    """The whole case as labelled sections; section names match `Fact.source` values."""
    record = case.record
    labs = [f"{name}: {value}" for name, value in record.labs.items()]
    return "\n\n".join(
        [
            f"# Patient: {case.patient.age}-year-old {case.patient.sex}",
            _section("record.conditions", record.conditions),
            _section("record.medications", record.medications),
            _section("record.labs", labs),
            _section("record.encounters", record.encounters),
            _section("record.notes", record.notes),
            f"## narrative (the patient's own words)\n{case.narrative}",
        ]
    )


def render_facts(facts: list[Fact]) -> str:
    return "\n".join(f"- {f.id} [{f.kind}, {f.source}] {f.text}" for f in facts) or "- (none)"


def render_hypotheses(hypotheses: list[Hypothesis]) -> str:
    lines = []
    for h in hypotheses:
        tag = " (first intuitive guess)" if h.is_obvious else ""
        lines.append(f"- {h.id}: {h.name}{tag}, status={h.status}")
    return "\n".join(lines) or "- (none)"