FROM python:3.12-slim

WORKDIR /app

# Copy project and install
COPY pyproject.toml ./
COPY common/ ./common/
COPY service/ ./service/
COPY ingest/ ./ingest/
RUN pip install --no-cache-dir -e .

EXPOSE 8000

CMD ["uvicorn", "service.main:app", "--host", "0.0.0.0", "--port", "8000"]
