# Production Dockerfile for IntelliDesk X FastAPI Backend
# Build context: ./backend
# Note: Python 3.12-slim provides the broadest prebuilt Linux wheel support for
# torch, transformers, sentence-transformers, scikit-learn, and psycopg.

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8000

WORKDIR /app

# Create a non-root user for running the API server.
RUN groupadd --gid 10001 appgroup \
    && useradd --uid 10001 --gid appgroup --shell /usr/sbin/nologin --create-home appuser

# Install Python dependencies first to leverage Docker layer caching.
# For smaller CPU-only deployments, pre-install torch from PyTorch's CPU wheel
# index before installing requirements.txt, or set TORCH_INDEX_URL as a build arg.
COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend application source and Alembic migrations only.
COPY alembic.ini ./alembic.ini
COPY alembic ./alembic
COPY app ./app

# Create default mount directory for external ML artifacts (override paths via env).
RUN mkdir -p /var/data/ml/artifacts/retrieval \
    && chown -R appuser:appgroup /app /var/data/ml

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os, urllib.request; port = os.environ.get('PORT', '8000'); urllib.request.urlopen(f'http://127.0.0.1:{port}/health', timeout=4)"

# Use a single worker by default to avoid duplicating transformer model memory;
# scale horizontally or increase workers once memory sizing is verified.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --proxy-headers"]
