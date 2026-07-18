# Training the measurement model

The `model` estimator loads a joblib artifact and, when its predictions beat the
formula baseline, serves them via `/v1/estimate`. This directory holds the
scripts that produce that artifact.

Full reference (architecture, dataset choices, evaluation protocol, runbook):
[../docs/MODEL_TRAINING.md](../../docs/MODEL_TRAINING.md).

## Scripts

- `prepare_ansur.py` - turn the ANSUR II public CSVs into the long-format training CSV.
- `train_v2.py` - **preferred**. Fits Ridge + HistGradientBoosting + residual-on-formula
  candidates per (gender, slug), picks the best on CV, drops slugs the formula
  already handles better, and writes an artifact + markdown report.
- `train_baseline.py` - the original single-strategy Ridge scaffold. Kept for
  reference; `train_v2.py` supersedes it.
- `capture.py` - runtime hook that appends every completed profile to
  `data/submissions.jsonl` (used by `app/api/complete.py`). Do not import from
  training scripts - it is only meant to run inside the request handler.

## Quick start

```bash
# ANSUR II CSVs (male ~4082, female ~1986 subjects)
curl -L -o data/raw/ANSURIIMALEPublic.csv \
  "https://github.com/AllenDowney/ProbablyOverthinkingIt/raw/book/data/ANSURIIMALEPublic.csv"
curl -L -o data/raw/ANSURIIFEMALEPublic.csv \
  "https://github.com/AllenDowney/ProbablyOverthinkingIt/raw/book/data/ANSURIIFEMALEPublic.csv"

python -m app.training.prepare_ansur \
  --male   data/raw/ANSURIIMALEPublic.csv \
  --female data/raw/ANSURIIFEMALEPublic.csv \
  --output data/measurements.csv

python -m app.training.train_v2 \
  --input  data/measurements.csv \
  --output models/measurement_model.joblib \
  --report models/training_report.md
```

Then set `MODEL_PATH=models/measurement_model.joblib` in `.env` and restart the
service. `/v1/health` should now report `"model": true` and `/v1/estimate`
should return `method_used: "model"`.

## Retraining on real Aso customers

Once `data/submissions.jsonl` has accumulated enough completed profiles (a few
hundred per gender/slug), add a small preparer that flattens the JSONL into the
same long-format CSV, concatenate with the ANSUR-derived CSV, and rerun
`train_v2.py`. The artifact format does not change.
