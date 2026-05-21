"""
scripts/clean_old_logs.py
Limpieza de logs y archivos temporales — Azaktilza S.A
Elimina backups, reportes y logs antiguos según política de retención.
"""

import logging
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)

# Configuración de retención por directorio (días)
RETENTION_POLICIES = {
    "reports/output": int(os.getenv("REPORTS_RETENTION_DAYS", "30")),
    "backups": int(os.getenv("BACKUPS_RETENTION_DAYS", "7")),
    "logs": int(os.getenv("LOGS_RETENTION_DAYS", "14")),
}

# Extensiones que se pueden limpiar de forma segura
SAFE_EXTENSIONS = {".csv", ".pdf", ".txt", ".json", ".log", ".gz"}


def clean_directory(directory: str, retention_days: int) -> dict:
    """Elimina archivos en el directorio que superen la retención configurada."""
    path = Path(directory)
    if not path.exists():
        logger.debug(f"Directorio no existe, omitiendo: {directory}")
        return {"directorio": directory, "eliminados": 0, "liberado_bytes": 0}

    cutoff = datetime.now() - timedelta(days=retention_days)
    eliminados = 0
    liberado = 0

    for file in path.iterdir():
        if not file.is_file():
            continue
        if file.suffix.lower() not in SAFE_EXTENSIONS:
            continue

        try:
            mtime = datetime.fromtimestamp(file.stat().st_mtime)
            if mtime < cutoff:
                size = file.stat().st_size
                file.unlink()
                eliminados += 1
                liberado += size
                logger.info(
                    f"  Eliminado: {file.name} "
                    f"(modificado: {mtime.strftime('%Y-%m-%d')}, "
                    f"tamaño: {size / 1024:.1f} KB)"
                )
        except OSError as e:
            logger.warning(f"  No se pudo eliminar {file.name}: {e}")

    return {
        "directorio": directory,
        "eliminados": eliminados,
        "liberado_bytes": liberado,
    }


def run() -> None:
    """Ejecuta la limpieza en todos los directorios configurados."""
    logger.info("=== Iniciando limpieza de archivos y logs ===")

    total_eliminados = 0
    total_liberado = 0

    for directory, days in RETENTION_POLICIES.items():
        logger.info(f"Limpiando '{directory}' (retención: {days} días)...")
        result = clean_directory(directory, days)
        total_eliminados += result["eliminados"]
        total_liberado += result["liberado_bytes"]
        logger.info(
            f"  -> {result['eliminados']} archivos eliminados, "
            f"{result['liberado_bytes'] / 1024:.1f} KB liberados"
        )

    logger.info("=================================================")
    logger.info(f"Total eliminados: {total_eliminados} archivos")
    logger.info(f"Total liberado: {total_liberado / (1024 * 1024):.2f} MB")
    logger.info("=== Limpieza completada ===")


if __name__ == "__main__":
    run()
    sys.exit(0)
