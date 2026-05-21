"""
Módulo: ai/prediction_engine.py
Descripción: Motor de predicciones usando ML (scikit-learn) y OpenAI GPT
             Analiza tendencias y genera predicciones de demanda
Uso: python ai/prediction_engine.py
"""

import os
import json
import logging
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, r2_score

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(name)s | %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

DB_PATH = os.getenv("DB_PATH", "data/analytics.db")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "data/json")


def load_sales_data() -> pd.DataFrame:
    """Carga datos históricos para entrenamiento."""
    conn = sqlite3.connect(DB_PATH)
    try:
        df = pd.read_sql_query("""
            SELECT
                DATE(fecha_venta) as fecha,
                SUM(total) as revenue,
                COUNT(*) as transacciones,
                AVG(total) as ticket_promedio
            FROM ventas
            GROUP BY DATE(fecha_venta)
            ORDER BY fecha ASC
        """, conn, parse_dates=["fecha"])
        return df
    finally:
        conn.close()


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Ingeniería de características para el modelo."""
    df = df.copy()
    df["dia_semana"] = df["fecha"].dt.dayofweek
    df["dia_mes"] = df["fecha"].dt.day
    df["mes"] = df["fecha"].dt.month
    df["trimestre"] = df["fecha"].dt.quarter
    df["dia_anio"] = df["fecha"].dt.dayofyear
    df["es_fin_semana"] = (df["dia_semana"] >= 5).astype(int)
    df["revenue_lag_1"] = df["revenue"].shift(1)
    df["revenue_lag_7"] = df["revenue"].shift(7)
    df["revenue_ma_7"] = df["revenue"].rolling(7, min_periods=1).mean()
    df["revenue_ma_30"] = df["revenue"].rolling(30, min_periods=1).mean()
    df = df.dropna()
    return df


def train_revenue_model(df: pd.DataFrame) -> dict:
    """Entrena modelo de regresión lineal para predicción de revenue."""
    feature_cols = [
        "dia_semana", "dia_mes", "mes", "trimestre",
        "es_fin_semana", "revenue_lag_1", "revenue_lag_7",
        "revenue_ma_7", "revenue_ma_30"
    ]

    X = df[feature_cols].values
    y = df["revenue"].values

    if len(X) < 30:
        logger.warning("Datos insuficientes para entrenamiento (<30 días)")
        return {"error": "datos_insuficientes"}

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, shuffle=False)

    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    model = LinearRegression()
    model.fit(X_train_scaled, y_train)

    y_pred = model.predict(X_test_scaled)
    mae = mean_absolute_error(y_test, y_pred)
    r2 = r2_score(y_test, y_pred)

    logger.info(f"📊 Modelo entrenado — MAE: ${mae:.2f} | R²: {r2:.3f}")

    # Predecir próximos 30 días
    last_row = df.iloc[-1]
    predictions = []

    for i in range(1, 31):
        future_date = last_row["fecha"] + timedelta(days=i)
        future_ma7 = float(df["revenue"].tail(7).mean())
        future_ma30 = float(df["revenue"].tail(30).mean())

        features = np.array([[
            future_date.dayofweek,
            future_date.day,
            future_date.month,
            future_date.quarter,
            1 if future_date.dayofweek >= 5 else 0,
            float(last_row["revenue"]),
            float(df["revenue"].iloc[-7]
                  ) if len(df) >= 7 else float(last_row["revenue"]),
            future_ma7,
            future_ma30
        ]])

        pred = float(model.predict(scaler.transform(features))[0])
        pred = max(0, pred)  # Sin valores negativos

        predictions.append({
            "fecha": future_date.strftime("%Y-%m-%d"),
            "revenue_predicho": round(pred, 2),
            "dia_semana": future_date.strftime("%A")
        })

    return {
        "modelo": "LinearRegression",
        "metricas": {
            "mae": round(mae, 2),
            "r2_score": round(r2, 4),
            "muestras_entrenamiento": len(X_train),
            "muestras_prueba": len(X_test)
        },
        "predicciones_30_dias": predictions,
        "revenue_predicho_total": round(sum(p["revenue_predicho"] for p in predictions), 2)
    }


def generate_ai_insights_offline(df: pd.DataFrame, model_results: dict) -> dict:
    """
    Genera insights analíticos sin OpenAI (análisis estadístico puro).
    Usado cuando no hay API key o como fallback.
    """
    recent = df.tail(30)
    prev = df.tail(60).head(30)

    revenue_change = ((recent["revenue"].sum() - prev["revenue"].sum()) /
                      prev["revenue"].sum() * 100) if prev["revenue"].sum() > 0 else 0
    best_day = df.groupby("dia_semana")["revenue"].mean().idxmax()
    days = ["Lunes", "Martes", "Miércoles",
            "Jueves", "Viernes", "Sábado", "Domingo"]

    insights = [
        f"Los ingresos de los últimos 30 días {'aumentaron' if revenue_change > 0 else 'disminuyeron'} un {abs(revenue_change):.1f}% respecto al período anterior.",
        f"El día con mayor rendimiento histórico es el {days[best_day]}.",
        f"El ticket promedio general es ${df['ticket_promedio'].mean():.2f}.",
        f"El modelo predice un revenue de ${model_results.get('revenue_predicho_total', 0):,.2f} para los próximos 30 días.",
        f"La consistencia del modelo (R²) es {model_results.get('metricas', {}).get('r2_score', 0):.2%}.",
    ]

    return {
        "fuente": "analisis_estadistico_offline",
        "insights": insights,
        "recomendaciones": [
            "Concentrar esfuerzos de venta en los días de mayor rendimiento.",
            "Revisar la estrategia de precios en días con bajo rendimiento.",
            "Mantener inventario óptimo según predicciones de demanda."
        ]
    }


def generate_openai_insights(df: pd.DataFrame, model_results: dict) -> dict:
    """Genera insights estratégicos usando OpenAI GPT."""
    if not OPENAI_API_KEY:
        logger.warning(
            "OPENAI_API_KEY no configurado. Usando análisis offline.")
        return generate_ai_insights_offline(df, model_results)

    try:
        from openai import OpenAI
        client = OpenAI(api_key=OPENAI_API_KEY)

        summary = {
            "revenue_30d": round(df.tail(30)["revenue"].sum(), 2),
            "revenue_predicho_30d": model_results.get("revenue_predicho_total", 0),
            "mae_modelo": model_results.get("metricas", {}).get("mae", 0),
            "r2_modelo": model_results.get("metricas", {}).get("r2_score", 0),
            "ticket_promedio": round(df["ticket_promedio"].mean(), 2),
        }

        prompt = f"""Eres un analista financiero experto en camaronicultura y agroindustria.
Analiza los siguientes datos de ventas y proporciona insights estratégicos en español:

Datos del período:
{json.dumps(summary, indent=2)}

Proporciona:
1. 3 insights clave sobre el rendimiento
2. 3 recomendaciones estratégicas concretas
3. 1 alerta o riesgo identificado

Responde en formato JSON con keys: insights (array), recomendaciones (array), alertas (array).
Sé conciso y orientado a acción."""

        response = client.chat.completions.create(
            model=os.getenv("MODEL_TYPE", "gpt-4o-mini"),
            messages=[{"role": "user", "content": prompt}],
            max_tokens=800,
            temperature=0.3,
            response_format={"type": "json_object"}
        )

        result = json.loads(response.choices[0].message.content)
        result["fuente"] = "openai_gpt"
        result["tokens_usados"] = response.usage.total_tokens
        return result

    except Exception as e:
        logger.error(f"❌ Error OpenAI: {e}")
        return generate_ai_insights_offline(df, model_results)


def save_results(data: dict, filename: str) -> None:
    Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
    path = os.path.join(OUTPUT_DIR, filename)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)
    logger.info(f"✅ Guardado: {path}")


def main() -> None:
    logger.info("=" * 60)
    logger.info("🤖 MOTOR DE PREDICCIÓN IA")
    logger.info("=" * 60)

    if not Path(DB_PATH).exists():
        logger.error(f"❌ DB no encontrada: {DB_PATH}")
        raise FileNotFoundError(DB_PATH)

    df = load_sales_data()
    logger.info(f"📊 Datos cargados: {len(df)} días de historial")

    df = engineer_features(df)
    logger.info("🔧 Features calculadas")

    model_results = train_revenue_model(df)
    logger.info("🎯 Modelo entrenado")

    ai_insights = generate_openai_insights(df, model_results)
    logger.info("🧠 Insights generados")

    output = {
        "generated_at": datetime.now().isoformat(),
        "modelo_ml": model_results,
        "ai_insights": ai_insights,
        "metadata": {
            "dias_historial": len(df),
            "openai_disponible": bool(OPENAI_API_KEY)
        }
    }

    save_results(output, "ai_predictions.json")
    logger.info("✅ Predicciones de IA completadas")


if __name__ == "__main__":
    main()
