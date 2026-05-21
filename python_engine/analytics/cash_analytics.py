"""
python_engine/analytics/cash_analytics.py
Analytics de caja y métodos de pago — Bazar & Papelería Nicole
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
DAYS = int(os.getenv("ANALYTICS_DAYS", "30"))


def run(days: int = DAYS) -> dict:
    logger.info(f"Análisis de caja — últimos {days} días")
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

    with db_session() as conn:
        # Sesiones de caja
        df_sessions = pd.read_sql_query("""
            SELECT
                cs.id,
                cs.store_id,
                st.name       AS store,
                cs.opening_amount,
                cs.closing_amount,
                cs.opened_at,
                cs.closed_at,
                cs.status
            FROM cash_sessions cs
            JOIN stores st ON st.id = cs.store_id
            WHERE cs.opened_at >= ?
        """, conn, params=(cutoff,))

        # Movimientos
        df_mov = pd.read_sql_query("""
            SELECT
                cm.session_id,
                cm.type,
                cm.amount,
                cm.method,
                cm.created_at
            FROM cash_movements cm
            JOIN cash_sessions cs ON cs.id = cm.session_id
            WHERE cs.opened_at >= ?
        """, conn, params=(cutoff,))

        # Créditos pendientes
        df_credits = pd.read_sql_query("""
            SELECT
                cs.id,
                cs.total,
                cs.paid,
                (cs.total - cs.paid) AS pendiente,
                cs.status,
                s.date,
                st.name AS store
            FROM credit_sales cs
            JOIN sales s  ON s.id  = cs.sale_id
            JOIN stores st ON st.id = s.store_id
        """, conn)

    # KPIs de caja
    ingresos = df_mov[df_mov["type"] == "income"]["amount"].sum()
    egresos = df_mov[df_mov["type"] == "expense"]["amount"].sum()
    sesiones_cerradas = df_sessions[df_sessions["status"] == "closed"].shape[0]

    # Por método de pago
    por_metodo = (
        df_mov[df_mov["type"] == "income"]
        .groupby("method")["amount"]
        .agg(total="sum", movimientos="count")
        .reset_index()
        .sort_values("total", ascending=False)
    )

    # Por local
    por_local = (
        df_mov[df_mov["type"] == "income"]
        .merge(df_sessions[["id", "store"]], left_on="session_id", right_on="id")
        .groupby("store")["amount"]
        .agg(ingresos="sum", movimientos="count")
        .reset_index()
        .sort_values("ingresos", ascending=False)
    )

    # Créditos
    total_creditos = df_credits["total"].sum()
    cobrado_creditos = df_credits["paid"].sum()
    pendiente_creditos = df_credits["pendiente"].sum()
    creditos_pendientes = df_credits[df_credits["status"]
                                     == "pending"].shape[0]

    result = {
        "generado_en": datetime.now().isoformat(),
        "empresa": "Bazar & Papeleria Nicole",
        "periodo_dias": days,
        "kpis_caja": {
            "ingresos_totales": round(ingresos, 2),
            "egresos_totales": round(egresos, 2),
            "flujo_neto": round(ingresos - egresos, 2),
            "sesiones_cerradas": int(sesiones_cerradas),
        },
        "por_metodo_pago": [
            {"metodo": r["method"], "total": round(r["total"], 2),
             "movimientos": int(r["movimientos"])}
            for _, r in por_metodo.iterrows()
        ],
        "ingresos_por_local": [
            {"local": r["store"], "ingresos": round(r["ingresos"], 2),
             "movimientos": int(r["movimientos"])}
            for _, r in por_local.iterrows()
        ],
        "creditos": {
            "total_emitido": round(total_creditos, 2),
            "total_cobrado": round(cobrado_creditos, 2),
            "total_pendiente": round(pendiente_creditos, 2),
            "cuentas_pendientes": int(creditos_pendientes),
            "tasa_cobro_pct": round(cobrado_creditos / total_creditos * 100, 1) if total_creditos else 0,
        },
    }

    JSON_OUT.mkdir(parents=True, exist_ok=True)
    out_path = JSON_OUT / "cash_dashboard.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)

    logger.info(
        f"✅ cash_dashboard.json — Ingresos: ${ingresos:,.2f} | "
        f"Creditos pendientes: ${pendiente_creditos:,.2f}"
    )
    return result


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s | %(levelname)s | %(message)s")
    run()
