FROM python:3.11-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 tzdata \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY mcp_server /app/mcp_server
COPY backend /app/backend
COPY samples /app/samples

ENV PYTHONPATH=/app:/app/backend \
    PYTHONUNBUFFERED=1 \
    MCP_TRANSPORT=stdio \
    CHROMA_PATH=/app/data/chroma \
    TASKS_DB_PATH=/app/data/tasks.db \
    EMBEDDINGS_PROVIDER=fastembed

WORKDIR /app/backend
EXPOSE 8000
# Render sets PORT. Local Docker and Compose use 8000.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
