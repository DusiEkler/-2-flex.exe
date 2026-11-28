"""Validate case files against the data contract and the case-writing rules.

Run from `backend/`:  uv run python -m bench.validate_cases [case_id ...]
Exit code 1 if any case has an error. Warnings do not fail, but must be reviewed.
"""

import json
import re
import sys
from datetime import date
from pathlib import Path

from pydantic import ValidationError

from app.config import settings
from app.models import Case

# Minimum size of a realistic record (agreed before writing cases, not tuned afterwards).
MIN_CONDITIONS = 4
MIN_MEDICATIONS = 5
MIN_LABS = 6
MIN_ENCOUNTERS = 8
MIN_NOTES = 3
MIN_NARRATIVE_WORDS = 60
MIN_HIDDEN_ANSWERS = 3
MIN_ALIASES = 2
MIN_SPAN_DAYS = 540  # about 18 months of history

DATE = r"\d{4}-\d{2}-\d{2}"
MED_RE = re.compile(rf"\(started {DATE}(, stopped {DATE})?\)")
LAB_RE = re.compile(rf", {DATE}\)$")
DATED_LINE_RE = re.compile(rf"^({DATE}): ")
# Generic words that say nothing about the hidden cause on their own.
STOPWORDS = {
    "induced",
    "related",
    "chronic",
    "acute",
    "syndrome",
    "disease",
    "caused",
    "from",
    "cough",
    "pain",
    "fever",
    "headache",
    "fatigue",
    "nausea",
    "infection",
}


def _dates(lines: list[str]) -> list[date]:
    found = []
    for line in lines:
        match = DATED_LINE_RE.match(line)
        if match:
            found.append(date.fromisoformat(match.group(1)))
    return found


def check_case(path: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    try:
        case = Case.model_validate(json.loads(path.read_text(encoding="utf-8")))
    except (json.JSONDecodeError, ValidationError) as err:
        return [f"Does not match the data contract: {err}"], []

    r = case.record
    if not path.name.startswith(case.id + "_"):
        errors.append(f"File name must start with '{case.id}_'.")

    # Size of the record.
    sizes = {
        "record.conditions": (len(r.conditions), MIN_CONDITIONS),
        "record.medications": (len(r.medications), MIN_MEDICATIONS),
        "record.labs": (len(r.labs), MIN_LABS),
        "record.encounters": (len(r.encounters), MIN_ENCOUNTERS),
        "record.notes": (len(r.notes), MIN_NOTES),
        "hidden_answers": (len(case.hidden_answers), MIN_HIDDEN_ANSWERS),
        "ground_truth_aliases": (len(case.ground_truth_aliases), MIN_ALIASES),
    }
    for field, (actual, minimum) in sizes.items():
        if actual < minimum:
            errors.append(f"{field}: {actual} entries, at least {minimum} required.")
    words = len(case.narrative.split())
    if words < MIN_NARRATIVE_WORDS:
        errors.append(f"narrative: {words} words, at least {MIN_NARRATIVE_WORDS} required.")
    if not case.ground_truth:
        errors.append("ground_truth is empty.")
    if not case.deciding_answer_keys:
        errors.append("deciding_answer_keys is empty.")
    for key in case.deciding_answer_keys:
        if key not in case.hidden_answers:
            errors.append(f"deciding_answer_keys: '{key}' is not a key of hidden_answers.")

    # Date formats.
    for med in r.medications:
        if not MED_RE.search(med):
            errors.append(f"Medication without '(started YYYY-MM-DD)': {med!r}")
    for name, value in r.labs.items():
        if not LAB_RE.search(value):
            errors.append(f"Lab value must end with ', YYYY-MM-DD)': {name}: {value!r}")
    for field, lines in (("encounters", r.encounters), ("notes", r.notes)):
        for line in lines:
            if not DATED_LINE_RE.match(line):
                errors.append(f"{field} line must start with 'YYYY-MM-DD: ': {line[:50]!r}")

    dates = _dates(r.encounters + r.notes)
    if dates and (max(dates) - min(dates)).days < MIN_SPAN_DAYS:
        errors.append(
            f"Encounters and notes span {(max(dates) - min(dates)).days} days, "
            f"at least {MIN_SPAN_DAYS} required."
        )

    # Leaks: the hidden cause must not be named in anything the engine sees.
    public_text = " ".join(
        [case.title, case.narrative, *r.conditions, *r.encounters, *r.notes, *r.labs.values()]
    ).lower()
    for phrase in [case.ground_truth or "", *case.ground_truth_aliases]:
        if phrase and phrase.lower() in public_text:
            errors.append(f"LEAK: the answer {phrase!r} appears in public fields.")
    talk = f"{case.narrative} {' '.join(r.notes)}".lower()
    tokens = set(re.findall(r"[a-z][a-z\-]{4,}", (case.ground_truth or "").lower())) - STOPWORDS
    for token in sorted(tokens):
        if token in talk:
            warnings.append(
                f"'{token}' from ground_truth appears in the narrative or notes. Fine if it is "
                "a routine mention (e.g. a medication list), a leak if it links it to the symptoms."
            )
    return errors, warnings


def main() -> int:
    wanted = set(sys.argv[1:])
    paths = sorted(settings.cases_dir.glob("case_*.json"))
    if wanted:
        paths = [p for p in paths if p.name.split("_")[0] + "_" + p.name.split("_")[1] in wanted]
    if not paths:
        print("No case files found.")
        return 1

    failed = 0
    for path in paths:
        errors, warnings = check_case(path)
        status = "FAIL" if errors else "OK"
        print(f"[{status}] {path.name}")
        for e in errors:
            print(f"   error:   {e}")
        for w in warnings:
            print(f"   warning: {w}")
        failed += bool(errors)
    print(f"\n{len(paths) - failed}/{len(paths)} cases valid.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())