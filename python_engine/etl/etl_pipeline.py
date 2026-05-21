"""
python_engine/etl/etl_pipeline.py
Limpieza, normalización y detección de anomalías — bazarnicole.db
Pre-procesa los datos para garantizar calidad antes de analytics.
"""

import json
import logging
import os
from datetime import datetime
from pathlib import Path

import pandas as pd

from python_engine.database.connection import db_session

logger = logging.getLogger(__name__)
JSON_OUT = Path(os.getenv("JSON_OUTPUT_DIR", "dashboards"))


def check_orphan_sale_items() -> list[dict]:
    with db_session() as conn:
        df = pd.read_sql_query("""
            SELECT si.id, si.sale_id
            FROM sale_items si
            LEFT JOIN sales s ON si.sale_id = s.id
            WHERE s.id IS NULL
        """, conn)
    return df.to_dict("records")


def check_negative_totals() -> list[dict]:
    with db_session() as conn:
        df = pd.read_sql_query("""
            SELECT id, total, date
            FROM sales
            WHERE total < 0
        """, conn)
    return df.to_dict("records")


def check_zero_price_items() -> list[dict]:
    with db_session() as conn:
        df = pd.read_sql_query("""
            SELECT si.id, si.product_id, si.price AS unit_price, p.name
            FROM sale_items si
            JOIN products p ON si.product_id = p.id
            WHERE si.price = 0 OR si.price IS NULL
            LIMIT 100
        """, conn)
    return df.to_dict("records")


def outlier_revenue_days() -> list[dict]:
    """Días cuyo revenue es >3 desviaciones estándar de la media."""
    with db_session() as conn:
        df = pd.read_sql_query("""
            SELECT date(date) AS day, SUM(total) AS revenue
            FROM sales
            GROUP BY day
        """, conn)
    if df.empty:
        return []
    mu, sigma = df["revenue"].mean(), df["revenue"].std()
    return df[df["revenue"].abs() > mu + 3 * sigma].to_dict("records")


def check_negative_stock() -> list[dict]:
    with db_session() as conn:
        df = pd.read_sql_query("""
            SELECT i.id, i.product_id, p.name, i.stock AS quantity, i.store_id
            FROM inventory i
            JOIN products p ON i.product_id = p.id
            WHERE i.stock < 0
        """, conn)
    return df.to_dict("records")


def run() -> dict:
    logger.info("Ejecutando ETL y validación de calidad de datos...")

    orphans = check_orphan_sale_items()
    neg_totals = check_negative_totals()
    zero_price = check_zero_price_items()
    outlier_days = outlier_revenue_days()
    neg_stock = check_negative_stock()

    total_issues = sum([
        len(orphans), len(neg_totals), len(zero_price),
        len(outlier_days), len(neg_stock),
    ])

    calidad = "BUENA" if total_issues == 0 else (
        "ADVERTENCIA" if total_issues < 10 else "CRITICA")

    result = {
        "generado_en": datetime.now().isoformat(),
        "calidad_datos": calidad,
        "total_problemas": total_issues,
        "detalle": {
            "sale_items_huerfanos":  len(orphans),
            "ventas_totales_negativos": len(neg_totals),
            "items_precio_cero":     len(zero_price),
            "dias_revenue_outlier":  len(outlier_days),
            "stock_negativo":        len(neg_stock),
        },
        "ejemplos": {
            "orphans":       orphans[:5],
            "neg_totals":    neg_totals[:5],
            "zero_price":    zero_price[:5],
            "outlier_days":  outlier_days[:5],
            "neg_stock":     neg_stock[:5],
        },
    }

    JSON_OUT.mkdir(parents=True, exist_ok=True)
    out = JSON_OUT / "etl_report.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)

    logger.info(
        f"✅ ETL completado — Calidad: {calidad} | Problemas: {total_issues}")
    return result


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s | %(levelname)s | %(message)s")
    run()
