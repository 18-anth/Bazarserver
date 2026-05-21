"""
Script: upload_to_firebase.py
Descripción: Sube los JSON generados a Firebase Realtime Database / Firestore
             para sincronización con la app Flutter
Uso: python scripts/upload_to_firebase.py
"""

import os
import json
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s | %(levelname)s | %(message)s')
logger = logging.getLogger(__name__)

JSON_DIR = os.getenv("JSON_OUTPUT", "data/json")
FIREBASE_PROJECT_ID = os.getenv("FIREBASE_PROJECT_ID", "")
FIREBASE_CREDENTIALS = os.getenv("FIREBASE_CREDENTIALS", "")


def load_json_files() -> dict:
    """Carga todos los JSON generados del directorio."""
    data = {}
    json_dir = Path(JSON_DIR)

    if not json_dir.exists():
        logger.warning(f"Directorio JSON no encontrado: {JSON_DIR}")
        return data

    for json_file in json_dir.glob("*.json"):
        try:
            with open(json_file, "r", encoding="utf-8") as f:
                key = json_file.stem  # nombre sin extensión
                data[key] = json.load(f)
                logger.info(f"📂 Cargado: {json_file.name}")
        except json.JSONDecodeError as e:
            logger.error(f"❌ Error al leer {json_file.name}: {e}")

    return data


def upload_to_firebase(data: dict) -> None:
    """Sube datos a Firebase Realtime Database."""
    if not FIREBASE_CREDENTIALS or not FIREBASE_PROJECT_ID:
        logger.warning(
            "Credenciales Firebase no configuradas. Guardando localmente.")
        # En local, simplemente logueamos que se haría el upload
        for key in data:
            logger.info(f"  [SIMULADO] Subiendo nodo: /analytics/{key}")
        return

    try:
        import firebase_admin
        from firebase_admin import credentials, db

        cred_dict = json.loads(FIREBASE_CREDENTIALS)
        cred = credentials.Certificate(cred_dict)

        if not firebase_admin._apps:
            firebase_admin.initialize_app(cred, {
                "databaseURL": os.getenv("FIREBASE_DB_URL", f"https://{FIREBASE_PROJECT_ID}.firebaseio.com")
            })

        ref = db.reference("/analytics")
        for key, value in data.items():
            ref.child(key).set(value)
            logger.info(f"✅ Firebase actualizado: /analytics/{key}")

        logger.info("✅ Sincronización con Firebase completada")

    except ImportError:
        logger.warning(
            "firebase_admin no instalado. Guardando JSON localmente.")
    except Exception as e:
        logger.error(f"❌ Error Firebase: {e}")
        raise


def main() -> None:
    logger.info("=" * 60)
    logger.info("🔥 SUBIENDO DATOS A FIREBASE")
    logger.info("=" * 60)

    data = load_json_files()
    if not data:
        logger.warning("No se encontraron archivos JSON para subir.")
        return

    logger.info(f"📊 Archivos encontrados: {len(data)}")
    upload_to_firebase(data)
    logger.info("✅ Proceso completado")


if __name__ == "__main__":
    main()
