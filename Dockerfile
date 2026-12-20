FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml ./
COPY src/ ./src/
COPY db/ ./db/

RUN pip install --no-cache-dir .

EXPOSE 8000

CMD ["sh", "-c", "uvicorn --factory mylob.api.app:app_factory --host 0.0.0.0 --port ${PORT:-8000}"]
