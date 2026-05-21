"""
scripts/optimize_database.py
Optimización y mantenimiento de la base de datos SQLite — Azaktilza S.A
Ejecuta VACUUM, ANALYZE, limpia registros obsoletos y genera estadísticas.
"""

import logging
import os
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)

DB_PATH = os.getenv("DB_PATH", "data/analytics.db")
RETENTION_DAYS = int(os.getenv("LOG_RETENTION_DAYS", "90"))
CACHE_RETENTION_DAYS = int(os.getenv("CACHE_RETENTION_DAYS", "30"))


def get_db_size(path: str) -> float:
    """Retorna tamaño del archivo en MB."""
    return Path(path).stat().st_size / (1024 * 1024) if Path(path).exists() else 0.0


def optimize(db_path: str = DB_PATH) -> dict:
    """Ejecuta rutina completa de optimización."""
    size_before = get_db_size(db_path)
    logger.info(f"Tamaño inicial: {size_before:.2f} MB")

    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()

        # Configurar WAL y pragmas de rendimiento
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA synchronous=NORMAL")
        cur.execute("PRAGMA cache_size=-65536")
        cur.execute("PRAGMA temp_store=MEMORY")
        conn.commit()

        # Limpiar logs obsoletos
        cutoff_logs = (datetime.now() - timedelta(days=RETENTION_DAYS)).isoformat()
        cur.execute("DELETE FROM system_logs WHERE created_at < ?", (cutoff_logs,))
        logs_eliminados = cur.rowcount
        logger.info(f"Logs eliminados (>{RETENTION_DAYS} dias): {logs_eliminados}")

        # Limpiar cache obsoleto
        cutoff_cache = (datetime.now() - timedelta(days=CACHE_RETENTION_DAYS)).isoformat()
        cur.execute("DELETE FROM analytics_cache WHERE created_at < ?", (cutoff_cache,))
        cache_eliminados = cur.rowcount
        logger.info(f"Cache eliminado (>{CACHE_RETENTION_DAYS} dias): {cache_eliminados}")

        conn.commit()

        # ANALYZE — actualiza estadísticas del query planner
        logger.info("Ejecutando ANALYZE...")
        cur.execute("ANALYZE")

        # VACUUM — compacta la BD y recupera espacio
        logger.info("Ejecutando VACUUM...")
        conn.execute("VACUUM")

        # Estadísticas finales
        cur.execute("SELECT COUNT(*) FROM ventas")
        total_ventas = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM productos")
        total_productos = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM system_logs")
        total_logs = cur.fetchone()[0]

        size_after = get_db_size(db_path)
        espacio_recuperado = size_before - size_after

        result = {
            "ejecutado_en": datetime.now().isoformat(),
            "tamano_antes_mb": round(size_before, 3),
            "tamano_despues_mb": round(size_after, 3),
            "espacio_recuperado_mb": round(espacio_recuperado, 3),
            "logs_eliminados": logs_eliminados,
            "cache_eliminados": cache_eliminados,
            "estadisticas": {
                "total_ventas": total_ventas,
                "total_productos": total_productos,
                "total_logs": total_logs,
            },
        }

        logger.info(f"Tamaño final: {size_after:.2f} MB")
        logger.info(f"Espacio recuperado: {espacio_recuperado:.3f} MB")
        return result

    finally:
        conn.close()


if __name__ == "__main__":
    logger.info("=== Iniciando optimización de base de datos ===")
    stats = optimize()
    logger.info(f"✅ Optimización completada")
    logger.info(f"  Ventas en BD: {stats['estadisticas']['total_ventas']:,}")
    logger.info(f"  Espacio recuperado: {stats['espacio_recuperado_mb']:.3f} MB")
    logger.info("=== Optimización completada ===")
