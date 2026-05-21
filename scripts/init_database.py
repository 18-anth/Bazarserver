"""
Script: init_database.py
Descripción: Inicializa y siembra la base de datos SQLite con datos de ejemplo
Uso: python scripts/init_database.py
"""

import sqlite3
import os
import json
import logging
import random
from datetime import datetime, timedelta
from pathlib import Path

# Configurar logging profesional
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(name)s | %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)


DB_PATH = os.getenv("DB_PATH", "data/analytics.db")


def create_connection(db_path: str) -> sqlite3.Connection:
    """Crea conexión a SQLite con configuración optimizada."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")      # Escrituras concurrentes
    conn.execute("PRAGMA synchronous=NORMAL")    # Balance velocidad/seguridad
    conn.execute("PRAGMA cache_size=-64000")     # 64 MB de caché
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def create_tables(conn: sqlite3.Connection) -> None:
    """Crea todas las tablas del sistema."""
    logger.info("Creando tablas del sistema...")

    conn.executescript("""
        -- Tabla de productos
        CREATE TABLE IF NOT EXISTS productos (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo      TEXT UNIQUE NOT NULL,
            nombre      TEXT NOT NULL,
            categoria   TEXT NOT NULL,
            precio      REAL NOT NULL CHECK(precio > 0),
            stock       INTEGER NOT NULL DEFAULT 0,
            activo      INTEGER NOT NULL DEFAULT 1,
            created_at  TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
        );

        -- Tabla de ventas
        CREATE TABLE IF NOT EXISTS ventas (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            producto_id     INTEGER NOT NULL REFERENCES productos(id),
            cantidad        INTEGER NOT NULL CHECK(cantidad > 0),
            precio_unitario REAL NOT NULL,
            total           REAL NOT NULL,
            cliente         TEXT,
            region          TEXT DEFAULT 'nacional',
            canal           TEXT DEFAULT 'directo',
            fecha_venta     TEXT NOT NULL DEFAULT (datetime('now')),
            created_at      TEXT NOT NULL DEFAULT (datetime('now'))
        );

        -- Tabla de inventario
        CREATE TABLE IF NOT EXISTS inventario (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            producto_id     INTEGER NOT NULL REFERENCES productos(id),
            tipo_movimiento TEXT NOT NULL CHECK(tipo_movimiento IN ('entrada','salida','ajuste')),
            cantidad        INTEGER NOT NULL,
            motivo          TEXT,
            created_at      TEXT NOT NULL DEFAULT (datetime('now'))
        );

        -- Tabla de analytics procesados (caché de resultados)
        CREATE TABLE IF NOT EXISTS analytics_cache (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            metric_key  TEXT UNIQUE NOT NULL,
            metric_data TEXT NOT NULL,
            computed_at TEXT NOT NULL DEFAULT (datetime('now')),
            expires_at  TEXT
        );

        -- Tabla de logs del sistema
        CREATE TABLE IF NOT EXISTS system_logs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            level       TEXT NOT NULL,
            component   TEXT NOT NULL,
            message     TEXT NOT NULL,
            metadata    TEXT,
            created_at  TEXT NOT NULL DEFAULT (datetime('now'))
        );

        -- Índices para rendimiento
        CREATE INDEX IF NOT EXISTS idx_ventas_fecha     ON ventas(fecha_venta);
        CREATE INDEX IF NOT EXISTS idx_ventas_producto  ON ventas(producto_id);
        CREATE INDEX IF NOT EXISTS idx_ventas_region    ON ventas(region);
        CREATE INDEX IF NOT EXISTS idx_productos_cat    ON productos(categoria);
    """)

    conn.commit()
    logger.info("✅ Tablas creadas correctamente")


def seed_sample_data(conn: sqlite3.Connection) -> None:
    """Inserta datos de ejemplo realistas para camaronicultura."""
    logger.info("Sembrando datos de ejemplo...")

    # Verificar si ya hay datos
    count = conn.execute("SELECT COUNT(*) FROM productos").fetchone()[0]
    if count > 0:
        logger.info("Base de datos ya tiene datos. Omitiendo seed.")
        return

    categorias = {
        "alimento": [
            ("ALI-001", "Alimento Iniciador 35%", 45.50),
            ("ALI-002", "Alimento Crecimiento 30%", 38.00),
            ("ALI-003", "Alimento Engorde 25%", 32.50),
            ("ALI-004", "Probiótico Camarón Pro", 120.00),
            ("ALI-005", "Prebiótico Natural", 95.00),
        ],
        "quimico": [
            ("QUI-001", "Desinfectante BioPool", 28.00),
            ("QUI-002", "Cal Hidratada Agrícola", 15.00),
            ("QUI-003", "Fertilizante Urea", 22.50),
            ("QUI-004", "Zeolita Natural", 18.00),
        ],
        "equipo": [
            ("EQU-001", "Aireador Paddle Wheel 1HP", 850.00),
            ("EQU-002", "Sensor pH Digital", 220.00),
            ("EQU-003", "Medidor Oxígeno Disuelto", 380.00),
            ("EQU-004", "Bomba Sumergible 2HP", 650.00),
        ],
        "servicio": [
            ("SRV-001", "Análisis de Agua Completo", 75.00),
            ("SRV-002", "Consultoría Técnica/día", 200.00),
            ("SRV-003", "Capacitación Personal", 350.00),
        ]
    }

    productos_data = []
    for cat, items in categorias.items():
        for codigo, nombre, precio in items:
            stock = random.randint(50, 500)
            productos_data.append((codigo, nombre, cat, precio, stock))

    conn.executemany(
        "INSERT OR IGNORE INTO productos (codigo, nombre, categoria, precio, stock) VALUES (?,?,?,?,?)",
        productos_data
    )

    # Generar ventas de los últimos 12 meses
    producto_ids = [r[0] for r in conn.execute(
        "SELECT id FROM productos").fetchall()]
    regiones = ["costa", "sierra", "oriente", "nacional", "exportacion"]
    canales = ["directo", "distribuidor", "online", "convenio"]
    clientes = [f"Cliente_{i:03d}" for i in range(1, 51)]

    ventas_data = []
    base_date = datetime.now()

    for days_ago in range(365):
        fecha = base_date - timedelta(days=days_ago)
        num_ventas = random.randint(2, 15)

        for _ in range(num_ventas):
            prod_id = random.choice(producto_ids)
            precio_row = conn.execute(
                "SELECT precio FROM productos WHERE id=?", (prod_id,)).fetchone()
            precio_base = precio_row[0]
            cantidad = random.randint(1, 50)
            variacion = random.uniform(0.9, 1.15)
            precio_venta = round(precio_base * variacion, 2)
            total = round(precio_venta * cantidad, 2)

            ventas_data.append((
                prod_id, cantidad, precio_venta, total,
                random.choice(clientes),
                random.choice(regiones),
                random.choice(canales),
                fecha.strftime("%Y-%m-%d %H:%M:%S")
            ))

    conn.executemany(
        """INSERT INTO ventas (producto_id, cantidad, precio_unitario, total,
           cliente, region, canal, fecha_venta)
           VALUES (?,?,?,?,?,?,?,?)""",
        ventas_data
    )

    conn.commit()
    total_productos = conn.execute(
        "SELECT COUNT(*) FROM productos").fetchone()[0]
    total_ventas = conn.execute("SELECT COUNT(*) FROM ventas").fetchone()[0]
    logger.info(
        f"✅ Datos insertados: {total_productos} productos, {total_ventas} ventas")


def log_event(conn: sqlite3.Connection, level: str, component: str, message: str, metadata: dict = None) -> None:
    """Inserta un log en la base de datos."""
    conn.execute(
        "INSERT INTO system_logs (level, component, message, metadata) VALUES (?,?,?,?)",
        (level, component, message, json.dumps(metadata) if metadata else None)
    )
    conn.commit()


def main() -> None:
    logger.info("=" * 60)
    logger.info("🗄️  INICIALIZANDO BASE DE DATOS")
    logger.info("=" * 60)
    logger.info(f"Ruta DB: {os.path.abspath(DB_PATH)}")

    conn = create_connection(DB_PATH)
    try:
        create_tables(conn)
        seed_sample_data(conn)

        log_event(conn, "INFO", "init_database", "Base de datos inicializada correctamente", {
            "db_path": DB_PATH,
            "timestamp": datetime.now().isoformat()
        })

        logger.info("✅ Base de datos lista para producción")
    except Exception as e:
        logger.error(f"❌ Error al inicializar DB: {e}")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
