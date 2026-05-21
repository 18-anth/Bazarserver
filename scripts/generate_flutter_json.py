"""
Script: generate_flutter_json.py
Descripción: Genera JSON optimizados para consumo de Flutter App
             Incluye métricas de dashboard, tendencias y KPIs en tiempo real
Uso: python scripts/generate_flutter_json.py
"""

import sqlite3
import json
import os
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

DB_PATH = os.getenv("DB_PATH", "data/analytics.db")
JSON_OUTPUT = os.getenv("JSON_OUTPUT", "data/json")


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def query_to_list(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> list[dict]:
    rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def save_json(data: Any, filename: str) -> None:
    Path(JSON_OUTPUT).mkdir(parents=True, exist_ok=True)
    path = os.path.join(JSON_OUTPUT, filename)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)
    logger.info(f"✅ Generado: {path}")


# ─────────────────────────────────────────
# 1. Dashboard principal (KPIs)
# ─────────────────────────────────────────
def generate_dashboard_kpis(conn: sqlite3.Connection) -> None:
    now = datetime.now()
    today = now.strftime("%Y-%m-%d")
    month_start = now.replace(day=1).strftime("%Y-%m-%d")
    year_start = now.replace(month=1, day=1).strftime("%Y-%m-%d")

    # Ventas hoy
    ventas_hoy = conn.execute(
        "SELECT COALESCE(SUM(total),0) as total, COUNT(*) as transacciones FROM ventas WHERE fecha_venta >= ?",
        (today,)
    ).fetchone()

    # Ventas este mes
    ventas_mes = conn.execute(
        "SELECT COALESCE(SUM(total),0) as total, COUNT(*) as transacciones FROM ventas WHERE fecha_venta >= ?",
        (month_start,)
    ).fetchone()

    # Ventas este año
    ventas_anio = conn.execute(
        "SELECT COALESCE(SUM(total),0) as total FROM ventas WHERE fecha_venta >= ?",
        (year_start,)
    ).fetchone()

    # Mes anterior para calcular crecimiento
    mes_anterior_start = (now.replace(day=1) - timedelta(days=1)
                          ).replace(day=1).strftime("%Y-%m-%d")
    ventas_mes_anterior = conn.execute(
        "SELECT COALESCE(SUM(total),0) as total FROM ventas WHERE fecha_venta >= ? AND fecha_venta < ?",
        (mes_anterior_start, month_start)
    ).fetchone()

    crecimiento = 0.0
    if ventas_mes_anterior["total"] > 0:
        crecimiento = (
            (ventas_mes["total"] - ventas_mes_anterior["total"]) / ventas_mes_anterior["total"]) * 100

    # Productos más vendidos (top 5)
    top_productos = query_to_list(conn, """
        SELECT p.nombre, p.categoria, SUM(v.cantidad) as unidades, SUM(v.total) as revenue
        FROM ventas v JOIN productos p ON v.producto_id = p.id
        WHERE v.fecha_venta >= ?
        GROUP BY p.id ORDER BY revenue DESC LIMIT 5
    """, (month_start,))

    dashboard = {
        "generated_at": now.isoformat(),
        "currency": "USD",
        "kpis": {
            "ventas_hoy": {
                "total": round(ventas_hoy["total"], 2),
                "transacciones": ventas_hoy["transacciones"],
                "label": "Ventas Hoy"
            },
            "ventas_mes": {
                "total": round(ventas_mes["total"], 2),
                "transacciones": ventas_mes["transacciones"],
                "crecimiento_pct": round(crecimiento, 2),
                "label": "Ventas del Mes"
            },
            "ventas_anuales": {
                "total": round(ventas_anio["total"], 2),
                "label": "Ventas del Año"
            }
        },
        "top_productos": top_productos,
        "last_updated": now.strftime("%Y-%m-%dT%H:%M:%SZ")
    }

    save_json(dashboard, "dashboard_kpis.json")


# ─────────────────────────────────────────
# 2. Tendencias de ventas (gráfico de líneas)
# ─────────────────────────────────────────
def generate_sales_trends(conn: sqlite3.Connection) -> None:
    # Últimos 30 días
    ventas_30d = query_to_list(conn, """
        SELECT DATE(fecha_venta) as fecha,
               COALESCE(SUM(total), 0) as total,
               COUNT(*) as transacciones
        FROM ventas
        WHERE fecha_venta >= DATE('now', '-30 days')
        GROUP BY DATE(fecha_venta)
        ORDER BY fecha ASC
    """)

    # Por categoría (último mes)
    por_categoria = query_to_list(conn, """
        SELECT p.categoria,
               COALESCE(SUM(v.total), 0) as total,
               COUNT(*) as transacciones
        FROM ventas v JOIN productos p ON v.producto_id = p.id
        WHERE v.fecha_venta >= DATE('now', '-30 days')
        GROUP BY p.categoria
        ORDER BY total DESC
    """)

    # Por región
    por_region = query_to_list(conn, """
        SELECT region,
               COALESCE(SUM(total), 0) as total,
               COUNT(*) as transacciones
        FROM ventas
        WHERE fecha_venta >= DATE('now', '-30 days')
        GROUP BY region
        ORDER BY total DESC
    """)

    # Tendencia mensual últimos 12 meses
    mensual = query_to_list(conn, """
        SELECT STRFTIME('%Y-%m', fecha_venta) as mes,
               COALESCE(SUM(total), 0) as total,
               COUNT(*) as transacciones
        FROM ventas
        WHERE fecha_venta >= DATE('now', '-12 months')
        GROUP BY STRFTIME('%Y-%m', fecha_venta)
        ORDER BY mes ASC
    """)

    trends = {
        "generated_at": datetime.now().isoformat(),
        "daily_last_30_days": ventas_30d,
        "by_category": por_categoria,
        "by_region": por_region,
        "monthly_last_12_months": mensual,
        "chart_config": {
            "primary_color": "#2196F3",
            "currency_symbol": "$",
            "date_format": "dd/MM"
        }
    }

    save_json(trends, "sales_trends.json")


# ─────────────────────────────────────────
# 3. Inventario en tiempo real
# ─────────────────────────────────────────
def generate_inventory_json(conn: sqlite3.Connection) -> None:
    inventario = query_to_list(conn, """
        SELECT p.codigo, p.nombre, p.categoria, p.precio, p.stock,
               CASE
                   WHEN p.stock = 0 THEN 'sin_stock'
                   WHEN p.stock < 20 THEN 'critico'
                   WHEN p.stock < 50 THEN 'bajo'
                   ELSE 'normal'
               END as estado_stock
        FROM productos p
        WHERE p.activo = 1
        ORDER BY p.stock ASC
    """)

    criticos = [p for p in inventario if p["estado_stock"]
                in ("critico", "sin_stock")]

    save_json({
        "generated_at": datetime.now().isoformat(),
        "total_productos": len(inventario),
        "alertas_criticas": len(criticos),
        "productos": inventario,
        "alertas": criticos
    }, "inventory_status.json")


# ─────────────────────────────────────────
# 4. Analytics por canal de venta
# ─────────────────────────────────────────
def generate_channel_analytics(conn: sqlite3.Connection) -> None:
    canales = query_to_list(conn, """
        SELECT canal,
               ROUND(SUM(total), 2) as revenue,
               COUNT(*) as transacciones,
               ROUND(AVG(total), 2) as ticket_promedio
        FROM ventas
        WHERE fecha_venta >= DATE('now', '-30 days')
        GROUP BY canal
        ORDER BY revenue DESC
    """)

    save_json({
        "generated_at": datetime.now().isoformat(),
        "periodo": "ultimos_30_dias",
        "canales": canales
    }, "channel_analytics.json")


# ─────────────────────────────────────────
# 5. Metadata de la app Flutter
# ─────────────────────────────────────────
def generate_app_metadata() -> None:
    meta = {
        "version": "1.0.0",
        "generated_at": datetime.now().isoformat(),
        "data_files": [
            {"key": "kpis", "file": "dashboard_kpis.json",
                "refresh_interval_minutes": 60},
            {"key": "trends", "file": "sales_trends.json",
                "refresh_interval_minutes": 360},
            {"key": "inventory", "file": "inventory_status.json",
                "refresh_interval_minutes": 30},
            {"key": "channels", "file": "channel_analytics.json",
                "refresh_interval_minutes": 120},
        ],
        "api_endpoints": {
            "base_url": os.getenv("API_BASE_URL", "https://api.azaktilza.com"),
            "health": "/health",
            "analytics": "/api/analytics"
        }
    }
    save_json(meta, "app_metadata.json")


def main() -> None:
    logger.info("=" * 60)
    logger.info("📱 GENERANDO JSON PARA FLUTTER")
    logger.info("=" * 60)

    if not Path(DB_PATH).exists():
        logger.error(f"❌ Base de datos no encontrada: {DB_PATH}")
        logger.info("Ejecuta primero: python scripts/init_database.py")
        raise FileNotFoundError(f"DB no encontrada: {DB_PATH}")

    conn = get_conn()
    try:
        generate_dashboard_kpis(conn)
        generate_sales_trends(conn)
        generate_inventory_json(conn)
        generate_channel_analytics(conn)
        generate_app_metadata()
        logger.info("✅ Todos los JSONs generados correctamente")
    except Exception as e:
        logger.error(f"❌ Error: {e}")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
