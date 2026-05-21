"""
python_engine/ai/sales_forecast.py
Predicción de ventas — Bazar & Papelería Nicole
Usa LinearRegression + medias móviles para forecast de 30 días.
"""

import json
import logging
import os
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import StandardScaler

from python_engine.database.connection import db_session

logger = logging.getLogger(__name__)
JSON_OUT = Path(os.getenv("JSON_OUTPUT_DIR", "dashboards"))


def load_daily_revenue() -> pd.DataFrame:
    with db_session() as conn:
        df = pd.read_sql_query("""
            SELECT
                date(s.date) AS day,
                SUM(s.total) AS revenue,
                COUNT(*)     AS transacciones
            FROM sales s
            GROUP BY day
            ORDER BY day
        """, conn)
    df["day"] = pd.to_datetime(df["day"])
    df = df.set_index("day").asfreq("D", fill_value=0).reset_index()
    return df


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["day_of_week"] = df["day"].dt.dayofweek
    df["day_of_month"] = df["day"].dt.day
    df["month"] = df["day"].dt.month
    df["ma7"]  = df["revenue"].rolling(7,  min_periods=1).mean()
    df["ma14"] = df["revenue"].rolling(14, min_periods=1).mean()
    df["ma30"] = df["revenue"].rolling(30, min_periods=1).mean()
    df["lag1"] = df["revenue"].shift(1).fillna(0)
    df["lag7"] = df["revenue"].shift(7).fillna(0)
    return df


def forecast_30_days(df: pd.DataFrame) -> list[dict]:
    FEATURES = ["day_of_week", "day_of_month", "month", "ma7", "ma14", "ma30", "lag1", "lag7"]

    df = engineer_features(df)
    train = df.dropna(subset=FEATURES + ["revenue"])

    X = train[FEATURES].values
    y = train["revenue"].values

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    model = LinearRegression()
    model.fit(X_scaled, y)

    predictions = []
    last_day = df["day"].max()
    history = df["revenue"].tolist()

    for i in range(1, 31):
        next_day = last_day + timedelta(days=i)
        ma7  = np.mean(history[-7:])
        ma14 = np.mean(history[-14:]) if len(history) >= 14 else np.mean(history)
        ma30 = np.mean(history[-30:]) if len(history) >= 30 else np.mean(history)
        lag1 = history[-1]
        lag7 = history[-7] if len(history) >= 7 else history[0]

        feat = np.array([[
            next_day.weekday(),
            next_day.day,
            next_day.month,
            ma7, ma14, ma30,
            lag1, lag7,
        ]])
        pred = float(model.predict(scaler.transform(feat))[0])
        pred = max(0, round(pred, 2))

        predictions.append({
            "fecha": next_day.strftime("%Y-%m-%d"),
            "revenue_predicho": pred,
        })
        history.append(pred)

    return predictions


def run() -> dict:
    logger.info("Generando forecast de ventas — 30 días")
    df = load_daily_revenue()

    if len(df) < 30:
        logger.warning("Datos insuficientes para forecast (se necesitan al menos 30 días).")
        return {}

    forecast = forecast_30_days(df)
    total_pred = sum(f["revenue_predicho"] for f in forecast)
    promedio_pred = total_pred / 30

    # Promedio histórico últimos 30 días
    hist_30 = df.tail(30)["revenue"].mean()
    variacion_esperada = round((promedio_pred - hist_30) / hist_30 * 100, 1) if hist_30 else 0

    result = {
        "generado_en": datetime.now().isoformat(),
        "empresa": "Bazar & Papeleria Nicole",
        "modelo": "LinearRegression + Rolling Features",
        "dias_historicos_usados": int(len(df)),
        "forecast_30_dias": forecast,
        "resumen_forecast": {
            "revenue_total_predicho": round(total_pred, 2),
            "promedio_diario_predicho": round(promedio_pred, 2),
            "promedio_diario_historico": round(hist_30, 2),
            "variacion_esperada_pct": variacion_esperada,
        },
    }

    JSON_OUT.mkdir(parents=True, exist_ok=True)
    out = JSON_OUT / "sales_forecast.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)

    logger.info(
        f"✅ sales_forecast.json — Total predicho: ${total_pred:,.2f} | "
        f"Variacion esperada: {variacion_esperada:+.1f}%"
    )
    return result


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    run()
