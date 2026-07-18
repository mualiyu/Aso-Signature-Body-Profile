# ---------------------------------------------------------------------------
# Multi-stage build: compile the Vue wizard, then run the FastAPI service.
# ---------------------------------------------------------------------------

# Stage 1 - build the frontend SPA
FROM node:20-alpine AS frontend
WORKDIR /build/frontend
COPY frontend/package*.json ./
RUN npm ci || npm install
COPY frontend/ ./
RUN npm run build

# Stage 2 - python runtime
FROM python:3.12-slim AS runtime
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8200

# Core deps only. Add `-r requirements-ml.txt` here once you serve a trained model.
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Bring in the built SPA (Vite outputs to app/static, see vite.config.js)
COPY --from=frontend /build/app/static ./app/static

EXPOSE 8200
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
