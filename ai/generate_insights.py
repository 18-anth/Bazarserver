"""
ai/generate_insights.py
Motor de insights AI — Azaktilza S.A
Combina ML (scikit-learn) con OpenAI GPT para generar análisis ejecutivos.
Funciona offline con análisis estadístico si OpenAI no está disponible.
"""

import json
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
JSON_OUT = os.getenv("JSON_OUTPUT_DIR", "data/json")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")


def load_context() -> dict:
    """Carga datos recientes de la BD para construir el contexto AI."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.cursor()

        # Ventas últimos 30 días
        cur.execute("""
            SELECT
                SUM(total) as revenue,
                COUNT(*) as transacciones,
                AVG(total) as ticket_promedio
            FROM ventas
            WHERE fecha >= date('now', '-30 days')
        """)
        ventas_30d = dict(cur.fetchone())

        # Ventas 30 días anteriores (para comparar)
        cur.execute("""
            SELECT SUM(total) as revenue_previo
            FROM ventas
            WHERE fecha >= date('now', '-60 days')
              AND fecha < date('now', '-30 days')
        """)
        previo = dict(cur.fetchone())

        # Top categorías
        cur.execute("""
            SELECT p.categoria, SUM(v.total) as revenue, COUNT(*) as txn
            FROM ventas v JOIN productos p ON p.id = v.producto_id
            WHERE v.fecha >= date('now', '-30 days')
            GROUP BY p.categoria
            ORDER BY revenue DESC
        """)
        categorias = [dict(r) for r in cur.fetchall()]

        # Productos críticos en inventario
        cur.execute("""
            SELECT p.nombre, i.cantidad_actual, i.cantidad_minima
            FROM inventario i JOIN productos p ON p.id = i.producto_id
            WHERE i.cantidad_actual <= i.cantidad_minima
        """)
        criticos = [dict(r) for r in cur.fetchall()]

        return {
            "ventas_30d": ventas_30d,
            "revenue_previo": previo.get("revenue_previo") or 0,
            "categorias": categorias,
            "productos_criticos": criticos,
        }
    finally:
        conn.close()


def compute_statistical_insights(ctx: dict) -> list[dict]:
    """Genera insights mediante análisis estadístico puro (fallback offline)."""
    insights = []
    rev = ctx["ventas_30d"].get("revenue") or 0
    rev_prev = ctx["revenue_previo"] or 1
    variacion = ((rev - rev_prev) / rev_prev) * 100 if rev_prev else 0

    trend = "positiva" if variacion > 0 else "negativa"
    insights.append({
        "tipo": "tendencia_revenue",
        "titulo": f"Revenue con tendencia {trend}",
        "descripcion": (
            f"El revenue de los ultimos 30 dias fue ${rev:,.2f}, "
            f"representando una variacion de {variacion:+.1f}% vs el periodo anterior."
        ),
        "impacto": "alto",
        "accion_recomendada": (
            "Mantener estrategia actual y reforzar canales lideres."
            if variacion > 0
            else "Revisar canales de venta y estrategia de precios."
        ),
    })

    if ctx["categorias"]:
        top = ctx["categorias"][0]
        insights.append({
            "tipo": "categoria_lider",
            "titulo": f"Categoria lider: {top['categoria'].title()}",
            "descripcion": (
                f"La categoria '{top['categoria']}' genero ${top['revenue']:,.2f} "
                f"en {top['txn']} transacciones."
            ),
            "impacto": "medio",
            "accion_recomendada": "Priorizar stock y promociones en esta categoria.",
        })

    if ctx["productos_criticos"]:
        nombres = ", ".join(p["nombre"] for p in ctx["productos_criticos"][:3])
        insights.append({
            "tipo": "alerta_inventario",
            "titulo": f"{len(ctx['productos_criticos'])} productos en nivel critico",
            "descripcion": f"Stock critico detectado en: {nombres}.",
            "impacto": "critico",
            "accion_recomendada": "Emitir orden de reabastecimiento inmediato.",
        })

    ticket = ctx["ventas_30d"].get("ticket_promedio") or 0
    insights.append({
        "tipo": "ticket_promedio",
        "titulo": "Analisis de ticket promedio",
        "descripcion": f"El ticket promedio fue ${ticket:,.2f} por transaccion.",
        "impacto": "medio",
        "accion_recomendada": (
            "Implementar estrategias de upselling para incrementar el ticket."
            if ticket < 5000
            else "El ticket promedio es saludable; mantener mix de productos."
        ),
    })

    return insights


def generate_openai_insights(ctx: dict) -> list[dict]:
    """Genera insights usando GPT-4o-mini de OpenAI."""
    try:
        from openai import OpenAI

        client = OpenAI(api_key=OPENAI_API_KEY)
        prompt = f"""
Eres un analista financiero experto en acuicultura y camaronicultura.
Analiza los siguientes datos de la empresa Azaktilza S.A y genera 4 insights
ejecutivos en formato JSON (lista de objetos con campos: tipo, titulo, descripcion,
impacto [critico|alto|medio|bajo], accion_recomendada).

Datos:
- Revenue últimos 30 días: ${ctx['ventas_30d'].get('revenue', 0):,.2f}
- Revenue período anterior: ${ctx['revenue_previo']:,.2f}
- Transacciones: {ctx['ventas_30d'].get('transacciones', 0)}
- Ticket promedio: ${ctx['ventas_30d'].get('ticket_promedio', 0):,.2f}
- Top categorías: {json.dumps(ctx['categorias'][:4], default=str)}
- Productos en stock crítico: {len(ctx['productos_criticos'])}

Responde SOLO con el JSON (sin texto adicional, sin markdown).
"""
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.4,
            max_tokens=1000,
        )
        raw = response.choices[0].message.content.strip()
        return json.loads(raw)

    except Exception as e:
        logger.warning(
            f"OpenAI no disponible ({e}), usando análisis estadístico.")
        return compute_statistical_insights(ctx)


def run() -> dict:
    """Orquesta la generación de insights y guarda los resultados."""
    logger.info("Cargando contexto de datos...")
    ctx = load_context()

    if OPENAI_API_KEY:
        logger.info("Generando insights con OpenAI GPT-4o-mini...")
        insights = generate_openai_insights(ctx)
    else:
        logger.info(
            "OpenAI no configurado — usando análisis estadístico offline.")
        insights = compute_statistical_insights(ctx)

    result = {
        "generado_en": datetime.now().isoformat(),
        "modo": "openai" if OPENAI_API_KEY else "offline",
        "resumen_ejecutivo": {
            "revenue_30d": round(ctx["ventas_30d"].get("revenue") or 0, 2),
            "transacciones_30d": ctx["ventas_30d"].get("transacciones") or 0,
            "ticket_promedio": round(ctx["ventas_30d"].get("ticket_promedio") or 0, 2),
            "productos_criticos": len(ctx["productos_criticos"]),
        },
        "insights": insights,
    }

    Path(JSON_OUT).mkdir(parents=True, exist_ok=True)
    out_path = os.path.join(JSON_OUT, "ai_insights.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)

    logger.info(f"✅ Insights guardados: {out_path} ({len(insights)} insights)")
    return result


if __name__ == "__main__":
    logger.info("=== Iniciando generación de insights AI ===")
    result = run()
    logger.info(f"Modo: {result['modo']}")
    for ins in result["insights"]:
        logger.info(f"  [{ins['impacto'].upper()}] {ins['titulo']}")
    logger.info("=== Proceso completado ===")
