# Deploying to Namecheap cPanel (Setup Python App)

This service is **FastAPI (ASGI)** + a prebuilt **Vue** SPA. cPanel runs Python
apps through **Passenger**, which speaks **WSGI**, so we bridge ASGI→WSGI with
`a2wsgi` via [`passenger_wsgi.py`](../passenger_wsgi.py) (already in the repo).

Namecheap shared hosting has **no Node.js**, so you build the frontend on your
machine and upload the built output.

> **Deploy on a subdomain root** (e.g. `https://measure.yourdomain.com`), not a
> sub-path like `yourdomain.com/measure`. The SPA references its assets from `/`
> (e.g. `/assets/…`, `/hockerty/…`); a sub-path install would break those unless
> you rebuild Vite with a custom `base`.

---

## 1. Build the frontend locally

On your machine (needs Node):

```bash
cd frontend
npm install
npm run build      # outputs the built SPA into ../app/static
```

Confirm `app/static/index.html` and `app/static/assets/` now exist. These get
uploaded with the Python code.

## 2. Assemble what to upload

Upload the **project root** but **exclude** local-only folders:

Include: `app/` (with the built `app/static/`), `requirements.txt`,
`passenger_wsgi.py`, `.env.example`, `docs/`.

Exclude: `frontend/node_modules/`, `.venv/`, `__pycache__/`, `.git/`,
`requirements-ml.txt` (only needed if you serve a trained model), and `tests/`
(optional). You can also drop `frontend/` entirely once `app/static` is built —
the server never runs Vite.

Tip: zip the trimmed project, upload via **cPanel → File Manager**, and extract.
Or use **cPanel → Git Version Control** if you keep the repo on GitHub.

Put the app **outside** `public_html` (e.g. `~/apps/aso-measurement`). Passenger
serves it via the Application URL you choose — it does not need to live in the web
root.

## 3. Create the Python app in cPanel

**cPanel → Setup Python App → Create Application:**

| Field | Value |
| --- | --- |
| Python version | Highest available (**3.11** preferred; 3.9+ works). |
| Application root | The folder you uploaded to, e.g. `apps/aso-measurement`. |
| Application URL | The subdomain, e.g. `measure.yourdomain.com`. |
| Application startup file | `passenger_wsgi.py` |
| Application Entry point | `application` |

Click **Create**. cPanel builds a dedicated virtualenv and shows a command like
`source /home/<user>/virtualenv/apps/aso-measurement/3.11/bin/activate && cd ...`.

## 4. Install dependencies

Two ways — either works:

- **UI:** in the app's page, add `requirements.txt` under "Configuration files"
  and click **Run Pip Install**; **or**
- **SSH / Terminal:** paste the activate command cPanel gave you, then:

  ```bash
  pip install -r requirements.txt
  ```

This installs FastAPI, Pydantic, PyJWT, httpx, `a2wsgi`, etc. (a few hundred MB).
If you are **not** using the OpenAI estimator, you can slim the install by
removing the `openai>=1.50` line from `requirements.txt` first — the formula
estimator needs no secrets and always works.

## 5. Set environment variables

In the Python App page, add these under **Environment variables** (cleaner than a
`.env` file for secrets; they take precedence). A `.env` placed in the app root
also works.

| Variable | Value |
| --- | --- |
| `SHARED_SECRET` | A long random string. **Must match** the store's `MEASUREMENT_SERVICE_SECRET`. |
| `APP_ENV` | `production` |
| `DEBUG` | `false` |
| `CORS_ORIGINS` | Your storefront origin, e.g. `https://yourdomain.com` (never `*` in prod). |
| `STOREFRONT_ORIGIN` | Same storefront origin — allows the wizard to be embedded (iframe). |
| `PRIVACY_POLICY_URL` | e.g. `https://yourdomain.com/privacy` |
| `BAGISTO_CALLBACK_URL` | The store's callback endpoint (leave empty until the store side is ready). |
| `SUBMISSIONS_LOG_PATH` | Absolute path, e.g. `/home/<user>/apps/aso-measurement/data/submissions.jsonl` |
| `OPENAI_API_KEY` | Only if using the LLM estimator. |

Using an **absolute** `SUBMISSIONS_LOG_PATH` avoids surprises about Passenger's
working directory. Make sure the `data/` folder exists and is writable by your
cPanel user (create it in File Manager if missing).

## 6. Restart and test

Click **Restart** in the Python App page after any change.

```bash
# from your laptop
curl -s https://measure.yourdomain.com/v1/health
```

Expect `{"status":"ok",...}`. Then open `https://measure.yourdomain.com/` — with
no `?token=` it loads in preview/demo mode. To test a real (persisted) session,
mint a launch token (see [INTEGRATION.md §3](INTEGRATION.md#3-mint-the-launch-token)).

## 7. HTTPS

Namecheap **AutoSSL** covers the subdomain automatically; if it hasn't yet, run
**cPanel → SSL/TLS Status → Run AutoSSL**. Serve everything over `https`.

---

## Updating the app later

1. Rebuild the frontend locally if the UI changed (`npm run build`).
2. Upload the changed files (or `git pull` if using cPanel Git).
3. `pip install -r requirements.txt` if dependencies changed.
4. **Restart** the app (Passenger caches the loaded code). A quick alternative to
   the UI button: `touch tmp/restart.txt` in the app root.

## Gotchas

- **ASGI/WSGI:** never point Passenger at `app.main:app` directly — it must load
  `passenger_wsgi.py` → `application` (the bridged callable).
- **Sub-path installs break asset URLs.** Use a subdomain root (see the note up
  top) unless you rebuild the SPA with a matching Vite `base`.
- **Process limits.** Shared hosting caps CPU/RAM and concurrent processes;
  Passenger + a2wsgi is fine for the wizard's low, bursty traffic but won't handle
  heavy concurrency. If you outgrow it, move to a VPS (below).
- **`openai` / ML deps are optional.** The formula estimator runs with zero
  secrets; skip `openai` and `requirements-ml.txt` to keep the install lean.
- **Writable data path.** The training capture writes `SUBMISSIONS_LOG_PATH`; if
  it points at a non-writable/nonexistent dir the capture is silently skipped
  (by design it never breaks a request), so verify the file grows after a save.

## Alternative: VPS / dedicated (not shared)

If your Namecheap plan is a VPS/dedicated server with root, skip Passenger and run
uvicorn behind Apache/Nginx instead:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8200 --workers 2
```

Keep it alive with **systemd** (or **supervisor**), then reverse-proxy `443 →
127.0.0.1:8200` in your web server config. This gives you real async concurrency
and is the recommended setup for production traffic. The [Dockerfile](../Dockerfile)
also works as-is on any container host.
