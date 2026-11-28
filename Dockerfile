FROM python:3.12-slim AS backend-deps
WORKDIR /app
COPY backend/pyproject.toml ./
RUN pip install --no-cache-dir ".[fastapi,uvicorn]" || pip install --no-cache-dir fastapi "uvicorn[standard]" "psycopg[binary,pool]" pydantic httpx

FROM node:22-slim AS frontend-build
WORKDIR /fe
# frontend-next: the Effect UI app. Its @effect/* deps come from pkg.pr.new
# snapshot URLs pinned in package.json, so plain npm install works.
COPY frontend-next/package.json ./
COPY frontend-next/package-lock.json* ./
RUN npm ci --no-audit --no-fund 2>/dev/null || npm install --no-audit --no-fund
COPY frontend-next/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY --from=backend-deps /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=backend-deps /usr/local/bin /usr/local/bin
COPY backend/ .
# flow.main resolves the SPA at <backend>/frontend/dist in the container layout.
COPY --from=frontend-build /fe/dist /app/frontend/dist
EXPOSE 8200
CMD ["uvicorn", "flow.main:app", "--host", "0.0.0.0", "--port", "8200"]
