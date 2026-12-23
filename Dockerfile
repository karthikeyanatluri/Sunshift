FROM node:22-bookworm-slim AS frontend-build
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim-bookworm
WORKDIR /app
ENV SUNSHIFT_PUBLIC_DEMO=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY deployment/requirements.txt /app/deployment/requirements.txt
RUN pip install --no-cache-dir -r /app/deployment/requirements.txt
COPY backend/ /app/backend/
COPY deployment/ /app/deployment/
COPY --from=frontend-build /app/frontend/dist /app/frontend/dist
RUN mkdir -p backend/data backend/models && python -m deployment.fetch_opsd && cp deployment/quantiles-national.joblib backend/models/quantiles-national.joblib
EXPOSE 10000
CMD ["sh","-c","python -m deployment.seed_demo && python -m backend.release_check && exec uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1 --no-proxy-headers"]
