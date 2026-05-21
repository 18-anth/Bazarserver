"""
python_engine/analytics/sales_analytics.py
Motor de analytics de ventas — Bazar & Papelería Nicole
Lee directamente de bazarnicole.db y genera KPIs completos.
"""

import json
import logging
import os
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from python_engine.database.connection import db_session

logger = logging.getLogger(__name__)

DAYS_RANGE = int(os.getenv("ANALYTICS_DAYS", "30"))
JSON_OUT = Path(os.getenv("JSON_OUTPUT_DIR", "dashboards"))


def load_sales(conn, days: int) -> pd.DataFrame:
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    query = """
        SELECT
            s.id            AS sale_id,
            s.date          AS date,
            s.total         AS total,
            st.name         AS store,
            si.product_id,
            si.quantity,
            si.price,
            (si.quantity * si.price) AS line_total,
            p.name          AS product_name,
            p.cost_price,
            (si.price - p.cost_price) AS unit_margin,
            c.name          AS category,
            pm.name         AS payment_method
        FROM sales s
        JOIN stores st ON st.id = s.store_id
        JOIN sale_items si ON si.sale_id = s.id
        JOIN products p ON p.id = si.product_id
        JOIN categories c ON c.id = p.category_id
        LEFT JOIN sale_payments sp ON sp.sale_id = s.id
        LEFT JOIN payment_methods pm ON pm.id = sp.method_id
        WHERE s.date >= ?
        ORDER BY s.date DESC
    """
    with conn:
        df = pd.read_sql_query(query, conn, params=(cutoff,))
    df["date"] = pd.to_datetime(df["date"])
    return df


def compute_kpis(df: pd.DataFrame) -> dict:
    """KPIs principales del período."""
    total_revenue = df.groupby("sale_id")["total"].first().sum()
    total_txn = df["sale_id"].nunique()
    ticket_prom = total_revenue / total_txn if total_txn else 0
    total_items = df["quantity"].sum()
    total_margin = (df["unit_margin"] * df["quantity"]).sum()
    margin_pct = (total_margin / total_revenue * 100) if total_revenue else 0

    return {
        "revenue_total": round(total_revenue, 2),
        "transacciones": int(total_txn),
        "ticket_promedio": round(ticket_prom, 2),
        "items_vendidos": int(total_items),
        "margen_total": round(total_margin, 2),
        "margen_porcentaje": round(margin_pct, 1),
    }


def compute_by_store(df: pd.DataFrame) -> list[dict]:
    grouped = (
        df.groupby(["store", "sale_id"])["total"]
        .first()
        .reset_index()
        .groupby("store")["total"]
        .agg(revenue="sum", transacciones="count")
        .reset_index()
        .sort_values("revenue", ascending=False)
    )
    return [
        {
            "local": r["store"],
            "revenue": round(r["revenue"], 2),
            "transacciones": int(r["transacciones"]),
        }
        for _, r in grouped.iterrows()
    ]


def compute_by_category(df: pd.DataFrame, top_n: int = 10) -> list[dict]:
    grouped = (
        df.groupby("category")
        .agg(
            revenue=("line_total", "sum"),
            items=("quantity", "sum"),
            transacciones=("sale_id", "nunique"),
        )
        .reset_index()
        .sort_values("revenue", ascending=False)
        .head(top_n)
    )
    return [
        {
            "categoria": r["category"],
            "revenue": round(r["revenue"], 2),
            "items": int(r["items"]),
            "transacciones": int(r["transacciones"]),
        }
        for _, r in grouped.iterrows()
    ]


def compute_top_products(df: pd.DataFrame, top_n: int = 15) -> list[dict]:
    grouped = (
        df.groupby(["product_id", "product_name", "category"])
        .agg(
            revenue=("line_total", "sum"),
            unidades=("quantity", "sum"),
            margen=("unit_margin", "mean"),
        )
        .reset_index()
        .sort_values("revenue", ascending=False)
        .head(top_n)
    )
    return [
        {
            "id": int(r["product_id"]),
            "nombre": r["product_name"],
            "categoria": r["category"],
            "revenue": round(r["revenue"], 2),
            "unidades": int(r["unidades"]),
            "margen_unitario": round(r["margen"], 2),
        }
        for _, r in grouped.iterrows()
    ]


def compute_daily_trend(df: pd.DataFrame) -> list[dict]:
    daily = (
        df.groupby(df["date"].dt.date)
        .agg(
            revenue=("line_total", "sum"),
            transacciones=("sale_id", "nunique"),
        )
        .reset_index()
        .sort_values("date")
    )
    return [
        {
            "fecha": str(r["date"]),
            "revenue": round(r["revenue"], 2),
            "transacciones": int(r["transacciones"]),
        }
        for _, r in daily.iterrows()
    ]


def compute_by_payment(df: pd.DataFrame) -> list[dict]:
    pm = (
        df.dropna(subset=["payment_method"])
        .groupby(["sale_id", "payment_method"])["total"]
        .first()
        .reset_index()
        .groupby("payment_method")["total"]
        .agg(revenue="sum", transacciones="count")
        .reset_index()
        .sort_values("revenue", ascending=False)
    )
    return [
        {
            "metodo": r["payment_method"],
            "revenue": round(r["revenue"], 2),
            "transacciones": int(r["transacciones"]),
        }
        for _, r in pm.iterrows()
    ]


def detect_slow_products(df: pd.DataFrame, threshold_units: int = 5) -> list[dict]:
    """Detecta productos de baja rotación en el período."""
    slow = (
        df.groupby(["product_id", "product_name", "category"])["quantity"]
        .sum()
        .reset_index()
        .query(f"quantity <= {threshold_units}")
        .sort_values("quantity")
    )
    return [
        {"id": int(r["product_id"]), "nombre": r["product_name"],
         "categoria": r["category"], "unidades_periodo": int(r["quantity"])}
        for _, r in slow.iterrows()
    ]


def run(days: int = DAYS_RANGE) -> dict:
    """Ejecuta el análisis completo y guarda el JSON de dashboard."""
    logger.info(f"Análisis de ventas — últimos {days} días")

    with db_session() as conn:
        df = load_sales(conn, days)

    if df.empty:
        logger.warning("Sin datos de ventas en el período.")
        return {}

    # Período anterior para comparación
    with db_session() as conn:
        df_prev = load_sales(conn, days * 2)
    df_prev = df_prev[df_prev["date"] < (
        datetime.now() - timedelta(days=days))]
    prev_kpis = compute_kpis(df_prev) if not df_prev.empty else {}

    kpis = compute_kpis(df)
    variacion_revenue = 0.0
    if prev_kpis.get("revenue_total"):
        variacion_revenue = round(
            (kpis["revenue_total"] - prev_kpis["revenue_total"])
            / prev_kpis["revenue_total"] * 100, 1
        )

    result = {
        "generado_en": datetime.now().isoformat(),
        "empresa": "Bazar & Papeleria Nicole",
        "periodo_dias": days,
        "kpis": kpis,
        "variacion_revenue_pct": variacion_revenue,
        "por_local": compute_by_store(df),
        "top_categorias": compute_by_category(df),
        "top_productos": compute_top_products(df),
        "tendencia_diaria": compute_daily_trend(df),
        "por_metodo_pago": compute_by_payment(df),
        "productos_lentos": detect_slow_products(df),
    }

    JSON_OUT.mkdir(parents=True, exist_ok=True)
    out_path = JSON_OUT / "sales_dashboard.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)

    logger.info(f"✅ sales_dashboard.json — Revenue: ${kpis['revenue_total']:,.2f} | "
                f"Txn: {kpis['transacciones']:,} | Margen: {kpis['margen_porcentaje']}%")
    return result


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s | %(levelname)s | %(message)s")
    run()
