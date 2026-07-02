FROM python:3.12-slim

WORKDIR /app

ARG EMBEDDING_MODEL=all-MiniLM-L6-v2
ARG RERANKER_MODEL=jinaai/jina-reranker-v2-base-multilingual
ARG ENABLE_CUDA=true
ARG TORCH_VERSION=2.11.0

ENV PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    API_HOST=0.0.0.0 \
    API_PORT=8000 \
    HF_HOME=/app/.cache/huggingface \
    SENTENCE_TRANSFORMERS_HOME=/app/.cache/sentence-transformers \
    EMBEDDING_MODEL=${EMBEDDING_MODEL} \
    RERANKER_MODEL=${RERANKER_MODEL} \
    ENABLE_CUDA=${ENABLE_CUDA}

COPY src/requirements.txt /tmp/requirements.txt
RUN if [ "$ENABLE_CUDA" = "true" ]; then \
        pip install --no-cache-dir "torch==${TORCH_VERSION}"; \
    else \
        pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu "torch==${TORCH_VERSION}"; \
    fi && \
    pip install --no-cache-dir -r /tmp/requirements.txt && \
    python -c "import nltk; nltk.download('punkt_tab')" && \
    python -c "from sentence_transformers import SentenceTransformer, CrossEncoder; SentenceTransformer('${EMBEDDING_MODEL}'); CrossEncoder('${RERANKER_MODEL}', trust_remote_code=True)"

COPY src ./src

EXPOSE 8000

CMD ["python", "-m", "api"]
