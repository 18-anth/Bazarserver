# ============================================================

## Archivo: config/secrets_guide.md

## Descripción: Guía de configuración de secrets para GitHub Actions

## IMPORTANTE: Este archivo es solo documentación

## Los secrets reales se configuran en GitHub → Settings → Secrets

## CONFIGURAR EN: GitHub Repository → Settings → Secrets and variables → Actions

## 🔑 SECRETS REQUERIDOS POR WORKFLOW

### ── Analytics Pipeline (analytics_pipeline.yml) ──────────

### OPENAI_API_KEY → API Key de OpenAI para análisis IA

### SLACK_WEBHOOK_URL → URL webhook de Slack para notificaciones

### GCS_BUCKET_NAME → Nombre del bucket Google Cloud Storage

### GOOGLE_CLOUD_CREDENTIALS → JSON de cuenta de servicio GCP (base64)

### FIREBASE_CREDENTIALS → JSON de cuenta de servicio Firebase (base64)

### FIREBASE_DB_URL → URL de Firebase Realtime Database

### FIREBASE_PROJECT_ID → ID del proyecto Firebase

### COMPANY_NAME → Nombre de la empresa (ej: "Azaktilza S.A")

### SMTP_HOST → Host SMTP para emails (ej: smtp.gmail.com)

### SMTP_USER → Usuario SMTP

### SMTP_PASS → Contraseña SMTP

### NOTIFY_EMAIL → Email destinatario de reportes

### ── CI/CD Pipeline (ci_cd_pipeline.yml) ──────────────────

### GCR_SERVICE_NAME → Nombre del servicio Cloud Run

### GCP_REGION → Región GCP (ej: us-central1)

### SECRET_KEY → Clave secreta de la aplicación FastAPI

### ── Backup & Maintenance (backup_maintenance.yml) ─────────

### BACKUP_ENCRYPTION_KEY → Clave para cifrar backups

## 📝 CÓMO CONFIGURAR CREDENCIALES GCP EN BASE64

## 1. Descargar JSON de cuenta de servicio desde GCP Console

## 2. Codificar en base64

## cat service-account.json | base64 -w 0

## 3. Copiar el resultado y pegarlo como valor del secret

## 🔒 VARIABLES DE ENTORNO (no secrets) — GitHub Variables

## Ir a: Settings → Secrets and variables → Variables → New repository variable

## ENVIRONMENT → production | staging

## DEFAULT_REGION → us-central1

## PYTHON_VERSION → 3.11
