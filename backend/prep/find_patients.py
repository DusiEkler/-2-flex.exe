"""List Synthea patients with filters, to pick a background record for a case.

Run from `backend/`:
    uv run python -m prep.find_patients --sex male --min-age 55 --max-age 65 --condition hypertension
    uv run python -m prep.find_patients --show f7adc5f3
"""

from __future__ import annotations

import argparse
from pathlib import Path

from .fhir_utils import RAW_DIR, PatientSummary, is_social, summarize


def _matches(values: list[str], needles: list[str]) -> bool:
    """True if every needle is a substring of at least one value (case-insensitive)."""
    low = [v.lower() for v in values]
    return all(any(n.lower() in v for v in low) for n in needles)


def _print_details(s: PatientSummary) -> None:
    print(f"{s.name}, {s.age}, {s.sex}{' (deceased)' if s.deceased else ''}")
    print(f"file: {s.file.name}")
    print(f"encounters: {s.encounter_count}, lab observations: {s.lab_count}\n")
    print("Active conditions:")
    for c in s.active_conditions:
        print(f"  {'[social] ' if is_social(c) else ''}{c}")
    print("\nActive medications:")
    for m in s.active_meds:
        print(f"  {m}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dir", type=Path, default=RAW_DIR)
    parser.add_argument("--sex", choices=["male", "female"])
    parser.add_argument("--min-age", type=int, default=0)
    parser.add_argument("--max-age", type=int, default=200)
    parser.add_argument("--condition", action="append", default=[], help="substring of an active condition; repeatable")
    parser.add_argument("--med", action="append", default=[], help="substring of an active medication; repeatable")
    parser.add_argument("--include-deceased", action="store_true")
    parser.add_argument("--show", help="short ID (first 8 chars of the UUID) to print in detail")
    args = parser.parse_args()

    files = sorted(args.dir.glob("*.json"))
    if not files:
        raise SystemExit(f"No bundles in {args.dir}")

    if args.show:
        for f in files:
            if args.show in f.name:
                _print_details(summarize(f))
                return
        raise SystemExit(f"No file matches {args.show!r}")

    rows: list[PatientSummary] = []
    for f in files:
        s = summarize(f)
        if s.deceased and not args.include_deceased:
            continue
        if args.sex and s.sex != args.sex:
            continue
        if not args.min_age <= s.age <= args.max_age:
            continue
        if not _matches(s.active_conditions, args.condition) or not _matches(s.active_meds, args.med):
            continue
        rows.append(s)

    for s in sorted(rows, key=lambda r: r.age):
        clinical = [c for c in s.active_conditions if not is_social(c)]
        preview = ", ".join(clinical[:4]) + (" ..." if len(clinical) > 4 else "")
        print(
            f"{s.short_id}  {s.age:>3} {s.sex:<6} {s.name:<22} "
            f"cond={len(clinical):<2} meds={len(s.active_meds):<2} enc={s.encounter_count:<3}  {preview}"
        )
    print(f"\n{len(rows)} patients")


if __name__ == "__main__":
    main()
