# One image: the backend serves the API and the built frontend.

FROM node:22-alpine AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    LERNRAUM_DATA_DIR=/data \
    LERNRAUM_STATIC_DIR=/app/static
WORKDIR /app
COPY backend/pyproject.toml ./
COPY backend/lernraum ./lernraum
RUN pip install --no-cache-dir .
COPY --from=frontend /build/dist ./static
# The container runs as the user given in compose, so /data must be writable for it.
RUN mkdir /data && chmod 0777 /data
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"
CMD ["uvicorn", "lernraum.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
