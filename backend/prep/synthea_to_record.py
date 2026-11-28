"""Convert one Synthea FHIR bundle into `PatientInfo` + `MedicalRecord` JSON.

Run from `backend/`:
    uv run python -m prep.synthea_to_record 65c4ede4
    uv run python -m prep.synthea_to_record 65c4ede4 --years 3

Writes `data/records/<short_id>.json`. Notes stay empty: they are added per case
by `generate_notes.py`, together with the hidden cause.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path

from app.models import MedicalRecord, PatientInfo

from .fhir_utils import (
    RAW_DIR,
    REFERENCE_DATE,
    REPO_ROOT,
    age_on,
    clean_name,
    concept_text,
    index_by_url,
    is_lab,
    is_social,
    load_bundle,
    medication_name,
    resources,
    status_code,
    to_date,
)

RECORDS_DIR = REPO_ROOT / "data" / "records"

_STAGE = re.compile(r"^(.*?)\s+stage\s+(\d+)", re.IGNORECASE)

_BRACKETS = re.compile(r"\s*\[[^\]]*\]")

# Short lab names for the record and the UI. Unknown tests fall back to the
# LOINC name without the bracketed parts.
LAB_NAMES = {
    "Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma": "ALT",
    "Albumin [Mass/volume] in Serum or Plasma": "Albumin",
    "Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma": "Alkaline phosphatase",
    "Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma": "AST",
    "Bilirubin.total [Mass/volume] in Serum or Plasma": "Total bilirubin",
    "Calcium [Mass/volume] in Blood": "Calcium",
    "Carbon dioxide, total [Moles/volume] in Blood": "Bicarbonate (total CO2)",
    "Chloride [Moles/volume] in Blood": "Chloride",
    "Cholesterol [Mass/volume] in Serum or Plasma": "Total cholesterol",
    "Cholesterol in HDL [Mass/volume] in Serum or Plasma": "HDL cholesterol",
    "Cholesterol in LDL [Mass/volume] in Serum or Plasma by Direct assay": "LDL cholesterol",
    "Creatinine [Mass/volume] in Blood": "Creatinine",
    "Erythrocyte [DistWidth] in Blood by Automated count": "RDW",
    "Erythrocytes [#/volume] in Blood by Automated count": "RBC",
    "Globulin [Mass/volume] in Serum by calculation": "Globulin",
    "Glomerular filtration rate [Volume Rate/Area] in Serum or Plasma by Creatinine-based formula (MDRD)/1.73 sq M": "eGFR",
    "Glucose [Mass/volume] in Blood": "Glucose",
    "Hematocrit [Volume Fraction] of Blood by Automated count": "Hematocrit",
    "Hemoglobin A1c/Hemoglobin.total in Blood": "HbA1c",
    "Hemoglobin [Mass/volume] in Blood": "Hemoglobin",
    "Leukocytes [#/volume] in Blood by Automated count": "WBC",
    "MCH [Entitic mass] by Automated count": "MCH",
    "MCHC [Entitic Mass/volume] in Red Blood Cells by Automated count": "MCHC",
    "MCV [Entitic mean volume] in Red Blood Cells by Automated count": "MCV",
    "Microalbumin/Creatinine [Mass Ratio] in Urine": "Urine albumin/creatinine ratio",
    "Platelet [Entitic mean volume] in Blood by Automated count": "MPV",
    "Platelet distribution width [Entitic volume] in Blood by Automated count": "PDW",
    "Platelets [#/volume] in Blood by Automated count": "Platelets",
    "Potassium [Moles/volume] in Blood": "Potassium",
    "Protein [Mass/volume] in Serum or Plasma": "Total protein",
    "Sodium [Moles/volume] in Blood": "Sodium",
    "Triglyceride [Mass/volume] in Serum or Plasma": "Triglycerides",
    "Urea nitrogen [Mass/volume] in Blood": "BUN",
}


def _lab_name(loinc_name: str) -> str:
    return LAB_NAMES.get(loinc_name) or _BRACKETS.sub("", loinc_name).strip()

def _dedupe_conditions(names: set[str]) -> list[str]:
    """Keep only the highest stage of staged conditions; drop prediabetes next to diabetes.

    Synthea does not close the previous stage when a disease progresses, so
    "CKD stage 1" and "CKD stage 2" can both be active.
    """
    staged: dict[str, tuple[int, str]] = {}
    result: list[str] = []
    for name in names:
        m = _STAGE.match(name)
        if not m:
            result.append(name)
            continue
        base, stage = m.group(1).lower(), int(m.group(2))
        if base not in staged or stage > staged[base][0]:
            staged[base] = (stage, name)
    result += [name for _, name in staged.values()]
    if any("diabetes mellitus" in n.lower() for n in result):
        result = [n for n in result if n.lower() != "prediabetes"]
    return sorted(result)


def _conditions(bundle: dict) -> list[str]:
    names = {
        clean_name(concept_text(c.get("code")))
        for c in resources(bundle, "Condition")
        if status_code(c, "clinicalStatus") == "active"
    }
    return _dedupe_conditions({n for n in names if n and not is_social(n)})


def _medications(bundle: dict) -> list[str]:
    """Active medications with the date of the first prescription.

    Synthea renews a prescription at many encounters, so the start date is the
    earliest `authoredOn` for that medication name.
    """
    by_url = index_by_url(bundle)
    starts: dict[str, date] = {}
    active: set[str] = set()
    for req in resources(bundle, "MedicationRequest"):
        name = medication_name(req, by_url)
        if not name:
            continue
        authored = to_date(req.get("authoredOn"))
        if authored and (name not in starts or authored < starts[name]):
            starts[name] = authored
        if req.get("status") == "active":
            active.add(name)
    return [f"{n} (started {starts[n].isoformat()})" if n in starts else n for n in sorted(active)]


def _lab_value(obs: dict) -> str | None:
    if "valueQuantity" in obs:
        q = obs["valueQuantity"]
        value = q.get("value")
        if value is None:
            return None
        text = f"{round(value, 1):g}" if isinstance(value, float) else str(value)
        return f"{text} {q.get('unit', '')}".strip()
    if "valueCodeableConcept" in obs:
        return concept_text(obs["valueCodeableConcept"]) or None
    return obs.get("valueString")


def _labs(bundle: dict, since: date) -> dict[str, str]:
    """Latest value of each lab test within the window: "value unit (YYYY-MM-DD)"."""
    latest: dict[str, tuple[date, str]] = {}
    for obs in resources(bundle, "Observation"):
        if not is_lab(obs):
            continue
        when = to_date(obs.get("effectiveDateTime"))
        value = _lab_value(obs)
        name = _lab_name(clean_name(concept_text(obs.get("code"))))
        if not when or when < since or not value or not name:
            continue
        if name not in latest or when >= latest[name][0]:
            latest[name] = (when, value)
    return {name: f"{value} ({when.isoformat()})" for name, (when, value) in sorted(latest.items())}


def _encounters(bundle: dict, since: date) -> list[str]:
    """Encounters within the window, oldest first: "YYYY-MM-DD: type, reason"."""
    lines: set[tuple[date, str]] = set()
    for enc in resources(bundle, "Encounter"):
        when = to_date((enc.get("period") or {}).get("start"))
        if not when or when < since:
            continue
        kind = clean_name(concept_text((enc.get("type") or [{}])[0]))
        reasons = [clean_name(concept_text(r)) for r in enc.get("reasonCode", [])]
        reasons = [r for r in reasons if r and not is_social(r)]
        text = kind + (f", reason: {', '.join(reasons)}" if reasons else "")
        lines.add((when, text))
    return [f"{when.isoformat()}: {text}" for when, text in sorted(lines)]


def convert(path: Path, years: int) -> dict:
    bundle = load_bundle(path)
    patient = resources(bundle, "Patient")[0]
    since = REFERENCE_DATE.replace(year=REFERENCE_DATE.year - years)

    info = PatientInfo(age=age_on(to_date(patient["birthDate"])), sex=patient.get("gender", "other"))
    record = MedicalRecord(
        conditions=_conditions(bundle),
        medications=_medications(bundle),
        labs=_labs(bundle, since),
        encounters=_encounters(bundle, since),
        notes=[],
    )
    return {
        "source_file": path.name,
        "patient": info.model_dump(),
        "record": record.model_dump(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("short_id", help="first 8 chars of the patient UUID (see find_patients)")
    parser.add_argument("--years", type=int, default=2, help="history window for labs and encounters")
    parser.add_argument("--dir", type=Path, default=RAW_DIR)
    parser.add_argument("--out-dir", type=Path, default=RECORDS_DIR)
    args = parser.parse_args()

    matches = [f for f in args.dir.glob("*.json") if args.short_id in f.name]
    if len(matches) != 1:
        raise SystemExit(f"Expected one file for {args.short_id!r}, found {len(matches)}")

    result = convert(matches[0], args.years)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    out = args.out_dir / f"{args.short_id}.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    rec = result["record"]
    print(
        f"{out.relative_to(REPO_ROOT)}: {len(rec['conditions'])} conditions, "
        f"{len(rec['medications'])} medications, {len(rec['labs'])} labs, "
        f"{len(rec['encounters'])} encounters"
    )


if __name__ == "__main__":
    main()