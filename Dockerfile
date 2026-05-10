# syntax=docker/dockerfile:1.6

ARG PYTHON_VERSION=3.11
ARG OFFLINE_WHEELS=0

FROM python:${PYTHON_VERSION}-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        libpq-dev \
        libgeos-c1v5 \
        libproj-dev \
        libspatialindex-dev \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

FROM base AS builder

ARG OFFLINE_WHEELS
COPY pyproject.toml ./
COPY src/ ./src/
COPY README.md ./
COPY wheels/ ./wheels/

RUN if [ "$OFFLINE_WHEELS" = "1" ]; then \
        pip install --no-index --find-links=/app/wheels .; \
    else \
        pip install .; \
    fi

FROM base AS runtime

COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin
COPY --from=builder /app/src /app/src

COPY config/ /app/config/
COPY data/geo/ /app/data/geo/
COPY data/translation/ /app/data/translation/
COPY data/seeds/ /app/data/seeds/
COPY scripts/ /app/scripts/

ENV PYTHONPATH=/app/src \
    PHASE_ZERO_CONFIG_DIR=/app/config \
    PHASE_ZERO_DATA_DIR=/app/data

EXPOSE 8501

CMD ["streamlit", "run", "src/phase_zero/ui/app.py", "--server.address=0.0.0.0", "--server.port=8501"]
