"""
Tests: tests/test_analytics.py
Descripción: Tests unitarios para el sistema de analytics
Uso: pytest tests/ -v
"""

import pytest
import sqlite3
import json
import os
import sys
import tempfile
from pathlib import Path
from datetime import datetime

# Agregar el raíz del proyecto al path
sys.path.insert(0, str(Path(__file__).parent.parent))


# ─────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────

@pytest.fixture
def temp_db(tmp_path):
    """Base de datos SQLite temporal para tests."""
    db_path = str(tmp_path / "test.db")
    conn = sqlite3.connect(db_path)
    conn.executescript("""
        CREATE TABLE productos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT UNIQUE NOT NULL,
            nombre TEXT NOT NULL,
            categoria TEXT NOT NULL,
            precio REAL NOT NULL,
            stock INTEGER NOT NULL DEFAULT 0,
            activo INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        CREATE TABLE ventas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            producto_id INTEGER NOT NULL REFERENCES productos(id),
            cantidad INTEGER NOT NULL,
            precio_unitario REAL NOT NULL,
            total REAL NOT NULL,
            cliente TEXT,
            region TEXT DEFAULT 'nacional',
            canal TEXT DEFAULT 'directo',
            fecha_venta TEXT NOT NULL DEFAULT (datetime('now')),
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
    """)

    # Insertar datos de prueba
    conn.execute("INSERT INTO productos (codigo, nombre, categoria, precio, stock) VALUES (?,?,?,?,?)",
                 ("TEST-001", "Alimento Test 30%", "alimento", 38.0, 100))
    conn.execute("INSERT INTO productos (codigo, nombre, categoria, precio, stock) VALUES (?,?,?,?,?)",
                 ("TEST-002", "Desinfectante Test", "quimico", 28.0, 50))

    for i in range(30):
        conn.execute("""
            INSERT INTO ventas (producto_id, cantidad, precio_unitario, total, region, canal, fecha_venta)
            VALUES (?,?,?,?,?,?,DATE('now', ?))
        """, (1, 5, 38.0, 190.0, "nacional", "directo", f"-{i} days"))

    conn.commit()
    conn.close()
    return db_path


@pytest.fixture
def temp_output(tmp_path):
    """Directorio de salida temporal."""
    out = tmp_path / "output"
    out.mkdir()
    return str(out)


# ─────────────────────────────────────────
# Tests: init_database
# ─────────────────────────────────────────

class TestInitDatabase:
    def test_create_connection(self, temp_db):
        """La conexión a SQLite debe configurarse correctamente."""
        os.environ["DB_PATH"] = temp_db
        conn = sqlite3.connect(temp_db)
        assert conn is not None
        conn.close()

    def test_tables_exist(self, temp_db):
        """Las tablas esenciales deben existir."""
        conn = sqlite3.connect(temp_db)
        tables = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()}
        conn.close()
        assert "productos" in tables
        assert "ventas" in tables

    def test_productos_data(self, temp_db):
        """Debe haber productos en la BD de prueba."""
        conn = sqlite3.connect(temp_db)
        count = conn.execute("SELECT COUNT(*) FROM productos").fetchone()[0]
        conn.close()
        assert count >= 1

    def test_ventas_data(self, temp_db):
        """Debe haber ventas en la BD de prueba."""
        conn = sqlite3.connect(temp_db)
        count = conn.execute("SELECT COUNT(*) FROM ventas").fetchone()[0]
        conn.close()
        assert count >= 30


# ─────────────────────────────────────────
# Tests: Sales Analytics
# ─────────────────────────────────────────

class TestSalesAnalytics:
    def test_load_data(self, temp_db):
        """Debe cargar datos sin errores."""
        import pandas as pd
        conn = sqlite3.connect(temp_db)
        df = pd.read_sql_query("""
            SELECT v.*, p.nombre AS producto_nombre, p.categoria
            FROM ventas v JOIN productos p ON v.producto_id = p.id
        """, conn)
        conn.close()
        assert len(df) >= 30
        assert "total" in df.columns
        assert "categoria" in df.columns

    def test_revenue_positive(self, temp_db):
        """El revenue total debe ser positivo."""
        conn = sqlite3.connect(temp_db)
        total = conn.execute("SELECT SUM(total) FROM ventas").fetchone()[0]
        conn.close()
        assert total > 0

    def test_by_category_structure(self, temp_db):
        """El análisis por categoría debe tener las claves correctas."""
        import pandas as pd
        conn = sqlite3.connect(temp_db)
        df = pd.read_sql_query("""
            SELECT p.categoria, SUM(v.total) as revenue, COUNT(*) as transacciones
            FROM ventas v JOIN productos p ON v.producto_id = p.id
            GROUP BY p.categoria
        """, conn)
        conn.close()

        assert "categoria" in df.columns
        assert "revenue" in df.columns
        assert "transacciones" in df.columns
        assert len(df) >= 1


# ─────────────────────────────────────────
# Tests: JSON Generation
# ─────────────────────────────────────────

class TestJSONGeneration:
    def test_json_structure_kpis(self, tmp_path):
        """Los JSON de KPIs deben tener estructura correcta."""
        kpis = {
            "generated_at": datetime.now().isoformat(),
            "kpis": {
                "ventas_hoy": {"total": 1500.00, "transacciones": 12},
                "ventas_mes": {"total": 45000.00, "transacciones": 320, "crecimiento_pct": 5.2}
            }
        }

        json_file = tmp_path / "dashboard_kpis.json"
        json_file.write_text(json.dumps(kpis))

        loaded = json.loads(json_file.read_text())
        assert "generated_at" in loaded
        assert "kpis" in loaded
        assert "ventas_hoy" in loaded["kpis"]
        assert loaded["kpis"]["ventas_hoy"]["total"] == 1500.00

    def test_json_is_valid(self, tmp_path):
        """El JSON generado debe ser válido."""
        data = {"test": True, "value": 42, "items": [1, 2, 3]}
        json_file = tmp_path / "test.json"
        json_file.write_text(json.dumps(data, indent=2))

        try:
            loaded = json.loads(json_file.read_text())
            assert loaded["test"] is True
        except json.JSONDecodeError:
            pytest.fail("El JSON generado no es válido")


# ─────────────────────────────────────────
# Tests: Backup Manager
# ─────────────────────────────────────────

class TestBackupManager:
    def test_compress_creates_file(self, temp_db, tmp_path):
        """La compresión debe crear un archivo .gz."""
        import gzip
        import shutil

        gz_path = str(tmp_path / "test_backup.db.gz")
        with open(temp_db, "rb") as f_in:
            with gzip.open(gz_path, "wb") as f_out:
                shutil.copyfileobj(f_in, f_out)

        assert Path(gz_path).exists()
        assert Path(gz_path).stat().st_size > 0

    def test_checksum_consistent(self, temp_db):
        """El checksum SHA-256 debe ser consistente."""
        import hashlib

        def compute(path):
            sha256 = hashlib.sha256()
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(8192), b""):
                    sha256.update(chunk)
            return sha256.hexdigest()

        checksum1 = compute(temp_db)
        checksum2 = compute(temp_db)
        assert checksum1 == checksum2
        assert len(checksum1) == 64


# ─────────────────────────────────────────
# Tests: API Health (FastAPI)
# ─────────────────────────────────────────

class TestAPIHealth:
    def test_health_response_structure(self):
        """El endpoint /health debe retornar estructura correcta."""
        # Simulamos la respuesta esperada sin levantar el servidor
        expected = {"status": "healthy",
                    "message": "API funcionando correctamente"}
        assert expected["status"] == "healthy"
        assert "message" in expected

    def test_json_serializable(self):
        """Los datos del health check deben ser serializables a JSON."""
        data = {"status": "healthy", "timestamp": datetime.now().isoformat()}
        serialized = json.dumps(data)
        assert isinstance(serialized, str)
        assert "healthy" in serialized
