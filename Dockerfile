FROM python:3.12-slim AS backend-deps
WORKDIR /app
COPY backend/pyproject.toml ./
RUN pip install --no-cache-dir ".[fastapi,uvicorn]" || pip install --no-cache-dir fastapi "uvicorn[standard]" "psycopg[binary,pool]" pydantic httpx

FROM node:22-slim AS frontend-build
WORKDIR /fe
COPY frontend/package.json frontend/bun.lock* frontend/package-lock.json* ./
RUN npm install --no-audit --no-fund 2>/dev/null || true
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY --from=backend-deps /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=backend-deps /usr/local/bin /usr/local/bin
COPY backend/ .
COPY --from=frontend-build /fe/dist /app/frontend/dist
ENV REBALANCE_DSN=postgresql://rebalance:rebalance@db:5432/rebalance
EXPOSE 8200
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8200"]
