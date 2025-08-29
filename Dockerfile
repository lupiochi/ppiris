# syntax=docker/dockerfile:1.7
FROM python:3.12-slim

# ---- minimal OS deps ----
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
    gcc g++ curl ca-certificates tini \
 && rm -rf /var/lib/apt/lists/*

# ---- env ----
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HUB_ENABLE_HF_TRANSFER=1

# Optional Torch wheel selection
ARG TORCH_VERSION=2.8.0
ARG TORCH_INDEX_URL=

# ---- app files ----
WORKDIR /app
COPY --link pyproject.toml README.md ./
COPY --link src ./src

# ---- python deps & install ----
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install --upgrade pip setuptools wheel && \
    if [ -n "$TORCH_INDEX_URL" ]; then \
        python -m pip install --index-url "$TORCH_INDEX_URL" torch==${TORCH_VERSION}; \
    else \
        python -m pip install torch==${TORCH_VERSION}; \
    fi && \
    python -m pip install .

# ---- non-root user ----
RUN useradd -m -u 1000 -s /bin/bash appuser \
 && mkdir -p /workspace \
 && chown -R appuser:appuser /workspace
USER appuser
WORKDIR /workspace

ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["/bin/bash"]
