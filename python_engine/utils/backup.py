"""
python_engine/utils/backup.py
Backup comprimido (gzip) de bazarnicole.db con checksum SHA-256.
Sin Firebase — backup local con retención configurable.
"""

import gzip
import hashlib
import json
import logging
import os
import shutil
from datetime import datetime, timedelta
from pathlib import Path

logger = logging.getLogger(__name__)

DB_PATH     = Path(os.getenv("DB_PATH", "data/bazarnicole.db"))
BACKUP_DIR  = Path(os.getenv("BACKUP_DIR", "backups/nicole"))
KEEP_DAYS   = int(os.getenv("BACKUP_KEEP_DAYS", "30"))
TS          = datetime.now().strftime("%Y%m%d_%H%M%S")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def create_backup() -> Path:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"BD no encontrada: {DB_PATH}")

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    out = BACKUP_DIR / f"bazarnicole_{TS}.db.gz"

    with open(DB_PATH, "rb") as f_in, gzip.open(out, "wb") as f_out:
        shutil.copyfileobj(f_in, f_out)

    checksum = sha256(DB_PATH)
    size_mb  = DB_PATH.stat().st_size / (1024 * 1024)

    meta = {
        "archivo": str(out),
        "origen":  str(DB_PATH),
        "sha256":  checksum,
        "size_mb": round(size_mb, 3),
        "timestamp": datetime.now().isoformat(),
    }
    meta_path = out.with_suffix(".gz.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    logger.info(f"✅ Backup: {out.name} | {size_mb:.2f} MB | SHA256: {checksum[:12]}...")
    return out


def purge_old_backups() -> int:
    cutoff = datetime.now() - timedelta(days=KEEP_DAYS)
    removed = 0
    for f in sorted(BACKUP_DIR.glob("bazarnicole_*.db.gz")):
        try:
            ts_str = f.stem.replace("bazarnicole_", "").replace(".db", "")
            file_dt = datetime.strptime(ts_str, "%Y%m%d_%H%M%S")
            if file_dt < cutoff:
                f.unlink()
                meta = f.with_suffix(".gz.json")
                if meta.exists():
                    meta.unlink()
                removed += 1
        except ValueError:
            continue
    if removed:
        logger.info(f"🗑  Backups eliminados (>{KEEP_DAYS} días): {removed}")
    return removed


def run() -> dict:
    backup_file = create_backup()
    purged = purge_old_backups()

    # Inventario de backups actuales
    backups = sorted(BACKUP_DIR.glob("bazarnicole_*.db.gz"))
    return {
        "backup_creado": str(backup_file),
        "backups_totales": len(backups),
        "backups_eliminados": purged,
        "politica_retencion_dias": KEEP_DAYS,
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    result = run()
    print(json.dumps(result, indent=2))
