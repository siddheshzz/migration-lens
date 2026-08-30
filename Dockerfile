FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy dependency files first (layer cache)
COPY pyproject.toml ./
COPY src/ ./src/

# Install package with SQL extras (no salesforce/watsonx in base image)
RUN pip install --no-cache-dir -e ".[sql]"

# Copy the rest of the application
COPY backend/ ./backend/
COPY configs/ ./configs/

EXPOSE 8000

CMD ["uvicorn", "backend.migration_lens_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
