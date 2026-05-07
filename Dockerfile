FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libpq-dev curl && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml .
RUN pip install --no-cache-dir -e .

# Install Playwright browsers (for JS-heavy pages)
RUN playwright install chromium --with-deps 2>/dev/null || true

COPY . .

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1
