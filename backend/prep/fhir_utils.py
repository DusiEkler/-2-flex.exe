"""Helpers for reading Synthea FHIR bundles.

Shared by the offline preparation scripts in `prep/`. Not used by the API.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "synthea_raw" / "fhir"

# Must match the -r flag of the Synthea run (see README).
REFERENCE_DATE = date(2026, 11, 28)

_SNOMED_SUFFIX = re.compile(
    r"\s*\((disorder|finding|situation|procedure|morphologic abnormality|"
    r"person|event|regime/therapy|observable entity)\)\s*$"
)

# Social-determinant "findings" that Synthea records as conditions.
# They are not clinical and only clutter the record.
_SOCIAL_KEYWORDS = (
    "employment",
    "educated",
    "education",
    "housing",
    "medication review due",
    "stress",
    "social isolation",
    "social contact",
    "violence",
    "abuse",
    "victim",
    "criminal record",
    "transport",
    "income",
    "labor force",
    "unemployed",
    "refugee",
    "military service",
    "part-time",
)

def load_bundle(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def resources(bundle: dict, resource_type: str) -> list[dict]:
    """Return all resources of one type from a bundle."""
    return [
        e["resource"]
        for e in bundle.get("entry", [])
        if e.get("resource", {}).get("resourceType") == resource_type
    ]


def index_by_url(bundle: dict) -> dict[str, dict]:
    """Map `fullUrl` to resource, to resolve references like "urn:uuid:..."."""
    return {e["fullUrl"]: e["resource"] for e in bundle.get("entry", []) if "fullUrl" in e}


def concept_text(concept: dict | None) -> str:
    """Human-readable label of a CodeableConcept."""
    if not concept:
        return ""
    if concept.get("text"):
        return concept["text"]
    codings = concept.get("coding") or []
    return codings[0].get("display", "") if codings else ""


def clean_name(text: str) -> str:
    """Drop SNOMED semantic tags such as "(disorder)"."""
    return _SNOMED_SUFFIX.sub("", text).strip()


def is_social(name: str) -> bool:
    low = name.lower()
    return any(k in low for k in _SOCIAL_KEYWORDS)


def to_date(value: str | None) -> date | None:
    """Parse a FHIR date or dateTime, keeping only the date part."""
    return date.fromisoformat(value[:10]) if value else None


def age_on(birth: date, ref: date = REFERENCE_DATE) -> int:
    return ref.year - birth.year - ((ref.month, ref.day) < (birth.month, birth.day))


def status_code(resource: dict, field_name: str) -> str:
    """Code of a status CodeableConcept, e.g. Condition.clinicalStatus -> "active"."""
    codings = (resource.get(field_name) or {}).get("coding") or []
    return codings[0].get("code", "") if codings else ""


def medication_name(request: dict, by_url: dict[str, dict]) -> str:
    """Name of a MedicationRequest, inline or via a referenced Medication."""
    if "medicationCodeableConcept" in request:
        return concept_text(request["medicationCodeableConcept"])
    ref = (request.get("medicationReference") or {}).get("reference", "")
    med = by_url.get(ref)
    return concept_text(med.get("code")) if med else ""


def is_lab(observation: dict) -> bool:
    for cat in observation.get("category", []):
        for coding in cat.get("coding", []):
            if coding.get("code") == "laboratory":
                return True
    return False


@dataclass
class PatientSummary:
    file: Path
    short_id: str
    name: str
    age: int
    sex: str
    deceased: bool
    active_conditions: list[str] = field(default_factory=list)
    active_meds: list[str] = field(default_factory=list)
    encounter_count: int = 0
    lab_count: int = 0


def summarize(path: Path) -> PatientSummary:
    bundle = load_bundle(path)
    by_url = index_by_url(bundle)
    patient = resources(bundle, "Patient")[0]

    name_parts = (patient.get("name") or [{}])[0]
    raw_name = " ".join(name_parts.get("given", [])[:1] + [name_parts.get("family", "")])
    name = re.sub(r"\d+", "", raw_name).strip()

    conditions = sorted(
        {
            clean_name(concept_text(c.get("code")))
            for c in resources(bundle, "Condition")
            if status_code(c, "clinicalStatus") == "active"
        }
    )
    meds = sorted(
        {
            medication_name(m, by_url)
            for m in resources(bundle, "MedicationRequest")
            if m.get("status") == "active"
        }
    )
    observations = resources(bundle, "Observation")

    return PatientSummary(
        file=path,
        short_id=path.stem.split("_")[-1][:8],
        name=name,
        age=age_on(to_date(patient["birthDate"])),
        sex=patient.get("gender", "other"),
        deceased="deceasedDateTime" in patient,
        active_conditions=conditions,
        active_meds=meds,
        encounter_count=len(resources(bundle, "Encounter")),
        lab_count=sum(1 for o in observations if is_lab(o)),
    )
