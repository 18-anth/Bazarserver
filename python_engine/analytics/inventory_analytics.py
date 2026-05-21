"""
python_engine/analytics/inventory_analytics.py
Analytics de inventario multi-local — Bazar & Papelería Nicole
"""

import json
import logging
import os
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from python_engine.database.connection import db_session

logger = logging.getLogger(__name__)
JSON_OUT = Path(os.getenv("JSON_OUTPUT_DIR", "dashboards"))
LOW_STOCK_THRESHOLD = int(os.getenv("LOW_STOCK_THRESHOLD", "5"))


def run() -> dict:
    logger.info("Análisis de inventario multi-local")

    with db_session() as conn:
        df_inv = pd.read_sql_query("""
            SELECT
                i.product_id,
                i.stock,
                st.name     AS store,
                p.name      AS product_name,
                p.price,
                p.cost_price,
                (i.stock * p.cost_price) AS valor_inventario,
                c.name      AS category
            FROM inventory i
            JOIN stores st  ON st.id = i.store_id
            JOIN products p ON p.id  = i.product_id
            JOIN categories c ON c.id = p.category_id
        """, conn)

        # Ventas últimos 30 días por producto para calcular rotación
        cutoff = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
        df_sales = pd.read_sql_query("""
            SELECT si.product_id, SUM(si.quantity) AS vendidos_30d
            FROM sale_items si
            JOIN sales s ON s.id = si.sale_id
            WHERE s.date >= ?
            GROUP BY si.product_id
        """, conn, params=(cutoff,))

    df = df_inv.merge(df_sales, on="product_id", how="left")
    df["vendidos_30d"] = df["vendidos_30d"].fillna(0).astype(int)
    df["dias_stock"] = df.apply(
        lambda r: round(r["stock"] / r["vendidos_30d"] * 30, 1)
        if r["vendidos_30d"] > 0 else None, axis=1
    )

    # KPIs globales
    valor_total = df["valor_inventario"].sum()
    total_skus = df["product_id"].nunique()
    sin_stock = df[df["stock"] == 0]["product_id"].nunique()
    stock_bajo = df[(df["stock"] > 0) & (
        df["stock"] <= LOW_STOCK_THRESHOLD)]["product_id"].nunique()

    # Por local
    por_local = (
        df.groupby("store")
        .agg(
            valor=("valor_inventario", "sum"),
            productos=("product_id", "nunique"),
            stock_total=("stock", "sum"),
        )
        .reset_index()
        .sort_values("valor", ascending=False)
    )

    # Por categoría
    por_categoria = (
        df.groupby("category")
        .agg(
            valor=("valor_inventario", "sum"),
            stock=("stock", "sum"),
            skus=("product_id", "nunique"),
        )
        .reset_index()
        .sort_values("valor", ascending=False)
        .head(15)
    )

    # Alertas
    sin_stock_list = (
        df[df["stock"] == 0][["product_id", "product_name", "category", "store"]]
        .drop_duplicates()
        .to_dict("records")
    )
    bajo_stock_list = (
        df[(df["stock"] > 0) & (df["stock"] <= LOW_STOCK_THRESHOLD)]
        [["product_id", "product_name", "category", "store", "stock"]]
        .sort_values("stock")
        .to_dict("records")
    )

    # Top margen
    df["margen_unitario"] = df["price"] - df["cost_price"]
    top_margen = (
        df.groupby(["product_id", "product_name", "category"])
        .agg(margen=("margen_unitario", "mean"), stock=("stock", "sum"))
        .reset_index()
        .sort_values("margen", ascending=False)
        .head(10)
        .to_dict("records")
    )

    result = {
        "generado_en": datetime.now().isoformat(),
        "empresa": "Bazar & Papeleria Nicole",
        "kpis": {
            "valor_total_inventario": round(valor_total, 2),
            "total_skus": int(total_skus),
            "sin_stock": int(sin_stock),
            "stock_bajo": int(stock_bajo),
        },
        "por_local": [
            {"local": r["store"], "valor": round(r["valor"], 2),
             "productos": int(r["productos"]), "stock_total": int(r["stock_total"])}
            for _, r in por_local.iterrows()
        ],
        "por_categoria": [
            {"categoria": r["category"], "valor": round(r["valor"], 2),
             "stock": int(r["stock"]), "skus": int(r["skus"])}
            for _, r in por_categoria.iterrows()
        ],
        "alertas_sin_stock": sin_stock_list,
        "alertas_stock_bajo": bajo_stock_list,
        "top_margen": [
            {"id": int(r["product_id"]), "nombre": r["product_name"],
             "categoria": r["category"], "margen": round(r["margen"], 2),
             "stock": int(r["stock"])}
            for r in top_margen
        ],
    }

    JSON_OUT.mkdir(parents=True, exist_ok=True)
    out_path = JSON_OUT / "inventory_dashboard.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)

    logger.info(
        f"✅ inventory_dashboard.json — Valor: ${valor_total:,.2f} | "
        f"Sin stock: {sin_stock} | Stock bajo: {stock_bajo}"
    )
    return result


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s | %(levelname)s | %(message)s")
    run()
