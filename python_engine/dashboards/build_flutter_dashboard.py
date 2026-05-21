"""
python_engine/dashboards/build_flutter_dashboard.py
Consolida todos los JSONs de analytics en un único payload
optimizado para el Flutter app de Bazar & Papelería Nicole.
Sin Firebase — archivo local listo para consumo directo.
"""

import json
import logging
import os
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

JSON_OUT = Path(os.getenv("JSON_OUTPUT_DIR", "dashboards"))


def load(name: str) -> dict:
    p = JSON_OUT / f"{name}.json"
    if not p.exists():
        logger.warning(f"Dashboard no encontrado: {p}")
        return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def run() -> dict:
    """
    Construye flutter_dashboard.json — un payload único que el app
    puede consumir en el arranque sin múltiples lecturas de archivo.
    """
    logger.info("Construyendo flutter_dashboard.json...")

    sales = load("sales_dashboard")
    inventory = load("inventory_dashboard")
    cash = load("cash_dashboard")
    insights = load("ai_insights")
    forecast = load("sales_forecast")

    dashboard = {
        "meta": {
            "version": "2.0",
            "empresa": "Bazar & Papeleria Nicole",
            "generado_en": datetime.now().isoformat(),
            "periodo_dias": sales.get("periodo_dias", 30),
        },

        # ── KPIs de portada para el dashboard principal ──
        "kpis_portada": {
            "revenue_total":        sales.get("kpis", {}).get("revenue_total", 0),
            "transacciones":        sales.get("kpis", {}).get("transacciones", 0),
            "ticket_promedio":      sales.get("kpis", {}).get("ticket_promedio", 0),
            "margen_porcentaje":    sales.get("kpis", {}).get("margen_porcentaje", 0),
            "variacion_revenue_pct": sales.get("variacion_revenue_pct", 0),
            "valor_inventario":     inventory.get("kpis", {}).get("valor_total_inventario", 0),
            "sin_stock":            inventory.get("kpis", {}).get("sin_stock", 0),
            "creditos_pendientes":  cash.get("creditos", {}).get("total_pendiente", 0),
            "flujo_neto":           cash.get("kpis_caja", {}).get("flujo_neto", 0),
        },

        # ── Datos por módulo (para pantallas específicas del app) ──
        "ventas": {
            "por_local":        sales.get("por_local", []),
            "top_categorias":   sales.get("top_categorias", []),
            "top_productos":    sales.get("top_productos", []),
            "tendencia_diaria": sales.get("tendencia_diaria", []),
            "por_metodo_pago":  sales.get("por_metodo_pago", []),
            "productos_lentos": sales.get("productos_lentos", [])[:20],
        },

        "inventario": {
            "por_local":          inventory.get("por_local", []),
            "por_categoria":      inventory.get("por_categoria", []),
            "alertas_sin_stock":  inventory.get("alertas_sin_stock", []),
            "alertas_stock_bajo": inventory.get("alertas_stock_bajo", []),
            "top_margen":         inventory.get("top_margen", []),
        },

        "caja": {
            "kpis":              cash.get("kpis_caja", {}),
            "por_metodo_pago":   cash.get("por_metodo_pago", []),
            "por_local":         cash.get("ingresos_por_local", []),
            "creditos":          cash.get("creditos", {}),
        },

        # ── IA y predicciones ──
        "ia": {
            "modo":     insights.get("modo", "offline"),
            "insights": insights.get("insights", []),
            "resumen":  insights.get("resumen", {}),
        },

        "forecast": {
            "resumen":        forecast.get("resumen_forecast", {}),
            "proximos_7_dias": forecast.get("forecast_30_dias", [])[:7],
            "proximos_30_dias": forecast.get("forecast_30_dias", []),
        },
    }

    out = JSON_OUT / "flutter_dashboard.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(dashboard, f, ensure_ascii=False, indent=2, default=str)

    size_kb = out.stat().st_size / 1024
    logger.info(f"✅ flutter_dashboard.json — {size_kb:.1f} KB")
    return dashboard


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s | %(levelname)s | %(message)s")
    run()
