# Stage 1: Build Frontend Static Bundle
FROM node:22-alpine AS frontend-builder
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# Stage 2: Minimal Python Runtime
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    OFFLINE_MODE=true \
    PORT=8000

WORKDIR /app

# Create non-root user
RUN groupadd -r shadowproof && useradd -r -g shadowproof shadowproof

COPY pyproject.toml requirements.txt README.md ./
COPY src ./src
COPY backend ./backend
COPY profiles ./profiles
COPY config ./config
COPY demo_data ./demo_data
COPY --from=frontend-builder /build/frontend/dist ./frontend/dist

RUN pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir --no-deps -e . && \
    mkdir -p /app/data && \
    chown -R shadowproof:shadowproof /app

USER shadowproof
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)" || exit 1

CMD ["uvicorn", "shadowproof.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
