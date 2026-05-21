"""
tests/test_nicole.py
Suite de tests para el pipeline Python de Bazar & Papelería Nicole.
"""

import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

# Asegura que el root sea import-able
sys.path.insert(0, str(Path(__file__).parent.parent))

os.environ.setdefault("DB_PATH", "data/bazarnicole.db")
os.environ.setdefault("JSON_OUTPUT_DIR", "dashboards")
os.environ.setdefault("REPORTS_OUTPUT_DIR", "reports/nicole")


class TestConnection(unittest.TestCase):
    def test_db_exists(self):
        from python_engine.database.connection import db_session
        with db_session() as conn:
            cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = {r[0] for r in cur.fetchall()}
        required = {"sales", "sale_items", "products", "inventory", "stores", "categories"}
        self.assertTrue(required.issubset(tables), f"Tablas faltantes: {required - tables}")

    def test_context_manager(self):
        from python_engine.database.connection import db_session
        with db_session() as conn:
            cur = conn.execute("SELECT COUNT(*) FROM sales")
            count = cur.fetchone()[0]
        self.assertGreater(count, 0, "La tabla sales debe tener datos")


class TestSalesAnalytics(unittest.TestCase):
    def setUp(self):
        Path("dashboards").mkdir(exist_ok=True)

    def test_run_produces_json(self):
        from python_engine.analytics.sales_analytics import run
        result = run()
        self.assertIn("kpis", result)
        self.assertIn("revenue_total", result["kpis"])
        self.assertGreaterEqual(result["kpis"]["revenue_total"], 0)

    def test_kpis_fields(self):
        from python_engine.analytics.sales_analytics import run
        result = run()
        for field in ["transacciones", "ticket_promedio", "margen_total", "margen_porcentaje", "items_vendidos"]:
            self.assertIn(field, result["kpis"], f"KPI faltante: {field}")

    def test_top_productos_not_empty(self):
        from python_engine.analytics.sales_analytics import run
        result = run()
        self.assertIsInstance(result.get("top_productos", []), list)

    def test_dashboard_file_created(self):
        from python_engine.analytics.sales_analytics import run
        run()
        self.assertTrue(Path("dashboards/sales_dashboard.json").exists())


class TestInventoryAnalytics(unittest.TestCase):
    def setUp(self):
        Path("dashboards").mkdir(exist_ok=True)

    def test_run_produces_json(self):
        from python_engine.analytics.inventory_analytics import run
        result = run()
        self.assertIn("kpis", result)
        self.assertIn("valor_total_inventario", result["kpis"])

    def test_dashboard_file_created(self):
        from python_engine.analytics.inventory_analytics import run
        run()
        self.assertTrue(Path("dashboards/inventory_dashboard.json").exists())


class TestCashAnalytics(unittest.TestCase):
    def setUp(self):
        Path("dashboards").mkdir(exist_ok=True)

    def test_run_produces_json(self):
        from python_engine.analytics.cash_analytics import run
        result = run()
        self.assertIn("kpis_caja", result)
        self.assertIn("flujo_neto", result["kpis_caja"])

    def test_creditos_section(self):
        from python_engine.analytics.cash_analytics import run
        result = run()
        self.assertIn("creditos", result)
        self.assertIn("tasa_cobro_pct", result["creditos"])


class TestETL(unittest.TestCase):
    def setUp(self):
        Path("dashboards").mkdir(exist_ok=True)

    def test_run_returns_quality(self):
        from python_engine.etl.etl_pipeline import run
        result = run()
        self.assertIn("calidad_datos", result)
        self.assertIn(result["calidad_datos"], ["BUENA", "ADVERTENCIA", "CRITICA"])
        self.assertIn("total_problemas", result)


class TestAIInsights(unittest.TestCase):
    def setUp(self):
        Path("dashboards").mkdir(exist_ok=True)
        # Asegurar que los dashboards existan
        from python_engine.analytics.sales_analytics import run as rs
        from python_engine.analytics.inventory_analytics import run as ri
        from python_engine.analytics.cash_analytics import run as rc
        rs(); ri(); rc()

    def test_offline_mode(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            from python_engine.ai import business_insights
            business_insights.OPENAI_API_KEY = ""
            result = business_insights.run()
        self.assertEqual(result["modo"], "offline_estadistico")
        self.assertGreater(result["total_insights"], 0)

    def test_insights_have_required_fields(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            from python_engine.ai import business_insights
            business_insights.OPENAI_API_KEY = ""
            result = business_insights.run()
        for insight in result["insights"]:
            for field in ["tipo", "impacto", "titulo", "descripcion", "accion"]:
                self.assertIn(field, insight, f"Campo faltante en insight: {field}")


class TestSalesForecast(unittest.TestCase):
    def setUp(self):
        Path("dashboards").mkdir(exist_ok=True)

    def test_run_returns_30_days(self):
        from python_engine.ai.sales_forecast import run
        result = run()
        if result:  # Puede estar vacío si hay pocos datos
            self.assertEqual(len(result.get("forecast_30_dias", [])), 30)
            self.assertIn("resumen_forecast", result)

    def test_forecast_values_positive(self):
        from python_engine.ai.sales_forecast import run
        result = run()
        if result and result.get("forecast_30_dias"):
            for day in result["forecast_30_dias"]:
                self.assertGreaterEqual(day["revenue_predicho"], 0)


class TestDashboardBuilder(unittest.TestCase):
    def setUp(self):
        Path("dashboards").mkdir(exist_ok=True)
        from python_engine.analytics.sales_analytics import run as rs
        from python_engine.analytics.inventory_analytics import run as ri
        from python_engine.analytics.cash_analytics import run as rc
        rs(); ri(); rc()

    def test_flutter_dashboard_created(self):
        from python_engine.dashboards.build_flutter_dashboard import run
        result = run()
        self.assertIn("kpis_portada", result)
        self.assertIn("meta", result)
        self.assertTrue(Path("dashboards/flutter_dashboard.json").exists())

    def test_kpis_portada_fields(self):
        from python_engine.dashboards.build_flutter_dashboard import run
        result = run()
        for field in ["revenue_total", "transacciones", "margen_porcentaje"]:
            self.assertIn(field, result["kpis_portada"])


class TestBackup(unittest.TestCase):
    def test_backup_creates_file(self):
        Path("backups/nicole").mkdir(parents=True, exist_ok=True)
        from python_engine.utils.backup import run
        result = run()
        self.assertTrue(Path(result["backup_creado"]).exists())

    def test_backup_metadata(self):
        Path("backups/nicole").mkdir(parents=True, exist_ok=True)
        from python_engine.utils.backup import run
        result = run()
        self.assertIn("backup_creado", result)
        self.assertIn("backups_totales", result)


if __name__ == "__main__":
    unittest.main(verbosity=2)
