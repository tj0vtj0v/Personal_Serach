# syntax=docker/dockerfile:1
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv
RUN apt-get update && apt-get install -y --no-install-recommends g++ && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./
COPY backend/pyproject.toml ./backend/
ARG JETPACK_MAJOR_MINOR=60
ARG TARGETPLATFORM
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --package personalsearch-backend --no-dev --locked --no-editable --no-install-project
# On Jetson ARM64, install JetPack-compatible PyTorch and CPU onnxruntime into .venv.
# surya-ocr has a transitive torch dep; PyPI torch wheels are not JetPack-compatible.
# PyTorch source: https://developer.download.nvidia.com/compute/redist/jp/v<version>/pytorch/
# Default targets JetPack 6.0 (JETPACK_MAJOR_MINOR=60). Override with --build-arg JETPACK_MAJOR_MINOR=50 for JetPack 5.x.
# onnxruntime-gpu has no ARM64 PyPI wheel — use CPU onnxruntime for InsightFace on Jetson.
RUN if [ "$TARGETPLATFORM" = "linux/arm64" ]; then \
      /app/.venv/bin/pip install torch \
        --index-url "https://developer.download.nvidia.com/compute/redist/jp/v${JETPACK_MAJOR_MINOR}/pytorch/" && \
      /app/.venv/bin/pip install onnxruntime; \
    fi
COPY backend/app/ ./backend/app/
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --package personalsearch-backend --no-dev --locked --no-editable

FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libxcb1 && rm -rf /var/lib/apt/lists/*
COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/backend/app /app/app
RUN mkdir -p /app/data
ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
