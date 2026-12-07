FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FASTEMBED_CACHE_PATH=/app/models

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY scripts ./scripts

# Download embedding and reranker models at build time
RUN python -c "from fastembed import TextEmbedding; from fastembed.rerank.cross_encoder import TextCrossEncoder; TextEmbedding('sentence-transformers/all-MiniLM-L6-v2'); TextCrossEncoder('Xenova/ms-marco-MiniLM-L-6-v2')"

RUN useradd --create-home appuser \
    && mkdir -p /app/chroma_db /app/storage \
    && chown -R appuser /app
USER appuser

EXPOSE 8000

CMD ["sh", "-c", "python -m scripts.ingest && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
