FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# after COPY . /app
COPY . /app

# normalize EOLs and set exec bit
RUN sed -i 's/\r$//' /app/entrypoint.sh && chmod +x /app/entrypoint.sh

RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

ENV APP_MODULE=misp_api.main:app \
    APP_FILE=misp_api/main.py \
    PORT=8000 \
    WORKERS=2 \
    THREADS=2 \
    TIMEOUT=60

EXPOSE 8000
RUN chmod +x /app/entrypoint.sh
ENTRYPOINT ["/app/entrypoint.sh"]
