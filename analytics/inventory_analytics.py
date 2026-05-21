"""
analytics/inventory_analytics.py
Análisis de inventario — Azaktilza S.A
Genera KPIs de inventario, alertas de stock bajo y rotación de productos.
"""

import json
import logging
import os
import sqlite3
from datetime import datetime
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)

DB_PATH = os.getenv("DB_PATH", "data/analytics.db")
JSON_OUT = os.getenv("JSON_OUTPUT_DIR", "data/json")
REPORT_OUT = os.getenv("REPORT_OUTPUT_DIR", "reports/output")
STOCK_ALERT_THRESHOLD = int(os.getenv("STOCK_ALERT_THRESHOLD", "20"))


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def analyze_inventory() -> dict:
    """Genera análisis completo del inventario actual."""
    conn = get_connection()
    try:
        cursor = conn.cursor()

        # ── Inventario general ──
        cursor.execute("""
            SELECT
                p.id,
                p.nombre,
                p.categoria,
                p.precio_unitario,
                i.cantidad_actual,
                i.cantidad_minima,
                i.cantidad_maxima,
                i.ultima_actualizacion,
                (i.cantidad_actual * p.precio_unitario) AS valor_inventario,
                CASE
                    WHEN i.cantidad_actual <= i.cantidad_minima THEN 'CRITICO'
                    WHEN i.cantidad_actual <= (i.cantidad_minima * 1.5) THEN 'BAJO'
                    WHEN i.cantidad_actual >= i.cantidad_maxima THEN 'EXCESO'
                    ELSE 'NORMAL'
                END AS estado_stock
            FROM inventario i
            JOIN productos p ON p.id = i.producto_id
            ORDER BY estado_stock, p.categoria
        """)
        rows = [dict(r) for r in cursor.fetchall()]

        # ── KPIs de inventario ──
        total_valor = sum(r["valor_inventario"] for r in rows)
        total_productos = len(rows)
        criticos = [r for r in rows if r["estado_stock"] == "CRITICO"]
        bajos = [r for r in rows if r["estado_stock"] == "BAJO"]
        exceso = [r for r in rows if r["estado_stock"] == "EXCESO"]

        # ── Valor por categoría ──
        cat_valor: dict = {}
        for r in rows:
            cat = r["categoria"]
            cat_valor.setdefault(cat, {"valor": 0.0, "productos": 0})
            cat_valor[cat]["valor"] += r["valor_inventario"]
            cat_valor[cat]["productos"] += 1

        categorias = [
            {"categoria": k, "valor": round(
                v["valor"], 2), "productos": v["productos"]}
            for k, v in sorted(cat_valor.items(), key=lambda x: -x[1]["valor"])
        ]

        # ── Rotación: ventas últimos 30 días por producto ──
        cursor.execute("""
            SELECT
                producto_id,
                SUM(cantidad) AS unidades_vendidas
            FROM ventas
            WHERE fecha >= date('now', '-30 days')
            GROUP BY producto_id
        """)
        ventas_map = {r["producto_id"]: r["unidades_vendidas"]
                      for r in cursor.fetchall()}

        rotacion = []
        for r in rows:
            unidades = ventas_map.get(r["id"], 0)
            dias_stock = (
                round(r["cantidad_actual"] / unidades * 30, 1)
                if unidades > 0
                else None
            )
            rotacion.append({
                "id": r["id"],
                "nombre": r["nombre"],
                "categoria": r["categoria"],
                "cantidad_actual": r["cantidad_actual"],
                "unidades_vendidas_30d": unidades,
                "dias_stock_estimado": dias_stock,
            })

        result = {
            "generado_en": datetime.now().isoformat(),
            "kpis": {
                "total_productos": total_productos,
                "valor_total_inventario": round(total_valor, 2),
                "productos_criticos": len(criticos),
                "productos_stock_bajo": len(bajos),
                "productos_exceso": len(exceso),
                "productos_normales": total_productos - len(criticos) - len(bajos) - len(exceso),
            },
            "alertas": {
                "criticos": [
                    {"nombre": r["nombre"], "categoria": r["categoria"],
                     "cantidad_actual": r["cantidad_actual"], "minimo": r["cantidad_minima"]}
                    for r in criticos
                ],
                "stock_bajo": [
                    {"nombre": r["nombre"], "categoria": r["categoria"],
                     "cantidad_actual": r["cantidad_actual"], "minimo": r["cantidad_minima"]}
                    for r in bajos
                ],
            },
            "valor_por_categoria": categorias,
            "rotacion_productos": rotacion,
            "inventario_detalle": [
                {
                    "id": r["id"],
                    "nombre": r["nombre"],
                    "categoria": r["categoria"],
                    "precio_unitario": r["precio_unitario"],
                    "cantidad_actual": r["cantidad_actual"],
                    "cantidad_minima": r["cantidad_minima"],
                    "cantidad_maxima": r["cantidad_maxima"],
                    "valor_inventario": round(r["valor_inventario"], 2),
                    "estado_stock": r["estado_stock"],
                }
                for r in rows
            ],
        }

        return result

    finally:
        conn.close()


def save_results(data: dict) -> None:
    """Guarda los resultados en JSON (para Flutter y workflows)."""
    Path(JSON_OUT).mkdir(parents=True, exist_ok=True)
    Path(REPORT_OUT).mkdir(parents=True, exist_ok=True)

    json_path = os.path.join(JSON_OUT, "inventory_analytics.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)
    logger.info(f"✅ JSON guardado: {json_path}")

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = os.path.join(REPORT_OUT, f"inventario_analytics_{ts}.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)
    logger.info(f"✅ Reporte guardado: {report_path}")


if __name__ == "__main__":
    logger.info("=== Iniciando análisis de inventario ===")
    data = analyze_inventory()

    kpis = data["kpis"]
    logger.info(f"Total productos: {kpis['total_productos']}")
    logger.info(
        f"Valor total inventario: ${kpis['valor_total_inventario']:,.2f}")
    logger.info(f"Productos críticos: {kpis['productos_criticos']}")
    logger.info(f"Productos stock bajo: {kpis['productos_stock_bajo']}")

    save_results(data)
    logger.info("=== Análisis de inventario completado ===")
