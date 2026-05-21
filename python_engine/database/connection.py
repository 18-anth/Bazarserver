"""
python_engine/database/connection.py
Conexión centralizada a bazarnicole.db — Bazar & Papelería Nicole
Esquema basado en el DatabaseService Flutter de la app.
"""

import logging
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

logger = logging.getLogger(__name__)

# La BD principal. En CI/CD se puede sobreescribir con DB_PATH.
_DEFAULT_DB = Path(__file__).resolve().parents[2] / "data" / "bazarnicole.db"
DB_PATH = Path(os.getenv("DB_PATH", str(_DEFAULT_DB)))


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Abre y configura una conexión a la BD."""
    if not db_path.exists():
        raise FileNotFoundError(
            f"Base de datos no encontrada: {db_path}\n"
            "Ejecuta: python python_engine/database/seed.py  para crearla."
        )
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA cache_size=-32768")   # 32 MB
    conn.execute("PRAGMA temp_store=MEMORY")
    return conn


@contextmanager
def db_session(db_path: Path = DB_PATH) -> Generator[sqlite3.Connection, None, None]:
    """Context manager que abre y cierra la conexión automáticamente."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
