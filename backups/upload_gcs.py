"""
backups/upload_gcs.py
Subida de backups a Google Cloud Storage — Azaktilza S.A
Sube todos los archivos .gz del directorio de backups al bucket GCS configurado.
Variables de entorno:
  GCS_BUCKET_NAME         — nombre del bucket GCS
  GOOGLE_APPLICATION_CREDENTIALS — path a la clave JSON de servicio (o usa el JSON directamente)
  GOOGLE_CLOUD_CREDENTIALS — JSON de credenciales (alternativa para CI/CD)
  BACKUP_PREFIX           — prefijo dentro del bucket (default: "backups/analytics/")
"""

import json
import logging
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)

BUCKET_NAME = os.getenv("GCS_BUCKET_NAME", "")
BACKUP_DIR = os.getenv("BACKUP_DIR", "backups")
BACKUP_PREFIX = os.getenv("BACKUP_PREFIX", "backups/analytics/")
GOOGLE_CLOUD_CREDENTIALS = os.getenv("GOOGLE_CLOUD_CREDENTIALS", "")


def get_storage_client():
    """Inicializa y retorna el cliente de Google Cloud Storage."""
    from google.cloud import storage
    from google.oauth2 import service_account

    if GOOGLE_CLOUD_CREDENTIALS:
        # CI/CD: credenciales como JSON en variable de entorno
        creds_dict = json.loads(GOOGLE_CLOUD_CREDENTIALS)
        creds = service_account.Credentials.from_service_account_info(
            creds_dict,
            scopes=["https://www.googleapis.com/auth/cloud-platform"],
        )
        return storage.Client(credentials=creds, project=creds_dict.get("project_id"))

    # Local: usa GOOGLE_APPLICATION_CREDENTIALS o ADC
    return storage.Client()


def upload_backups() -> dict:
    """Sube todos los .gz del directorio de backups al bucket GCS."""
    if not BUCKET_NAME:
        logger.warning(
            "GCS_BUCKET_NAME no configurado. Omitiendo subida a GCS. "
            "Configura la variable de entorno para habilitar el backup en la nube."
        )
        return {"subidos": 0, "omitidos": 0, "errores": 0}

    backup_path = Path(BACKUP_DIR)
    if not backup_path.exists():
        logger.warning(f"Directorio de backups no existe: {BACKUP_DIR}")
        return {"subidos": 0, "omitidos": 0, "errores": 0}

    files_to_upload = list(backup_path.glob("*.gz")) + \
        list(backup_path.glob("*_meta.json"))
    if not files_to_upload:
        logger.info("No hay archivos de backup para subir.")
        return {"subidos": 0, "omitidos": 0, "errores": 0}

    try:
        client = get_storage_client()
        bucket = client.bucket(BUCKET_NAME)
    except Exception as e:
        logger.error(f"No se pudo conectar a GCS: {e}")
        return {"subidos": 0, "omitidos": 0, "errores": len(files_to_upload)}

    subidos = 0
    errores = 0

    for file_path in files_to_upload:
        blob_name = f"{BACKUP_PREFIX}{file_path.name}"
        blob = bucket.blob(blob_name)

        try:
            blob.upload_from_filename(str(file_path))
            size_kb = file_path.stat().st_size / 1024
            logger.info(
                f"✅ Subido: gs://{BUCKET_NAME}/{blob_name} ({size_kb:.1f} KB)")
            subidos += 1
        except Exception as e:
            logger.error(f"Error subiendo {file_path.name}: {e}")
            errores += 1

    result = {
        "ejecutado_en": datetime.now().isoformat(),
        "bucket": BUCKET_NAME,
        "prefix": BACKUP_PREFIX,
        "subidos": subidos,
        "errores": errores,
    }

    logger.info(f"Subida completada: {subidos} archivos, {errores} errores")
    return result


if __name__ == "__main__":
    logger.info("=== Iniciando subida de backups a GCS ===")
    result = upload_backups()
    logger.info(f"Resultado: {result}")
    logger.info("=== Proceso completado ===")
    # No falla el pipeline si GCS no está configurado
    sys.exit(0)
