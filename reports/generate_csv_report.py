"""
Módulo: reports/generate_csv_report.py
Descripción: Genera reportes CSV profesionales de ventas, productos y analytics
Uso: python reports/generate_csv_report.py
"""

import os
import sqlite3
import logging
import csv
from datetime import datetime
from pathlib import Path

import pandas as pd

logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s | %(levelname)s | %(message)s')
logger = logging.getLogger(__name__)

OUTPUT_DIR = os.getenv("OUTPUT_DIR", "reports/output")
DB_PATH = os.getenv("DB_PATH", "data/analytics.db")
REPORT_DATE = datetime.now().strftime("%Y%m%d_%H%M%S")


def get_conn() -> sqlite3.Connection:
    return sqlite3.connect(DB_PATH)


def generate_sales_report() -> str:
    """Reporte detallado de ventas."""
    conn = get_conn()
    df = pd.read_sql_query("""
        SELECT
            v.id,
            DATE(v.fecha_venta) as fecha,
            p.codigo as producto_codigo,
            p.nombre as producto,
            p.categoria,
            v.cantidad,
            v.precio_unitario,
            v.total,
            v.cliente,
            v.region,
            v.canal
        FROM ventas v
        JOIN productos p ON v.producto_id = p.id
        WHERE v.fecha_venta >= DATE('now', '-30 days')
        ORDER BY v.fecha_venta DESC
    """, conn)
    conn.close()

    filename = os.path.join(OUTPUT_DIR, f"ventas_{REPORT_DATE}.csv")
    df.to_csv(filename, index=False, encoding="utf-8-sig", float_format="%.2f")
    logger.info(f"✅ Reporte de ventas: {filename} ({len(df)} registros)")
    return filename


def generate_inventory_report() -> str:
    """Reporte de inventario con alertas."""
    conn = get_conn()
    df = pd.read_sql_query("""
        SELECT
            codigo, nombre, categoria, precio, stock,
            CASE
                WHEN stock = 0 THEN 'SIN STOCK'
                WHEN stock < 20 THEN 'CRÍTICO'
                WHEN stock < 50 THEN 'BAJO'
                ELSE 'NORMAL'
            END as estado,
            precio * stock as valor_inventario
        FROM productos
        WHERE activo = 1
        ORDER BY stock ASC
    """, conn)
    conn.close()

    filename = os.path.join(OUTPUT_DIR, f"inventario_{REPORT_DATE}.csv")
    df.to_csv(filename, index=False, encoding="utf-8-sig", float_format="%.2f")
    logger.info(f"✅ Reporte de inventario: {filename}")
    return filename


def generate_summary_report() -> str:
    """Reporte resumen ejecutivo en CSV."""
    conn = get_conn()

    # Resumen por categoría y mes
    df = pd.read_sql_query("""
        SELECT
            STRFTIME('%Y-%m', v.fecha_venta) as mes,
            p.categoria,
            COUNT(*) as transacciones,
            SUM(v.cantidad) as unidades_vendidas,
            ROUND(SUM(v.total), 2) as revenue,
            ROUND(AVG(v.total), 2) as ticket_promedio
        FROM ventas v
        JOIN productos p ON v.producto_id = p.id
        GROUP BY STRFTIME('%Y-%m', v.fecha_venta), p.categoria
        ORDER BY mes DESC, revenue DESC
    """, conn)
    conn.close()

    filename = os.path.join(OUTPUT_DIR, f"resumen_ejecutivo_{REPORT_DATE}.csv")
    df.to_csv(filename, index=False, encoding="utf-8-sig", float_format="%.2f")
    logger.info(f"✅ Resumen ejecutivo: {filename}")
    return filename


def main() -> None:
    logger.info("=" * 60)
    logger.info("📊 GENERANDO REPORTES CSV")
    logger.info("=" * 60)

    Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)

    if not Path(DB_PATH).exists():
        logger.error(f"❌ DB no encontrada: {DB_PATH}")
        raise FileNotFoundError(DB_PATH)

    files = []
    files.append(generate_sales_report())
    files.append(generate_inventory_report())
    files.append(generate_summary_report())

    logger.info(f"✅ {len(files)} reportes CSV generados en: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
