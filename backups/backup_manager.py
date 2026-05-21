"""
Módulo: backups/backup_manager.py
Descripción: Sistema de backup automatizado con compresión y cifrado opcional
             Soporta SQLite → GCS / local storage
Uso: python backups/backup_manager.py [--type sqlite|all]
"""

import os
import gzip
import shutil
import logging
import hashlib
import argparse
from datetime import datetime
from pathlib import Path

logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s | %(levelname)s | %(message)s')
logger = logging.getLogger(__name__)

DB_PATH = os.getenv("DB_PATH", "data/analytics.db")
BACKUP_DIR = os.getenv("BACKUP_DIR", "backups")
GCS_BUCKET = os.getenv("GCS_BUCKET", "")
TIMESTAMP = datetime.now().strftime("%Y%m%d_%H%M%S")


def compress_file(source: str, destination: str) -> None:
    """Comprime un archivo con gzip."""
    with open(source, "rb") as f_in:
        with gzip.open(destination, "wb", compresslevel=9) as f_out:
            shutil.copyfileobj(f_in, f_out)


def compute_checksum(filepath: str) -> str:
    """Calcula SHA-256 del archivo para verificación de integridad."""
    sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def backup_sqlite() -> str | None:
    """Crea backup comprimido de la base de datos SQLite."""
    source = Path(DB_PATH)
    if not source.exists():
        logger.warning(f"⚠️ DB no encontrada: {DB_PATH}")
        return None

    backup_path = os.path.join(BACKUP_DIR, f"analytics_{TIMESTAMP}.db.gz")
    Path(BACKUP_DIR).mkdir(parents=True, exist_ok=True)

    logger.info(f"🗄️ Creando backup de {source.name}...")
    compress_file(str(source), backup_path)

    checksum = compute_checksum(backup_path)
    size_mb = os.path.getsize(backup_path) / (1024 * 1024)

    # Guardar metadata del backup
    import json
    meta = {
        "timestamp": TIMESTAMP,
        "source": str(source),
        "backup_file": backup_path,
        "checksum_sha256": checksum,
        "size_mb": round(size_mb, 3),
        "compression": "gzip"
    }
    meta_path = backup_path.replace(".db.gz", "_meta.json")
    with open(meta_path, "w") as f:
        json.dump(meta, f, indent=2)

    logger.info(f"✅ Backup creado: {backup_path} ({size_mb:.2f} MB)")
    logger.info(f"   Checksum: {checksum[:16]}...")
    return backup_path


def upload_to_gcs(filepath: str) -> None:
    """Sube el backup a Google Cloud Storage."""
    if not GCS_BUCKET:
        logger.info("GCS_BUCKET no configurado. Omitiendo upload a GCS.")
        return

    try:
        from google.cloud import storage
        import json

        credentials_json = os.getenv("GOOGLE_CREDENTIALS", "")
        if credentials_json:
            import tempfile
            with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as tmp:
                tmp.write(credentials_json)
                tmp_path = tmp.name
            client = storage.Client.from_service_account_json(tmp_path)
            os.unlink(tmp_path)
        else:
            client = storage.Client()

        bucket = client.bucket(GCS_BUCKET)
        blob_name = f"backups/{Path(filepath).name}"
        blob = bucket.blob(blob_name)
        blob.upload_from_filename(filepath)

        logger.info(f"☁️ Subido a GCS: gs://{GCS_BUCKET}/{blob_name}")

    except ImportError:
        logger.warning("google-cloud-storage no instalado. Omitiendo upload.")
    except Exception as e:
        logger.error(f"❌ Error subiendo a GCS: {e}")
        raise


def cleanup_old_backups(max_files: int = 30) -> None:
    """Elimina backups locales más antiguos manteniendo solo los últimos N."""
    backup_dir = Path(BACKUP_DIR)
    backups = sorted(backup_dir.glob("analytics_*.db.gz"),
                     key=lambda p: p.stat().st_mtime)

    if len(backups) > max_files:
        to_delete = backups[:-max_files]
        for old_backup in to_delete:
            old_backup.unlink(missing_ok=True)
            meta = Path(str(old_backup).replace(".db.gz", "_meta.json"))
            meta.unlink(missing_ok=True)
            logger.info(f"🗑️ Eliminado backup antiguo: {old_backup.name}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Sistema de backup automatizado")
    parser.add_argument("--type", default="sqlite", choices=["sqlite", "all"])
    args = parser.parse_args()

    logger.info("=" * 60)
    logger.info("💾 SISTEMA DE BACKUP")
    logger.info("=" * 60)

    filepath = backup_sqlite()

    if filepath:
        upload_to_gcs(filepath)
        cleanup_old_backups()
        logger.info("✅ Proceso de backup completado")
    else:
        logger.warning("⚠️ No se realizó ningún backup")


if __name__ == "__main__":
    main()
