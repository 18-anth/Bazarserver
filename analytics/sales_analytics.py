"""
Módulo: analytics/sales_analytics.py
Descripción: Motor de análisis de ventas con Pandas
             Genera estadísticas, tendencias y predicciones básicas
Uso: python analytics/sales_analytics.py
"""

import sqlite3
import os
import json
import logging
import warnings
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(name)s | %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

DB_PATH = os.getenv("DB_PATH", "data/analytics.db")
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "reports/output")
ENVIRONMENT = os.getenv("ENVIRONMENT", "production")


def load_data(db_path: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Carga datos de ventas y productos desde SQLite."""
    conn = sqlite3.connect(db_path)
    try:
        ventas_df = pd.read_sql_query("""
            SELECT v.*, p.nombre AS producto_nombre, p.categoria
            FROM ventas v
            JOIN productos p ON v.producto_id = p.id
            ORDER BY v.fecha_venta ASC
        """, conn, parse_dates=["fecha_venta", "created_at"])

        productos_df = pd.read_sql_query(
            "SELECT * FROM productos WHERE activo = 1", conn
        )

        logger.info(f"📊 Ventas cargadas: {len(ventas_df):,} registros")
        logger.info(f"📦 Productos activos: {len(productos_df):,}")
        return ventas_df, productos_df
    finally:
        conn.close()


def compute_summary(df: pd.DataFrame) -> dict:
    """Resumen estadístico general."""
    now = datetime.now()
    month_start = now.replace(day=1)

    df_mes = df[df["fecha_venta"] >= month_start]
    df_semana = df[df["fecha_venta"] >= now - timedelta(days=7)]
    df_hoy = df[df["fecha_venta"].dt.date == now.date()]

    return {
        "periodo_analizado": {
            "inicio": df["fecha_venta"].min().isoformat(),
            "fin": df["fecha_venta"].max().isoformat(),
            "dias": (df["fecha_venta"].max() - df["fecha_venta"].min()).days
        },
        "totales": {
            "ingresos_totales": round(df["total"].sum(), 2),
            "transacciones_totales": len(df),
            "ticket_promedio": round(df["total"].mean(), 2),
            "ticket_maximo": round(df["total"].max(), 2),
            "ticket_minimo": round(df["total"].min(), 2),
        },
        "periodo_actual": {
            "ventas_hoy": round(df_hoy["total"].sum(), 2),
            "transacciones_hoy": len(df_hoy),
            "ventas_semana": round(df_semana["total"].sum(), 2),
            "ventas_mes": round(df_mes["total"].sum(), 2),
            "transacciones_mes": len(df_mes)
        }
    }


def compute_by_category(df: pd.DataFrame) -> list[dict]:
    """Análisis por categoría de producto."""
    by_cat = df.groupby("categoria").agg(
        revenue=("total", "sum"),
        transacciones=("id", "count"),
        ticket_promedio=("total", "mean"),
        unidades=("cantidad", "sum")
    ).reset_index()

    by_cat["revenue"] = by_cat["revenue"].round(2)
    by_cat["ticket_promedio"] = by_cat["ticket_promedio"].round(2)
    by_cat["participacion_pct"] = (
        by_cat["revenue"] / by_cat["revenue"].sum() * 100).round(2)
    by_cat = by_cat.sort_values("revenue", ascending=False)

    return by_cat.to_dict(orient="records")


def compute_by_region(df: pd.DataFrame) -> list[dict]:
    """Análisis por región geográfica."""
    by_region = df.groupby("region").agg(
        revenue=("total", "sum"),
        transacciones=("id", "count"),
        ticket_promedio=("total", "mean")
    ).reset_index()

    by_region["revenue"] = by_region["revenue"].round(2)
    by_region["ticket_promedio"] = by_region["ticket_promedio"].round(2)
    by_region["participacion_pct"] = (
        by_region["revenue"] / by_region["revenue"].sum() * 100).round(2)
    by_region = by_region.sort_values("revenue", ascending=False)

    return by_region.to_dict(orient="records")


def compute_monthly_trend(df: pd.DataFrame) -> list[dict]:
    """Tendencia mensual con cálculo de variación."""
    df["mes"] = df["fecha_venta"].dt.to_period("M")
    monthly = df.groupby("mes").agg(
        revenue=("total", "sum"),
        transacciones=("id", "count")
    ).reset_index()

    monthly["revenue"] = monthly["revenue"].round(2)
    monthly["variacion_pct"] = monthly["revenue"].pct_change() * 100
    monthly["variacion_pct"] = monthly["variacion_pct"].round(2).fillna(0)
    monthly["mes"] = monthly["mes"].astype(str)
    monthly["tendencia"] = monthly["revenue"].rolling(
        3, min_periods=1).mean().round(2)

    return monthly.to_dict(orient="records")


def compute_top_products(df: pd.DataFrame, n: int = 10) -> list[dict]:
    """Top N productos por ingresos."""
    top = df.groupby(["producto_id", "producto_nombre", "categoria"]).agg(
        revenue=("total", "sum"),
        unidades=("cantidad", "sum"),
        transacciones=("id", "count"),
        ticket_promedio=("total", "mean")
    ).reset_index()

    top["revenue"] = top["revenue"].round(2)
    top["ticket_promedio"] = top["ticket_promedio"].round(2)
    top = top.sort_values("revenue", ascending=False).head(n)

    return top.to_dict(orient="records")


def predict_next_month(df: pd.DataFrame) -> dict:
    """Predicción simple del próximo mes usando media móvil ponderada."""
    df["mes"] = df["fecha_venta"].dt.to_period("M")
    monthly_revenue = df.groupby("mes")["total"].sum().reset_index()
    monthly_revenue["mes"] = monthly_revenue["mes"].astype(str)

    if len(monthly_revenue) < 3:
        return {"prediccion": None, "confianza": "insuficiente_datos"}

    # Ponderación: meses más recientes tienen más peso
    values = monthly_revenue["total"].values
    weights = np.array([0.2, 0.3, 0.5]) if len(values) >= 3 else None
    prediction = float(np.average(values[-3:], weights=weights))

    growth_rate = float(monthly_revenue["total"].pct_change().mean())

    return {
        "prediccion_revenue": round(prediction * (1 + growth_rate), 2),
        "tasa_crecimiento_historica": round(growth_rate * 100, 2),
        "metodo": "media_movil_ponderada",
        "confianza": "media",
        "basado_en_meses": min(len(monthly_revenue), 12)
    }


def save_results(data: dict, filename: str) -> None:
    Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
    path = os.path.join(OUTPUT_DIR, filename)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)
    logger.info(f"✅ Guardado: {path}")


def main() -> None:
    logger.info("=" * 60)
    logger.info("📊 MOTOR DE ANALYTICS DE VENTAS")
    logger.info("=" * 60)

    if not Path(DB_PATH).exists():
        logger.error(
            f"❌ DB no encontrada: {DB_PATH}. Ejecuta init_database.py primero.")
        raise FileNotFoundError(DB_PATH)

    ventas_df, productos_df = load_data(DB_PATH)

    if ventas_df.empty:
        logger.warning("⚠️ No hay datos de ventas para analizar")
        return

    logger.info("🔄 Calculando métricas...")

    resultado = {
        "generated_at": datetime.now().isoformat(),
        "environment": ENVIRONMENT,
        "summary": compute_summary(ventas_df),
        "by_category": compute_by_category(ventas_df),
        "by_region": compute_by_region(ventas_df),
        "monthly_trend": compute_monthly_trend(ventas_df),
        "top_products": compute_top_products(ventas_df, n=10),
        "prediction_next_month": predict_next_month(ventas_df)
    }

    save_results(resultado, "sales_analytics.json")

    # También guardar en data/json para Flutter
    Path("data/json").mkdir(parents=True, exist_ok=True)
    with open("data/json/sales_analytics.json", "w") as f:
        json.dump(resultado, f, ensure_ascii=False, indent=2, default=str)

    logger.info(f"✅ Analytics completados")
    logger.info(
        f"   Revenue total: ${resultado['summary']['totales']['ingresos_totales']:,.2f}")
    logger.info(
        f"   Transacciones: {resultado['summary']['totales']['transacciones_totales']:,}")


if __name__ == "__main__":
    main()
