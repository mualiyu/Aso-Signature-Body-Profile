# Aso Measurement Service

A standalone service that predicts made-to-measure body/garment measurements
from a few simple inputs (height, weight, age, body shape) and presents them in
a polished, Hockerty-style review-and-edit wizard.

It is a fully separate project from the Bagisto store. Bagisto only:

1. **Launches** the wizard with a short-lived, signed customer token, and
2. **Receives** the finished profile via a signed server-to-server callback and
   saves it through its existing measurement pipeline.

**Integrating the Aso Signature shop?** See the step-by-step
[Store Integration Guide](docs/INTEGRATION.md) (token minting, callback
verification, consent handling, and the pre-go-live hardening checklist).

**Deploying to Namecheap cPanel?** See [docs/DEPLOY_CPANEL.md](docs/DEPLOY_CPANEL.md)
(builds the SPA locally, bridges ASGI→WSGI via `passenger_wsgi.py`).

## Architecture

```
Customer -> [Bagisto "Smart Measurement" button]
         -> redirect/iframe with signed JWT launch token
         -> Wizard SPA (Vue 3) served by this service
         -> POST /v1/estimate  (formula | llm | trained model)
         -> POST /v1/profiles/complete
         -> signed HMAC callback -> Bagisto -> MeasurementService::save()
```

- **Backend:** Python + FastAPI (`app/`)
- **Frontend:** Vue 3 + Vite wizard SPA (`frontend/`), built into `app/static`
  and served by FastAPI, so the whole thing deploys as one unit.

## Estimator design (hybrid + scalable)

`app/estimators/registry.py` selects a provider by the requested `method`:

- `formula` - deterministic anthropometric baseline. No secrets/data needed;
  always available. This is the safety net.
- `llm` - OpenAI, prompted with the requested field labels; strict JSON,
  range-clamped.
- `model` - a trained scikit-learn artifact loaded from `MODEL_PATH`. Bootstrapped
  from the public ANSUR II dataset via [docs/MODEL_TRAINING.md](docs/MODEL_TRAINING.md)
  and retrained on real Aso customers over time (see the capture hook in
  `app/api/complete.py`).
- `auto` - prefers a trained model if present, then the LLM if a key is set,
  else the formula. This lets you upgrade the brain later with **zero** API
  changes.

Photo/body-scan is scaffolded (`app/estimators/photo.py`) behind
`POST /v1/estimate/photo` and currently returns formula-based estimates flagged
`source: "photo_stub"` until a real CV model/vendor is wired in.

## Local development

### Backend

```bash
cd aso-measurement-service
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # set SHARED_SECRET (and OPENAI_API_KEY optionally)
uvicorn app.main:app --reload --port 8200
```

Health check: `GET http://localhost:8200/v1/health`

### Frontend

```bash
cd frontend
npm install
npm run dev      # dev server, proxies /v1 to :8200
npm run build    # outputs to ../app/static, served by FastAPI in production
```

### Tests

```bash
pytest
```

The formula estimator and token paths need no secrets.

## API

| Method | Path                    | Purpose                                            |
| ------ | ----------------------- | -------------------------------------------------- |
| GET    | `/v1/health`            | Liveness + which estimators are available          |
| POST   | `/v1/session`           | Validate launch token, return customer + fields    |
| POST   | `/v1/estimate`          | Estimate measurements from inputs                  |
| POST   | `/v1/estimate/photo`    | Estimate from photos (stub)                        |
| POST   | `/v1/profiles/complete` | Persist a finished profile back to Bagisto         |

## Disclaimers & data-use notice

The model is early and continuously trained, so the wizard is explicit about it:

- An "AI estimates — please cross-check" notice shows on every step, and a
  prominent reminder on the review and save screens
  (`frontend/src/components/DisclaimerBanner.vue`).
- The save screen shows a plain data-use notice ("By saving, you agree that Aso
  Signature may use your body profile to keep improving its measurement AI"). This
  is a **notice, not a gate** — there is no separate acceptance step and saving is
  never blocked. That it was shown is recorded (`data_use_notice_ack`,
  `notice_version`, `notified_at`) and forwarded to Bagisto for the record
  ([app/api/complete.py](app/api/complete.py)).
- Every captured training record is tagged with the notice
  ([app/training/capture.py](app/training/capture.py)); it stays de-identified
  (no name/email/id/photos). Set `PRIVACY_POLICY_URL` to link the notice to your
  live policy.

## Environment

See [.env.example](.env.example). Only `SHARED_SECRET` (matching Bagisto) is
required; everything else has safe defaults or enables optional features. Before
going live, work through the hardening checklist in
[docs/INTEGRATION.md](docs/INTEGRATION.md#8-production-hardening-checklist-before-go-live).
