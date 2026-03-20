# TAM STORE BOT - Multi-stage Dockerfile
# Python 3.11 + Node.js 18 for WhatsApp Order Telegram Bot

# ============================================
# Stage 1: Node.js Builder
# ============================================
FROM node:18-alpine AS node-builder

WORKDIR /app

# Copy Node.js package files
COPY package*.json ./

# Install Node.js dependencies
RUN npm ci --only=production

# ============================================
# Stage 2: Python Runtime with Node.js
# ============================================
FROM python:3.11-slim-bookworm

# Environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    NODE_ENV=production

# Install Node.js and system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    gnupg \
    ca-certificates \
    && mkdir -p /etc/apt/keyrings \
    && curl -fsSL https://deb.nodesource.com/gpgkey/nodesource-repo.gpg.key | gpg --dearmor -o /etc/apt/keyrings/nodesource.gpg \
    && echo "deb [signed-by=/etc/apt/keyrings/nodesource.gpg] https://deb.nodesource.com/node_18.x nodistro main" | tee /etc/apt/sources.list.d/nodesource.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends nodejs \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user for security
RUN groupadd -r botuser && useradd -r -g botuser botuser

# Set working directory
WORKDIR /app

# Copy Python requirements and install
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copy Node.js dependencies from builder
COPY --from=node-builder /app/node_modules ./node_modules

# Copy application source code
COPY --chown=botuser:botuser . .

# Create directories for persistent data
RUN mkdir -p /app/sessions /app/data /app/logs \
    && chown -R botuser:botuser /app/sessions /app/data /app/logs

# Remove unnecessary files
RUN rm -rf /app/.git /app/.github /app/__pycache__ /app/.pytest_cache \
    /app/jangan-di-commit /app/*.log 2>/dev/null || true

# Switch to non-root user
USER botuser

# Expose ports
# 3001 - WhatsApp Bridge WebSocket
# 8000 - Webhook Server
EXPOSE 3001 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Default command
CMD ["./start.sh"]
