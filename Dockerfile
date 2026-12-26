FROM node:22-bookworm-slim AS frontend
WORKDIR /ui
COPY web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm test -- --maxWorkers=1 && npm run build

FROM python:3.12-slim-bookworm AS runtime
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PLAYWRIGHT_BROWSERS_PATH=/opt/browsers MODEL=/app/data/models.joblib
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && python -m playwright install --with-deps --only-shell chromium && rm -rf /var/lib/apt/lists/* && useradd --create-home runner && mkdir data && chown runner data
COPY --from=frontend /ui/dist web/dist
COPY migrations migrations
COPY alembic.ini .coveragerc ./
COPY agent agent
COPY tests tests
COPY portal portal
USER runner
RUN python -m agent.train
CMD ["python","-m","uvicorn","agent.api:app","--host","0.0.0.0"]

FROM runtime AS tracking
USER root
RUN pip install --no-cache-dir mlflow-skinny
ENV MLFLOW_ARTIFACTS_DESTINATION=/app/data/artifacts
WORKDIR /app/data
ENV PYTHONPATH=/app
USER runner

FROM runtime AS local
