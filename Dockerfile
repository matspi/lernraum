# One image: the backend serves the API and the built frontend.

FROM node:22-alpine AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim

# The Claude Code CLI is one of the model connections. Build with
# --build-arg INSTALL_CLAUDE_CLI=false to leave it out (smaller image).
ARG INSTALL_CLAUDE_CLI=true
RUN if [ "$INSTALL_CLAUDE_CLI" = "true" ]; then \
      apt-get update \
      && apt-get install -y --no-install-recommends nodejs npm ca-certificates \
      && npm install -g @anthropic-ai/claude-code \
      && npm cache clean --force \
      && apt-get purge -y npm && apt-get autoremove -y \
      && rm -rf /var/lib/apt/lists/*; \
    fi

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    LERNRAUM_DATA_DIR=/data \
    LERNRAUM_STATIC_DIR=/app/static \
    HOME=/home/lernraum
WORKDIR /app
COPY backend/pyproject.toml ./
COPY backend/lernraum ./lernraum
RUN pip install --no-cache-dir .
COPY --from=frontend /build/dist ./static
# The container runs as the user given in compose, so /data and the home folder
# (the CLI keeps its configuration there) must be writable for that user.
RUN mkdir -p /data /home/lernraum && chmod 0777 /data /home/lernraum
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"
CMD ["uvicorn", "lernraum.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
