FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy shared library first
COPY services/shared /app/shared
RUN pip install -e /app/shared

# Copy service requirements and install
COPY services/legislative-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy service code
COPY services/legislative-service/app /app/app

ENV PYTHONPATH="/app:${PYTHONPATH}"
ENV SERVICE_NAME="legislative-service"

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
