# Measurement Model Training

Reference guide for training the `model` estimator that powers the measurement
wizard. Read this first if you want to move Aso from the deterministic formula
baseline to a data-driven predictor.

The service is designed to swap brains without any API or frontend changes:
the moment a valid `MODEL_PATH` is present, the `auto` chain in
[app/estimators/registry.py](../app/estimators/registry.py) prefers it over the
formula and the LLM. So training is a purely offline exercise that produces one
file - a joblib artifact - and everything else keeps working.

---

## 1. Architecture recap

```
Wizard  --POST /v1/estimate-->  registry.resolve_method("auto")
                                        |
                                        v
                            model? --yes--> TrainedModelEstimator
                                              |
                                              +-- artifact["models"][gender][slug].predict(x)
                                              +-- fallback to FormulaEstimator for unknown slugs
                                        |
                            model? --no --> LLMEstimator (if OPENAI_API_KEY)
                                              |
                                        else --> FormulaEstimator (always)
```

- Serving entrypoint: [app/estimators/trained_model.py](../app/estimators/trained_model.py)
- Formula fallback used for cold slugs and errors: [app/estimators/formula.py](../app/estimators/formula.py)
- Health-check surfaces which brains are live: `GET /v1/health` -> `estimators.model`

## 2. Artifact contract

`TrainedModelEstimator` loads a joblib file shaped exactly like this:

```python
{
    "version": "2",
    "features": ["height_cm", "weight_kg", "age", "bmi", "gender_male"],
    "target":   "residual",              # or "absolute" (see model rationale below)
    "unit":     "cm",
    "models":   { "<gender>": { "<slug>": <fitted regressor> } },
    "metrics":  { "<gender>": { "<slug>": { "mae_cm": 1.9,
                                            "baseline_mae_cm": 2.7,
                                            "kind": "hgb" } } },
    "trained_at": "2026-07-06T23:30:00Z",
    "notes":    "trained on ANSUR II (n_male=4082, n_female=1986)"
}
```

- The regressor object only needs a plain `.predict(X)` method - `TrainedModelEstimator`
  turns each request into a single row `X = [[...features...]]` in the declared order.
- Features not present in the row default to `0.0`, so it is safe to add new features
  in a future artifact without breaking older serving code.
- Any slug not in `models[gender]` transparently falls back to the formula. This is
  what lets us **train only what beats the baseline** and keep the rest.

## 3. Data requirements (long-format CSV)

The trainer consumes one row per (person, measurement) pair:

```
gender,height_cm,weight_kg,age,slug,value_cm
male,178.4,79.2,31,chest,101.1
male,178.4,79.2,31,shoulder,46.6
male,178.4,79.2,31,sleeve_length,63.0
female,164.0,60.5,27,bust,89.0
female,164.0,60.5,27,waist,68.4
...
```

Rules:

- `height_cm`, `weight_kg`, `value_cm` are numeric and already metric. Convert on the
  export side; the trainer will not touch units.
- `slug` must match the canonical slugs the Bagisto store uses (they are the same set
  the formula table in [formula.py](../app/estimators/formula.py) supports).
- `gender` is `male` or `female` (matches `MeasurementProfile.gender`).
- Drop rows with `value_cm <= 0`.
- Cap outliers per (gender, slug) at +/- 4 standard deviations.

Minimum sample count per (gender, slug) is set by `--min-samples` (default 25). Smaller
buckets are skipped and served from the formula.

## 4. Datasets

### Primary: ANSUR II (US Army, 2012)

Free, public, and directly measured (not self-reported). ~4,082 male + ~1,986 female
subjects, 93 anthropometric fields (mm) + demographics.

- Source: <https://ph.health.mil/topics/workplacehealth/ergo/Pages/Anthropometric-Database.aspx>
- Mirrors:
  - <https://github.com/AllenDowney/ProbablyOverthinkingIt/raw/book/data/ANSURIIMALEPublic.csv>
  - <https://github.com/AllenDowney/ProbablyOverthinkingIt/raw/book/data/ANSURIIFEMALEPublic.csv>
- Place the files at `data/raw/ANSURIIMALEPublic.csv` and
  `data/raw/ANSURIIFEMALEPublic.csv`.

The prep script [app/training/prepare_ansur.py](../app/training/prepare_ansur.py)
turns these two wide-format files into the long-format CSV above.

### Column mapping (ANSUR II -> Aso slug)

| Aso slug         | ANSUR II column(s)                         | Type          | Notes                                                       |
| ---------------- | ------------------------------------------ | ------------- | ----------------------------------------------------------- |
| `neck`           | `neckcircumferencebase`                    | circumference |                                                             |
| `chest`          | `chestcircumference`                       | circumference | Used for male + female `chest`                              |
| `bust`           | `chestcircumference`                       | circumference | Female block alias for chest                                |
| `waist`          | `waistcircumference`                       | circumference | Natural waist                                               |
| `hip`            | `buttockcircumference`                     | circumference | ANSUR "hip" is bony; "buttock" is the tailored value        |
| `shoulder`       | `biacromialbreadth`                        | width         | Bony shoulder width - the value tailors measure across-back |
| `round_sleeve`   | `bicepscircumferenceflexed`                | circumference | Bicep flexed - the sleeve-fit girth                         |
| `thighs_laps`    | `thighcircumference`                       | circumference |                                                             |
| `sleeve_length`  | `sleeveoutseam`                            | length        | Shoulder-to-wrist                                           |
| `trouser_length` | `waistheightomphalion` - `lateralmalleolusheight` | length | Outseam (natural waist to ankle)                            |
| `round_knee`     | -                                          | -             | ANSUR only has knee *heights*, not circumference; formula   |
| `top_length`     | -                                          | -             | Kaftan length (Nigerian native wear); formula only          |
| `stomach`        | -                                          | -             | Not in ANSUR; served from formula                           |
| `skirt_length`   | -                                          | -             | Not in ANSUR; served from formula                           |
| `dress_length`   | -                                          | -             | Not in ANSUR; served from formula                           |
| `shorts_length`  | -                                          | -             | Not in ANSUR; served from formula                           |

ANSUR values are millimetres; the prep script divides by 10.

Some ANSUR CSV distributions differ in header casing / punctuation
(`Chestcircumference`, `chest_circumference`, `Chest circumference`). The prep script
normalises headers to `lowercase_snake_case` before mapping, so any of those work.

### African body type: WHO STEPS (girths) + Nigeria DHS (distribution)

ANSUR is a US-military sample, so on its own it skews the model toward a body
shape that is taller, heavier, and narrower in the waist-to-hip drop than the
customers Aso actually serves. Two free (account-gated) African sources correct
for that. Neither has a public download URL — both need a free account and a
one-line purpose statement — so the runbook below fetches nothing automatically;
`data/raw/README.md` has the click-through steps.

**WHO STEPS — African waist & hip circumference.** Every Step-2 physical-measure
file carries height, weight, age, sex, waist circumference and (expanded module)
hip circumference for African adults 18–69. Public-use countries include Benin
2015, Kenya 2015, Tanzania 2012, Ethiopia 2015, Malawi, Mozambique, Eswatini,
Togo, Zambia. Only two of our slugs come out of STEPS — `waist` and `hip` — but
those are exactly the circumferences the formula is weakest at and where African
shape diverges most from ANSUR.

- Catalog: <https://extranet.who.int/ncdsmicrodata/index.php/catalog/STEPS>
- Prep: [app/training/prepare_steps.py](../app/training/prepare_steps.py) —
  auto-detects instrument v3.1 (`m1/m2/m3`) and v3.2 (`m11/m12/m14/m15`) codes,
  normalises sex, drops implausible/outlier values, emits the long format.
- Place files under `data/raw/steps/` (any filename or a folder).

**Nigeria DHS — population reference (no slugs).** DHS is the largest
directly-measured Nigerian height/weight sample, but it has *no* tailoring
circumferences, so it never produces training rows. Instead it captures the real
Nigerian (gender, height, weight, age) distribution, which
[compare_distribution.py](../app/training/compare_distribution.py) uses to flag
covariate shift before you train — if the pool is far from Nigerian bodies, train
with `--residual-only --max-residual-cm 3.0` so the model can only refine the
formula prior, never override it.

- Register: <https://dhsprogram.com/data/new-user-registration.cfm>
- Prep: [app/training/prepare_dhs.py](../app/training/prepare_dhs.py) — reads the
  Individual (women) and Men's recodes, decodes the DHS x10 height/weight
  encoding and `>=9994` sentinels, emits `gender,height_cm,weight_kg,age`.

Any number of prepared long-format CSVs are stitched together with
[merge_csvs.py](../app/training/merge_csvs.py), which also prints a per-source,
per-(gender, slug) row tally so you can see which dataset contributes what.

### Supplement: BodyM (Amazon, 2022)

~8,000 subjects with 14 body measurements + demographics. Useful once you want a
consumer-body dataset alongside the military ANSUR sample.

- Repository: <https://github.com/amazon-science/body-measurements>
- Add a matching `prepare_bodym.py` when you are ready; the trainer will accept any
  combination of prepared long-format CSVs.

### Future: Aso customer data

Every completed wizard already knows the customer's height, weight, age, gender, and
final measurements - we just were not persisting the inputs. Phase 5 of the training
plan adds a JSONL capture at `data/submissions.jsonl` so retraining on real Aso
customers becomes a matter of `jsonl -> csv -> train`. See section 8 below.

## 5. Model choices

Four regressors are considered per (gender, slug):

1. **Ridge regression** - linear with L2. Robust for small buckets (< a few hundred
   rows). This is what the original `train_baseline.py` fitted.
2. **HistGradientBoostingRegressor** (scikit-learn) - handles non-linearities like BMI
   vs waist growth. Preferred when the bucket has a few thousand rows (all ANSUR
   buckets qualify).
3. **Residual-on-formula (ridge or HGB)** - trains the underlying regressor to predict
   the *residual* `value_cm - formula(value_cm)` rather than the raw measurement, then
   adds the formula's prediction back at serve time. This bakes the tailoring prior
   into the model and lets small residual signals shine through.

The trainer runs a 5-fold cross-validation MAE for each candidate on each (gender,
slug) bucket and picks the best. If none of them beats the formula baseline on
held-out data, that slug is **omitted from the artifact** and the formula continues to
serve it. This keeps the model strictly better than the formula, never worse.

### Recommended settings (used to produce the shipped artifact)

Pass `--residual-only --max-residual-cm 3.0` to `train_v2.py`. This does two
important things:

- Restricts candidates to the **residual variants only** so predictions can never
  deviate from the formula further than the model has justified with data. The
  formula acts as a stable tailoring anchor.
- Caps the absolute residual at **±3 cm** inside `ResidualToAbsoluteRegressor` (in
  `app/estimators/residual.py`). Out-of-distribution inputs cannot pull the answer
  more than 3 cm away from the formula in either direction. This is enforced both in
  CV evaluation and at serve time, so the CV MAE you see matches the runtime
  behaviour.

### Slug denylist: definitional mismatches

Three ANSUR columns do NOT mean the same thing a tailor means, even though the label
looks the same. Training on ANSUR for these slugs produces systematically off-by-a-
lot predictions, so they are denylisted from training entirely and the formula
serves them:

| Slug             | ANSUR column                                | Tailoring measurement    | Systematic gap |
| ---------------- | ------------------------------------------- | ------------------------ | -------------- |
| `shoulder`       | `biacromialbreadth` (bone-to-bone)          | across-back seam-to-seam | ANSUR ~4-5 cm narrower |
| `trouser_length` | `waistheightomphalion - lateralmalleolusheight` | tailoring outseam to shoe | ANSUR ~3-6 cm shorter  |
| `waist`          | natural waist circumference on military-selected women | garment waist in a civilian sample | ANSUR grows too aggressively with BMI |

The denylist lives in `DEFAULT_SLUG_DENYLIST` inside
`app/training/train_v2.py`. Override with `--deny-slug` if your future data source
uses different definitions.

Features used:

```
["height_cm", "weight_kg", "age", "bmi", "gender_male"]
```

`bmi` is derived from height/weight. Gender is one-hot but we train separate models
per gender anyway, so `gender_male` is redundant inside a bucket - it exists to keep
the artifact contract stable if we ever collapse to a shared regressor.

Not used (intentionally, for now):

- Neural nets - overkill for tabular data at this scale.
- XGBoost/LightGBM - not needed; `HistGradientBoostingRegressor` is comparable and
  ships with sklearn.
- Image / body-scan features - handled separately by the (stub) photo estimator.

## 6. Evaluation protocol

For each (gender, slug):

1. Split subjects 80/20 (stratified by `gender`).
2. Compute the formula's prediction on the test set - this is the **baseline MAE**.
3. For each candidate model, fit on the train set and compute test MAE.
4. Report a table:

   ```
   slug            n_train  n_test   baseline_mae  ridge_mae  hgb_mae  residual_hgb_mae  chosen
   chest             3266     816         2.71       1.85      1.42          1.31          residual_hgb
   waist             3266     816         3.85       2.90      2.11          2.02          residual_hgb
   ...
   ```

5. Keep a model only if `min(candidate_mae) < baseline_mae` by a margin (default 5%
   improvement). Otherwise, drop the slug and let the formula serve it.

The trainer writes this report to `models/training_report.md` alongside the joblib
artifact.

## 7. Runbook

```bash
# 0. Enter the service and activate the venv
cd aso-measurement-service
source .venv/bin/activate
pip install -r requirements.txt -r requirements-ml.txt

# 1. Fetch the raw ANSUR CSVs (public, ~10 MB total)
curl -L -o data/raw/ANSURIIMALEPublic.csv \
  "https://github.com/AllenDowney/ProbablyOverthinkingIt/raw/book/data/ANSURIIMALEPublic.csv"
curl -L -o data/raw/ANSURIIFEMALEPublic.csv \
  "https://github.com/AllenDowney/ProbablyOverthinkingIt/raw/book/data/ANSURIIFEMALEPublic.csv"

# 2. Prepare the long-format training CSV (ANSUR backbone)
python -m app.training.prepare_ansur \
  --male   data/raw/ANSURIIMALEPublic.csv \
  --female data/raw/ANSURIIFEMALEPublic.csv \
  --output data/measurements.csv

# 2b. (African body type) Add WHO STEPS waist/hip after downloading the
#     public-use files into data/raw/steps/ (see data/raw/README.md).
python -m app.training.prepare_steps \
  --input data/raw/steps \
  --output data/steps_measurements.csv

# 2c. Merge every prepared source into one training file.
python -m app.training.merge_csvs \
  --input data/measurements.csv \
  --input data/steps_measurements.csv \
  --output data/measurements_all.csv

# 2d. (Optional but recommended) Build the Nigeria DHS reference and check the
#     training pool isn't shaped like a different population before training.
python -m app.training.prepare_dhs \
  --women data/raw/dhs/NGIR7BFL.DTA \
  --men   data/raw/dhs/NGMR7BFL.DTA \
  --output data/dhs_reference.csv
python -m app.training.compare_distribution \
  --train data/measurements_all.csv \
  --reference data/dhs_reference.csv

# 3. Train, evaluate, write the artifact + report.
#    Use --residual-only --max-residual-cm 3.0 if step 2d flagged covariate shift.
python -m app.training.train_v2 \
  --input  data/measurements_all.csv \
  --output models/measurement_model.joblib \
  --report models/training_report.md \
  --min-samples 100 \
  --residual-only \
  --max-residual-cm 3.0

# 4. Point the service at the new artifact
#    (in .env)
#    MODEL_PATH=models/measurement_model.joblib

# 5. Restart uvicorn and verify
curl -s http://localhost:8200/v1/health | jq '.estimators'
# -> {"formula": true, "llm": false, "model": true, ...}

curl -s -X POST http://localhost:8200/v1/estimate \
  -H "content-type: application/json" \
  -d '{
    "gender":"male","unit":"cm","method":"auto",
    "inputs":{"height":178,"weight":78,"age":30},
    "fields":[{"slug":"chest","label":"Chest","group":"upper_body"}]
  }' | jq
# -> "method_used": "model"
```

Retraining follows the same steps (bump `--output` filename or `version`). Old
artifacts can stay on disk; only the one in `MODEL_PATH` is served.

## 8. Capturing real customer inputs (for the next retrain)

The wizard already sends `BodyInputs` in `CompleteRequest.inputs`
([app/schemas.py](../app/schemas.py)) - height, weight, age, body_shape, fit
preferences. The current callback simply ignores them.

Phase 5 of the training plan adds a small persistence hook inside
[app/api/complete.py](../app/api/complete.py) that appends one JSON line per completed
profile to `data/submissions.jsonl`:

```json
{
  "at":       "2026-07-07T00:15:22Z",
  "gender":   "male",
  "unit":     "inches",
  "inputs":   {"height": 71, "weight": 176, "age": 32, "fit_preference": "regular_fit"},
  "measurements": {"chest": 40.2, "waist": 34.0, ...}
}
```

Two properties make this safe:

- Writes are best-effort; a disk failure never breaks the wizard.
- The file lives on the service host and contains no PII (no name, no email, no
  Bagisto id). Only anthropometric numbers.

Once you have a few hundred rows per (gender, slug), add a
`app/training/prepare_submissions.py` that turns the JSONL into the same long-format
CSV, concatenate with ANSUR, and retrain.

## 9. Troubleshooting

- **`/v1/health` still shows `"model": false`** - either `MODEL_PATH` is empty, the
  file does not exist, or joblib raised while loading. Restart with `--log-level debug`
  and grep for `Trained model load failed`.
- **`method_used` is `formula` but the model is loaded** - the requested slug is not
  in `artifact["models"][gender]`. Either the trainer dropped it because it did not
  beat the baseline, or the slug is on the denylist (shoulder / trouser_length /
  waist). Confirm with the training report.
- **Model prediction looks systematically off for a specific slug** - check the
  denylist in `train_v2.py`. If your dataset uses tailoring conventions (not raw
  anthropometric definitions), you can drop the slug from the denylist and retrain.
- **Predictions look off in inches** - the artifact is unit-agnostic (`"unit": "cm"`).
  The serving code does the request-unit conversion via `from_cm`; do not train on
  inches.
- **Sklearn version drift** - joblib artifacts are sensitive to major sklearn upgrades.
  Pin `scikit-learn` in `requirements-ml.txt` on the training host and copy the same
  version to the serving host.
