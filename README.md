# Bazar & Papelería Nicole — Analytics Platform

> **Motor de analytics empresarial** construido sobre GitHub Actions + Python 3.10

[![Nicole Analytics](https://github.com/TU_USUARIO/TU_REPO/actions/workflows/nicole_analytics.yml/badge.svg)](https://github.com/TU_USUARIO/TU_REPO/actions)
[![Nicole CI/CD](https://github.com/TU_USUARIO/TU_REPO/actions/workflows/nicole_ci_cd.yml/badge.svg)](https://github.com/TU_USUARIO/TU_REPO/actions)
[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://python.org)
[![Tests](https://img.shields.io/badge/tests-19%20passed-brightgreen.svg)](#tests)

---

## 🏗️ Arquitectura del Sistema

```bash
Flutter Desktop/Web App (Windows/macOS)
        ↓
    bazarnicole.db (SQLite local)
        ↓
GitHub Repository
        ↓
GitHub Actions (Motor de Automatización)
        ↓
python_engine/ (Analytics Engine)
   ├── ETL — Validación de calidad de datos
   ├── Sales Analytics (Pandas + KPIs)
   ├── Inventory Analytics (stock, alertas)
   ├── Cash Analytics (caja, créditos)
   ├── AI Insights (offline + OpenAI opcional)
   ├── Sales Forecast (LinearRegression 30 días)
   ├── Report Generator (PDF ejecutivo + CSV)
   └── Backup Manager (gzip + SHA-256)
        ↓
dashboards/*.json   ← Flutter consume estos archivos
reports/nicole/     ← PDF y CSV ejecutivos
backups/nicole/     ← Backups comprimidos de la BD
```

---

## 📁 Estructura del Proyecto

```bash
serverprueva/
├── .github/
│   └── workflows/
│       ├── nicole_analytics.yml    ← Analytics diario (06:00 UTC)
│       ├── nicole_backup.yml       ← Backup diario (02:00 UTC)
│       ├── nicole_ai_reports.yml   ← IA + PDF semanal (lunes)
│       └── nicole_ci_cd.yml        ← CI/CD: lint + tests + pipeline completo
│
├── python_engine/                  ← Motor principal (Nicole)
│   ├── database/
│   │   ├── connection.py           ← Conexión centralizada a bazarnicole.db
│   │   └── seed.py                 ← Genera BD de ejemplo para CI/CD
│   ├── analytics/
│   │   ├── sales_analytics.py      ← KPIs ventas → sales_dashboard.json
│   │   ├── inventory_analytics.py  ← Stock, alertas → inventory_dashboard.json
│   │   └── cash_analytics.py       ← Caja, créditos → cash_dashboard.json
│   ├── ai/
│   │   ├── business_insights.py    ← Insights OpenAI + fallback offline
│   │   └── sales_forecast.py       ← Forecast 30 días (LinearRegression)
│   ├── dashboards/
│   │   └── build_flutter_dashboard.py  ← JSON maestro para Flutter
│   ├── etl/
│   │   └── etl_pipeline.py         ← Validación y calidad de datos
│   ├── reports/
│   │   └── generate_reports.py     ← PDF ejecutivo + 3 CSVs
│   └── utils/
│       └── backup.py               ← Backup gzip + SHA-256 + retención
│
├── dashboards/                     ← JSONs generados (consumidos por Flutter)
│   ├── flutter_dashboard.json      ← Payload maestro (~21 KB)
│   ├── sales_dashboard.json
│   ├── inventory_dashboard.json
│   ├── cash_dashboard.json
│   ├── ai_insights.json
│   ├── sales_forecast.json
│   └── etl_report.json
│
├── reports/nicole/                 ← Reportes generados
│   ├── reporte_ejecutivo_*.pdf
│   ├── ventas_top_productos_*.csv
│   ├── inventario_alertas_*.csv
│   └── caja_metodos_pago_*.csv
│
├── backups/nicole/                 ← Backups de bazarnicole.db
│   └── bazarnicole_YYYYMMDD_*.db.gz
│
├── data/
│   └── bazarnicole.db              ← BD SQLite principal (2 locales, 18 tablas)
│
├── tests/
│   └── test_nicole.py              ← 19 tests unitarios (pytest)
│
├── main.py                         ← FastAPI application
└── requirements.txt
```

---

## ⚙️ Workflows de GitHub Actions

### 1. 📊 Analytics Diario (`nicole_analytics.yml`)

| Trigger       | Frecuencia                                             |
| ------------- | ------------------------------------------------------ |
| Cron          | Diario 06:00 UTC                                       |
| Push a `main` | Cuando cambia `python_engine/` o `data/bazarnicole.db` |
| Manual        | `workflow_dispatch` con parámetro `periodo_dias`       |

**Secuencia de ejecución:**

1. Seed DB si no existe → ETL (calidad de datos) → Sales Analytics → Inventory Analytics → Cash Analytics → Dashboard Flutter → Artefactos

### 2. 💾 Backup Automático (`nicole_backup.yml`)

- Cron diario a las 02:00 UTC
- Comprime `bazarnicole.db` en gzip con checksum SHA-256
- Retención configurable (default: 30 días)
- Sube backup como artifact de GitHub Actions

### 3. 🤖 IA + Reportes (`nicole_ai_reports.yml`)

- Cron semanal los lunes a las 07:00 UTC
- Forecast de ventas 30 días (LinearRegression)
- Insights empresariales: OpenAI GPT-4o-mini (si hay `OPENAI_API_KEY`) o modo offline estadístico
- PDF ejecutivo + 3 CSVs como artefactos

### 4. 🔄 CI/CD (`nicole_ci_cd.yml`)

- Lint con `ruff` en cada PR/push
- Tests completos (19 tests)
- Pipeline de integración completo en cada merge a `main`

---

## 🔑 Configuración de Secrets

## **GitHub → Settings → Secrets and variables → Actions → New repository secret**

```bash
OPENAI_API_KEY    → API Key OpenAI GPT-4o-mini (opcional — funciona sin ella)
```

> La plataforma opera completamente sin Firebase, GCS ni servicios cloud externos.
> La IA tiene modo offline completo cuando no hay `OPENAI_API_KEY`.

---

## 🚀 Inicio Rápido Local

```bash
# 1. Activar entorno virtual
source .venv/bin/activate   # macOS/Linux
# .venv\Scripts\activate    # Windows

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Generar BD de ejemplo (si no existe bazarnicole.db)
python -m python_engine.database.seed

# 4. Ejecutar pipeline completo
python -m python_engine.etl.etl_pipeline
python -m python_engine.analytics.sales_analytics
python -m python_engine.analytics.inventory_analytics
python -m python_engine.analytics.cash_analytics
python -m python_engine.ai.sales_forecast
python -m python_engine.ai.business_insights
python -m python_engine.dashboards.build_flutter_dashboard
python -m python_engine.reports.generate_reports
python -m python_engine.utils.backup

# 5. Tests
/opt/homebrew/bin/python3.10 -m pytest tests/test_nicole.py -v
```

---

## 📱 Integración Flutter

El app Flutter Desktop/Web lee `flutter_dashboard.json` directamente (sin Firebase):

```dart
// Flutter: cargar dashboard desde archivo local
final file = File('dashboards/flutter_dashboard.json');
final data = jsonDecode(await file.readAsString());

final revenue = data['kpis_portada']['revenue_total'];
final sinStock = data['kpis_portada']['sin_stock'];
final insights = data['ia']['insights'] as List;
```

| JSON                       | Descripción                        | Generado por                 |
| -------------------------- | ---------------------------------- | ---------------------------- |
| `flutter_dashboard.json`   | Payload maestro con todos los KPIs | `build_flutter_dashboard.py` |
| `sales_dashboard.json`     | Revenue, tendencias, top productos | `sales_analytics.py`         |
| `inventory_dashboard.json` | Stock, alertas, valor inventario   | `inventory_analytics.py`     |
| `cash_dashboard.json`      | Caja, métodos de pago, créditos    | `cash_analytics.py`          |
| `ai_insights.json`         | Insights empresariales IA          | `business_insights.py`       |
| `sales_forecast.json`      | Predicción 30 días                 | `sales_forecast.py`          |

---

## 🏪 Base de Datos

**Archivo:** `data/bazarnicole.db` (SQLite — esquema basado en `database_service.dart`)

| Tabla                               | Descripción                                         |
| ----------------------------------- | --------------------------------------------------- |
| `stores`                            | 2 locales: Bazar y Tienda                           |
| `categories`                        | 46 categorías (peluches, carteras, cuadernos, etc.) |
| `products`                          | 227 productos con precio de costo y venta           |
| `inventory`                         | Stock por producto y local                          |
| `sales` + `sale_items`              | Ventas e ítems detallados                           |
| `sale_payments` + `payment_methods` | Métodos de pago (efectivo, transferencia, tarjeta)  |
| `cash_sessions` + `cash_movements`  | Sesiones de caja por local                          |
| `credit_sales` + `credit_payments`  | Ventas a crédito y cobros                           |
| `clients` + `suppliers`             | Clientes y proveedores                              |

---

## 🛠️ Stack Tecnológico

| Capa           | Tecnología                                       |
| -------------- | ------------------------------------------------ |
| Analytics      | Pandas + NumPy + scikit-learn                    |
| IA / Forecast  | LinearRegression + OpenAI GPT-4o-mini (opcional) |
| BD             | SQLite (`bazarnicole.db`)                        |
| Reportes       | fpdf2 + CSV nativo                               |
| Mobile/Desktop | Flutter (Windows / macOS)                        |
| CI/CD          | GitHub Actions                                   |
| Tests          | pytest (19/19 passing)                           |

---

## 🔒 Seguridad

- ✅ Sin credenciales en código — solo variables de entorno y GitHub Secrets
- ✅ Sin Firebase ni servicios cloud requeridos
- ✅ Backup con SHA-256 checksum de integridad
- ✅ `DB_PATH` configurable via env var (dev/staging/prod sin cambiar código)
- ✅ IA con fallback offline completo

---

### _Bazar & Papelería Nicole — Analytics Platform v2.0.0 | Python 3.10_
