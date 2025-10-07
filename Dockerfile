# Multi-stage build for BeAI Django Application
FROM python:3.12-slim as builder

WORKDIR /app

# Install system dependencies for building
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt .

# Build wheels
RUN pip wheel --no-cache-dir --no-deps --wheel-dir /app/wheels -r requirements.txt

# Final stage
FROM python:3.12-slim

WORKDIR /app

# Install runtime dependencies
RUN apt-get update && apt-get install -y \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

# Copy wheels from builder and install
COPY --from=builder /app/wheels /wheels
RUN pip install --no-cache /wheels/*

# Copy project files
COPY src/ /app/

# Create necessary directories
RUN mkdir -p /app/media /app/staticfiles /app/logs

# Note: collectstatic is run during deployment, not during build
# This ensures it has access to environment variables and proper settings

# Create non-root user for security
RUN useradd -m -u 1000 django && \
    chown -R django:django /app

USER django

EXPOSE 8000

# Use gunicorn for production
CMD ["gunicorn", "--chdir", "/app/beai", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "300", "--access-logfile", "-", "--error-logfile", "-", "core.wsgi:application"]
