# Deployed on Render's free tier (Docker web service, root directory `backend/`).
# Free instance: 512 MB RAM, 0.1 CPU, sleeps after 15 min idle. Peak memory measured ~280 MB,
# so keep a single uvicorn worker. A cold start (container + embedding model + index) is
# estimated at 1-1.5 min on 0.1 CPU. The disk is not persistent: data/aiddesk.db (the staff
# log) is wiped on every restart, sleep and redeploy. data/index/ is baked into the image.
# Render sets $PORT (10000 by default); 7860 is only the fallback for other hosts.
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Pre-download the embedding model into the image so a cold start doesn't download it (~65 MB).
# The cache lives in /app/.models, not the default /tmp/fastembed_cache, which Render does not
# keep from the build: the model was being fetched again on every start.
ENV FASTEMBED_CACHE_PATH=/app/.models
RUN python -c "from fastembed import TextEmbedding; TextEmbedding('BAAI/bge-small-en-v1.5')"
# From here on, never contact Hugging Face. The load check fails the build (not the live
# server) if the cached model is missing.
ENV HF_HUB_OFFLINE=1
RUN python -c "from fastembed import TextEmbedding; TextEmbedding('BAAI/bge-small-en-v1.5')"
# One ONNX Runtime thread: on 0.1 CPU, extra threads only compete for the same slice.
ENV OMP_NUM_THREADS=1 AIDDESK_EMBED_THREADS=1
ENV PORT=7860
EXPOSE 7860
CMD ["sh", "-c", "uvicorn aiddesk.api:app --host 0.0.0.0 --port ${PORT}"]
