# Aso Signature Store Integration Guide

How to wire the **Aso Signature** online shop (Bagisto / Laravel) to the
**Aso Measurement Service** — the standalone wizard that estimates a customer's
body/garment measurements and hands a finished profile back to the store.

This guide is written for the storefront developers. The measurement service is a
separate deployable; the store only has to do three things:

1. **Launch** the wizard with a short-lived, signed token.
2. **Receive** the finished profile on a signed callback endpoint.
3. **Persist** it through the store's existing measurement pipeline — and keep the
   customer's data-use acknowledgement for the record.

> ⚠️ **Estimates, not exact measurements.** The AI model is early and continuously
> trained. The wizard tells customers to double-check every value before saving, and
> shows a clear notice that their body profile is used to keep improving the model
> (a notice — no separate acceptance step). The store should mirror that framing
> wherever measurements are shown or used (cart, checkout, order confirmation) — see
> [§6](#6-data-use-notice--disclaimer-responsibilities-store-side).

---

## 1. Architecture

```
Customer clicks "Smart Measurement" in the store
        │
        │  store mints a signed JWT launch token (HS256, shared secret)
        ▼
Wizard SPA  ── opened at  https://<measurement-service>/?token=<JWT>
        │     (redirect or iframe)
        │
        ├── POST /v1/session            → validates token, returns fields + context
        ├── POST /v1/estimate           → estimates measurements (formula | llm | model)
        └── POST /v1/profiles/complete  → customer confirms + accepts the notice
                    │
                    │  service signs the payload (HMAC-SHA256) and calls back
                    ▼
        Store callback endpoint  → verify signature → MeasurementService::save()
```

The **store stays the source of truth**: it defines which measurement fields exist
(sent inside the launch token), and it owns persistence. The service never has a
database of its own.

---

## 2. Prerequisites

| What | Where | Notes |
| --- | --- | --- |
| **Shared secret** | store `MEASUREMENT_SERVICE_SECRET` **=** service `SHARED_SECRET` | Long random string. Signs launch tokens **and** verifies callbacks. |
| **Service base URL** | store config | e.g. `https://measure.asosignature.com` |
| **Callback URL** | service `BAGISTO_CALLBACK_URL` | The store endpoint that receives finished profiles (§5). |
| **Storefront origin** | service `STOREFRONT_ORIGIN` + `CORS_ORIGINS` | Required if you embed the wizard in an iframe (§4, §8). |
| **Privacy policy URL** | service `PRIVACY_POLICY_URL` | Linked from the wizard's acknowledgement copy (§6). |

The service's full config is documented in [.env.example](../.env.example).

---

## 3. Mint the launch token

The store issues a JWT signed with the shared secret using **HS256**. An `exp`
claim is **required** (keep it short — a few minutes is plenty).

### Claims

| Claim | Type | Required | Purpose |
| --- | --- | --- | --- |
| `exp` | int (unix) | **yes** | Expiry. Token is rejected without it. |
| `sub` | int/string | recommended | Customer id (used only by the store on callback; not for auth semantics). |
| `gender` | `"male"` \| `"female"` | yes | Seeds the wizard. |
| `unit` | `"cm"` \| `"inches"` | yes | Default unit. |
| `name` | string | no | Greeting only. |
| `fields` | array of `{slug, label, group}` | **yes** | The exact measurements to estimate. The store owns this list. `group` is e.g. `upper_body` / `lower_body` / `custom`. |
| `fit_preferences` | object `{key: label}` | no | Options for the Fit step (e.g. `{"slim_fit": "Slim Fit"}`). |
| `fit_note_options` | object `{key: label}` | no | Multi-select fit notes (e.g. `{"broad_shoulders": "Broad shoulders"}`). |
| `existing_profile` | object | no | Pre-fills the wizard when editing an existing profile (see below). |
| `profile_id` | int/string | no | Present ⇒ callback updates that profile; absent ⇒ create a new one. |
| `return_url` | string (URL) | recommended | Where the wizard sends the customer after saving. |

`existing_profile` (optional) may carry `profile_name`, `fit_preference`,
`fit_notes[]`, `fit_notes_other`, and `inputs: {height, weight, age}` to rehydrate
the wizard.

### Example (Laravel / PHP — `firebase/php-jwt`)

```php
use Firebase\JWT\JWT;

$token = JWT::encode([
    'sub'    => $customer->id,
    'gender' => $customer->gender ?? 'female',
    'unit'   => 'inches',
    'name'   => $customer->first_name,
    'fields' => [
        ['slug' => 'shoulder',      'label' => 'Shoulder',      'group' => 'upper_body'],
        ['slug' => 'chest',         'label' => 'Chest',         'group' => 'upper_body'],
        ['slug' => 'waist',         'label' => 'Waist',         'group' => 'upper_body'],
        ['slug' => 'top_length',    'label' => 'Kaftan Length', 'group' => 'upper_body'],
        ['slug' => 'trouser_length','label' => 'Trouser Length','group' => 'lower_body'],
    ],
    'fit_preferences'  => ['slim_fit' => 'Slim Fit', 'regular_fit' => 'Regular Fit'],
    'fit_note_options' => ['broad_shoulders' => 'Broad shoulders', 'other' => 'Other'],
    'profile_id'       => $existingProfileId,            // omit/null to create a new one
    'return_url'       => route('customer.measurements'),
    'exp'              => now()->addMinutes(15)->timestamp,
], config('services.measurement.secret'), 'HS256');
```

Token verification on the service side lives in
[app/security.py](../app/security.py) (`decode_launch_token`) and the claims it
consumes in [app/api/session.py](../app/api/session.py).

---

## 4. Launch the wizard

Open the SPA with the token in the query string:

```
https://<measurement-service>/?token=<JWT>
```

**Redirect** (simplest): send the customer's browser there; they return via
`return_url` after saving.

**Iframe** (embedded): host the wizard in an iframe on a store page. This requires
the service to permit your origin:

- Set **`STOREFRONT_ORIGIN`** on the service → it emits
  `Content-Security-Policy: frame-ancestors 'self' https://asosignature.com`.
- Set **`CORS_ORIGINS`** on the service to include your origin (the wizard's
  `fetch` calls are same-origin to the service, but pin CORS anyway; see §8).

If `STOREFRONT_ORIGIN` is empty, the service only allows same-origin framing.

---

## 5. Receive the callback

When the customer confirms, the service **POSTs the finished profile** to
`BAGISTO_CALLBACK_URL` as a compact JSON body, signed so you can trust it.

### Signature

Two headers accompany the request:

| Header | Value |
| --- | --- |
| `X-Timestamp` | Unix seconds when the callback was signed. |
| `X-Signature` | `HMAC_SHA256( "{X-Timestamp}." + rawBody , SHARED_SECRET )`, hex. |

Verify against the **raw** request body (not a re-serialized version), and reject
timestamps outside a small window (e.g. ±5 min) to block replays. Reference
implementation: [app/security.py](../app/security.py) (`build_signed_callback`).

```php
// In your callback controller — verify BEFORE trusting the body.
$raw       = $request->getContent();
$timestamp = $request->header('X-Timestamp');
$signature = $request->header('X-Signature');

$expected = hash_hmac('sha256', $timestamp . '.' . $raw, config('services.measurement.secret'));

abort_unless(hash_equals($expected, (string) $signature), 401, 'Bad signature');
abort_if(abs(time() - (int) $timestamp) > 300, 401, 'Stale callback');

$data = json_decode($raw, true);
// Re-derive the trusted customer id from $data['token'] (don't trust a client id).
```

### Payload

```jsonc
{
  "token": "<original launch JWT>",   // decode server-side to re-derive the customer id
  "profile_id": 123,                   // null when creating a new profile
  "create_profile": false,             // true when profile_id was absent
  "profile_name": "My everyday fit",
  "gender": "male",
  "unit": "inches",
  "fit_preference": "regular_fit",
  "fit_notes": ["broad_shoulders"],
  "fit_notes_other": null,
  "measurements": {                    // nested group → slug → { value }
    "upper_body": {
      "chest": { "value": 40.5 },
      "waist": { "value": 34.0 }
    },
    "lower_body": {
      "trouser_length": { "value": 41.0 }
    }
  },
  "custom": [ { "name": "…", "value": 12.0 } ],
  "photo_refs": ["front.jpg"],         // filenames only; the service never stores photo bytes

  // Data-use notice — record what was shown, for your audit trail:
  "data_use_notice_ack": true,         // the notice was displayed and the customer proceeded
  "notice_version": "2026-07-18",
  "notified_at": "2026-07-18T09:30:00Z",

  "source": "measurement_service"
}
```

The `measurements.{group}.{slug}.value` shape matches what
`MeasurementService::save()` already reads. Return `2xx` on success; any `>= 400`
makes the service report the save as failed to the customer.

---

## 6. Data-use notice & disclaimer responsibilities (store side)

The wizard already: (a) shows the "these are AI estimates, please cross-check"
notice on every step and prominently on the review/save screens, and (b) shows a
plain data-use notice on the save screen — "By saving, you agree that Aso Signature
may use your body profile to keep improving its measurement AI." This is a
**notice, not a gate**: there is no separate acceptance step and completion is never
blocked. The service records that the notice was shown (`data_use_notice_ack`) for
provenance, but does **not** reject a completion when it is absent.

The store should:

- **Persist the notice record** — store `data_use_notice_ack`, `notice_version`,
  and `notified_at` against the customer/profile so there is a record of what
  disclosure was shown and when.
- **Repeat the disclaimer where measurements are _used_** — cart, checkout, and
  order confirmation should remind the customer these were AI-assisted estimates
  they confirmed.
- **Disclose the data use in your Privacy Policy** and set the service's
  `PRIVACY_POLICY_URL` so the wizard links to it. Because the model is trained on
  submitted profiles regardless, the policy must state this plainly — the notice
  relies on the policy carrying the detail.
- **Offer a data-rights / erasure path.** Captured training data is de-identified
  (no name/email/id/photos — see [app/training/capture.py](../app/training/capture.py)),
  but body measurements are sensitive; give customers a way to request removal
  under NDPR/GDPR-style rights.

---

## 7. Endpoint reference

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| GET | `/v1/health` | none | Liveness + which estimators are available. |
| POST | `/v1/session` | launch token | Validate token, return customer context + fields. |
| POST | `/v1/estimate` | none¹ | Estimate measurements from inputs. |
| POST | `/v1/estimate/photo` | none¹ | Estimate from photos (experimental stub). |
| POST | `/v1/profiles/complete` | launch token | Persist a finished profile (records the data-use notice). |

¹ See §8 — protect or rate-limit these before going live.

---

## 8. Production hardening checklist (before go-live)

- [ ] **Pin CORS.** Set `CORS_ORIGINS` to the storefront origin(s); never ship `*`
      in production. (Credentialed CORS is auto-enabled only when it isn't `*`.)
- [ ] **Iframe controls.** Set `STOREFRONT_ORIGIN` so the wizard is framed only by
      the storefront (`frame-ancestors`). Leave empty for same-origin only.
- [ ] **Rotate the shared secret.** Replace the `change-me-…` default; keep
      `SHARED_SECRET` and the store's `MEASUREMENT_SERVICE_SECRET` in sync.
- [ ] **Protect the open estimate endpoints.** `/v1/estimate` and
      `/v1/estimate/photo` are unauthenticated and the `llm` path spends OpenAI
      credits — require the launch token or add per-IP rate limiting.
- [ ] **Lock down env.** `DEBUG=false`, `APP_ENV=production`, real
      `BAGISTO_CALLBACK_URL`, and a valid `PRIVACY_POLICY_URL`.
- [ ] **Persist training data safely.** Point `SUBMISSIONS_LOG_PATH` at a
      persistent, access-controlled volume.

---

## 9. Test & verify

1. **Health:** `GET /v1/health` → `{"status": "ok", ...}`.
2. **Mint a short-lived token** with your fields (see §3) and open
   `/?token=<JWT>`. Walk the wizard: the estimate disclaimer shows on every step;
   the review and save screens show the prominent reminder; the save screen shows
   the data-use notice. Saving is **not** blocked by any acceptance step.
3. **Callback round-trip:** with `BAGISTO_CALLBACK_URL` pointed at your endpoint,
   complete the wizard and confirm your endpoint (a) verifies `X-Signature`
   against the raw body, and (b) receives `data_use_notice_ack`,
   `notice_version`, `notified_at`, and the nested `measurements`.

See the top-level [README.md](../README.md) for running the service locally.
