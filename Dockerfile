FROM node:22-bookworm-slim AS storefront
WORKDIR /build
COPY frontend-ui/package.json frontend-ui/package-lock.json ./
RUN npm ci
COPY frontend-ui/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
    DATABASE_URL=sqlite:////tmp/retaincart.db AUTO_INIT_DATABASE=1 \
    FRONTEND_DIST=/app/frontend-ui/dist COOKIE_SECURE=1
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend-api/requirements-runtime.txt ./requirements-runtime.txt
RUN pip install --no-cache-dir -r requirements-runtime.txt
COPY backend-api/app ./backend-api/app
COPY data-pipeline/sku_fit_profiles.csv ./data-pipeline/sku_fit_profiles.csv
COPY shared/artifacts/model_bundle.joblib ./shared/artifacts/model_bundle.joblib
COPY --from=storefront /build/dist ./frontend-ui/dist
RUN useradd --create-home --uid 10001 retaincart
USER retaincart
WORKDIR /app/backend-api
EXPOSE 10000
CMD ["sh", "-c", "exec python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1"]
