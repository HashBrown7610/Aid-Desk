# Works on Hugging Face Spaces (Docker SDK, free CPU tier), Render, Railway, Fly.io.
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Pre-download the embedding model into the image so cold starts are fast
RUN python -c "from fastembed import TextEmbedding; TextEmbedding('BAAI/bge-small-en-v1.5')"
ENV PORT=7860
EXPOSE 7860
CMD ["sh", "-c", "uvicorn aiddesk.api:app --host 0.0.0.0 --port ${PORT}"]
