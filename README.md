# 2-flex.exe

**Hackathon 2026 · Challenge 2: Dr. House**

The obvious diagnosis is often the wrong one. flex.exe combines the structured medical record with what the patient actually says, challenges the first intuitive hypothesis, and surfaces the hidden cause with a transparent chain of evidence.

## Structure

- `backend/` — FastAPI service and reasoning engine
- `frontend/` — React UI
- `data/cases/` — synthetic patient cases

## Synthetic patient data

Patient records are based on [Synthea](https://github.com/synthetichealth/synthea).
Raw output is not committed; regenerate it with (Java 17+):

```bash
java -jar synthea-with-dependencies.jar \
  -s 42 -cs 42 -r 20261128 -p 150 -a 30-80 \
  --exporter.baseDirectory "$(pwd)/data/synthea_raw" \
  --exporter.years_of_history 3 \
  --exporter.fhir.export true \
  --exporter.hospital.fhir.export false \
  --exporter.practitioner.fhir.export false \
  Massachusetts
```

Then, from `backend/`:

```bash
uv run python -m prep.find_patients --sex male --min-age 55 --max-age 65 --condition hypertension
uv run python -m prep.synthea_to_record <short_id>
```
