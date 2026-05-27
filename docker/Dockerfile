FROM python:3.11-slim AS builder

WORKDIR /build

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    g++ \
    libffi-dev \
    libssl-dev \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copy and install requirements
# Copying requirements.txt separately from code means:
# - Docker caches this layer
# - Rebuilding after code changes doesn't re-install packages
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# ── Stage 2: Runtime ──────────────────────────────────────────────────────────
FROM python:3.11-slim

WORKDIR /app

# Install runtime-only system packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Install kubectl for the deploy.py task
RUN curl -LO "https://dl.k8s.io/release/$(curl -sL https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl" \
    && install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl \
    && rm kubectl

# Copy Python packages from builder stage
COPY --from=builder /root/.local /root/.local

# Copy project code
# Order matters: copy slow-changing files first (params), fast-changing last (scripts)
COPY params.yaml        .
COPY dvc.yaml           .
COPY data/scripts/      data/scripts/
COPY features/          features/
COPY training/scripts/  training/scripts/
COPY serving/           serving/
COPY monitoring/        monitoring/

# Add local Python packages to PATH
ENV PATH=/root/.local/bin:$PATH

# PYTHONPATH: allows imports like "from data.scripts.featurize import ..."
ENV PYTHONPATH=/app

# PYTHONUNBUFFERED: print statements appear immediately in logs
ENV PYTHONUNBUFFERED=1

# Default command — overridden by KubernetesPodOperator
CMD ["python", "--version"]
