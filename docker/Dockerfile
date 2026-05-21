# ============================================================
# Dockerfile — FastAPI + Analytics Engine
# Multi-stage build para optimizar tamaño de imagen
# ============================================================

ARG PYTHON_VERSION=3.11

# ── Stage 1: Builder (instala dependencias) ──────────────
FROM python:${PYTHON_VERSION}-slim AS builder

WORKDIR /build

# Instalar dependencias del sistema necesarias para compilar
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip \
    && pip install --user --no-cache-dir -r requirements.txt \
    && pip install --user --no-cache-dir \
    pandas openpyxl matplotlib fpdf2 \
    scikit-learn sqlalchemy

# ── Stage 2: Production ──────────────────────────────────
FROM python:${PYTHON_VERSION}-slim AS production

# Variables de build
ARG BUILD_DATE
ARG PYTHON_VERSION

# Labels OCI estándar
LABEL org.opencontainers.image.title="Azaktilza Analytics API"
LABEL org.opencontainers.image.description="FastAPI + Analytics Engine para Camaronicultura"
LABEL org.opencontainers.image.version="1.0.0"
LABEL org.opencontainers.image.created="${BUILD_DATE}"

# Configuración de entorno
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app \
    PORT=8080 \
    ENVIRONMENT=production

WORKDIR /app

# Instalar dependencias del sistema mínimas para runtime
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/* \
    && addgroup --gid 1001 appgroup \
    && adduser --uid 1001 --gid 1001 --disabled-password --gecos "" appuser

# Copiar paquetes Python del stage builder
COPY --from=builder /root/.local /home/appuser/.local

# Copiar código de la aplicación
COPY --chown=appuser:appgroup . .

# Crear directorios necesarios con permisos correctos
RUN mkdir -p data/json reports/output backups logs \
    && chown -R appuser:appgroup /app

# Cambiar a usuario no-root (seguridad)
USER appuser

# PATH para paquetes de usuario
ENV PATH=/home/appuser/.local/bin:$PATH

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:${PORT}/health || exit 1

EXPOSE ${PORT}

# Inicializar DB y arrancar servidor
CMD ["sh", "-c", "python scripts/init_database.py && uvicorn main:app --host 0.0.0.0 --port ${PORT} --workers 2"]
