"""
python_engine/ai/business_insights.py
Motor de IA empresarial — Bazar & Papelería Nicole
Genera insights inteligentes con OpenAI GPT-4o-mini.
Modo offline: análisis estadístico completo sin necesidad de API key.
"""

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
JSON_OUT = Path(os.getenv("JSON_OUTPUT_DIR", "dashboards"))
DASHBOARDS_DIR = JSON_OUT


def load(name: str) -> dict:
    p = DASHBOARDS_DIR / f"{name}.json"
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _offline_insights(sales: dict, inventory: dict, cash: dict) -> list[dict]:
    """Genera insights estadísticos sin OpenAI."""
    insights: list[dict] = []
    kpis = sales["kpis"]
    inv = inventory["kpis"]
    cr = cash["creditos"]
    variacion = sales.get("variacion_revenue_pct", 0)

    # Revenue trend
    tendencia = "positiva" if variacion > 0 else "negativa"
    insights.append({
        "tipo": "revenue_trend",
        "impacto": "alto",
        "titulo": f"Revenue con tendencia {tendencia} ({variacion:+.1f}%)",
        "descripcion": (
            f"El revenue del periodo fue ${kpis['revenue_total']:,.2f} en "
            f"{kpis['transacciones']:,} transacciones. "
            f"Ticket promedio: ${kpis['ticket_promedio']:,.2f}."
        ),
        "accion": (
            "Mantener estrategia actual y reforzar los canales lideres."
            if variacion > 0
            else "Revisar mix de productos y estrategia de precios inmediatamente."
        ),
    })

    # Margen
    if kpis["margen_porcentaje"] < 25:
        insights.append({
            "tipo": "margen_bajo",
            "impacto": "critico",
            "titulo": f"Margen bruto bajo: {kpis['margen_porcentaje']}%",
            "descripcion": "El margen esta por debajo del 25%. Riesgo de rentabilidad.",
            "accion": "Renegociar costos con proveedores o ajustar precios de venta.",
        })
    else:
        insights.append({
            "tipo": "margen_saludable",
            "impacto": "medio",
            "titulo": f"Margen bruto saludable: {kpis['margen_porcentaje']}%",
            "descripcion": f"Margen de ${kpis['margen_total']:,.2f} en el periodo.",
            "accion": "Identificar categorias de mayor margen para potenciar.",
        })

    # Top categoria
    if sales.get("top_categorias"):
        top = sales["top_categorias"][0]
        insights.append({
            "tipo": "categoria_lider",
            "impacto": "medio",
            "titulo": f"Categoria lider: {top['categoria']}",
            "descripcion": (
                f"'{top['categoria']}' genero ${top['revenue']:,.2f} "
                f"en {top['transacciones']:,} transacciones."
            ),
            "accion": "Asegurar stock suficiente y considerar ampliar surtido.",
        })

    # Stock
    if inv["sin_stock"] > 0 or inv["stock_bajo"] > 5:
        insights.append({
            "tipo": "alerta_inventario",
            "impacto": "critico",
            "titulo": f"Alerta de inventario: {inv['sin_stock']} sin stock, {inv['stock_bajo']} bajo",
            "descripcion": (
                f"Hay {inv['sin_stock']} productos sin stock y {inv['stock_bajo']} "
                f"con stock critico. Ventas potenciales en riesgo."
            ),
            "accion": "Emitir ordenes de reabastecimiento urgente.",
        })

    # Creditos
    if cr["total_pendiente"] > 0:
        insights.append({
            "tipo": "creditos_pendientes",
            "impacto": "alto" if cr["total_pendiente"] > 500 else "medio",
            "titulo": f"Creditos por cobrar: ${cr['total_pendiente']:,.2f}",
            "descripcion": (
                f"{cr['cuentas_pendientes']} cuentas pendientes. "
                f"Tasa de cobro: {cr['tasa_cobro_pct']}%."
            ),
            "accion": "Contactar clientes con credito vencido y establecer plan de cobro.",
        })

    # Productos lentos
    lentos = sales.get("productos_lentos", [])
    if len(lentos) > 10:
        insights.append({
            "tipo": "productos_lentos",
            "impacto": "medio",
            "titulo": f"{len(lentos)} productos con baja rotacion",
            "descripcion": "Estos productos generan inventario inmovilizado.",
            "accion": "Considerar descuentos, liquidacion o devolucion a proveedor.",
        })

    return insights


def _openai_insights(sales: dict, inventory: dict, cash: dict) -> list[dict]:
    """Genera insights con GPT-4o-mini."""
    try:
        from openai import OpenAI
        client = OpenAI(api_key=OPENAI_API_KEY)

        kpis = sales["kpis"]
        inv = inventory["kpis"]
        top_cats = sales.get("top_categorias", [])[:5]
        cr = cash["creditos"]

        prompt = f"""
Eres un analista financiero senior especializado en retail y papeleria/bazar.
Analiza los datos de "Bazar & Papeleria Nicole" y genera exactamente 6 insights
ejecutivos en formato JSON (lista de objetos con campos:
tipo, impacto [critico|alto|medio|bajo], titulo, descripcion, accion).

Datos del periodo:
- Revenue: ${kpis['revenue_total']:,.2f}
- Transacciones: {kpis['transacciones']:,}
- Ticket promedio: ${kpis['ticket_promedio']:,.2f}
- Margen bruto: {kpis['margen_porcentaje']}%
- Variacion revenue: {sales.get('variacion_revenue_pct', 0):+.1f}%
- Valor inventario: ${inv['valor_total_inventario']:,.2f}
- Sin stock: {inv['sin_stock']} productos
- Stock bajo: {inv['stock_bajo']} productos
- Top categorias: {json.dumps(top_cats, ensure_ascii=False)}
- Creditos pendientes: ${cr['total_pendiente']:,.2f}
- Tasa cobro: {cr['tasa_cobro_pct']}%

Responde SOLO con el array JSON, sin markdown ni texto adicional.
"""
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.4,
            max_tokens=1200,
        )
        return json.loads(resp.choices[0].message.content.strip())
    except Exception as e:
        logger.warning(f"OpenAI no disponible ({e}) — usando modo offline.")
        return _offline_insights(sales, inventory, cash)


def run() -> dict:
    logger.info("Generando insights de IA empresarial...")
    sales = load("sales_dashboard")
    inventory = load("inventory_dashboard")
    cash = load("cash_dashboard")

    if OPENAI_API_KEY:
        insights = _openai_insights(sales, inventory, cash)
        modo = "openai_gpt4o_mini"
    else:
        insights = _offline_insights(sales, inventory, cash)
        modo = "offline_estadistico"

    result = {
        "generado_en": datetime.now().isoformat(),
        "empresa": "Bazar & Papeleria Nicole",
        "modo": modo,
        "total_insights": len(insights),
        "resumen": {
            "revenue": sales["kpis"]["revenue_total"],
            "margen_pct": sales["kpis"]["margen_porcentaje"],
            "sin_stock": inventory["kpis"]["sin_stock"],
            "creditos_pendientes": cash["creditos"]["total_pendiente"],
        },
        "insights": insights,
    }

    JSON_OUT.mkdir(parents=True, exist_ok=True)
    out = JSON_OUT / "ai_insights.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)

    logger.info(f"✅ ai_insights.json — Modo: {modo} | {len(insights)} insights")
    return result


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    run()
