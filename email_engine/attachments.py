"""
email_engine/attachments.py
Helpers para construir adjuntos MIME desde archivos o bytes.
"""

import base64
import json
import mimetypes
from email.mime.application import MIMEApplication
from email.mime.base import MIMEBase
from email import encoders
from pathlib import Path


def build_attachment(att: dict) -> MIMEBase:
    """
    Construye un adjunto MIME desde:
      att = {
          "path": "/ruta/al/archivo",         # OR
          "data": b"...",                       # bytes directos
          "data_b64": "JVBERi0...",            # base64 string (PDF desde Flutter)
          "filename": "reporte.pdf",
          "mimetype": "application/pdf",       # opcional
      }
    """
    filename = att.get("filename", "adjunto")
    mimetype = att.get("mimetype") or _guess_mime(filename)
    maintype, subtype = mimetype.split("/", 1)

    data = _resolve_data(att)

    part = MIMEApplication(data, Name=filename)
    part["Content-Disposition"] = f'attachment; filename="{filename}"'
    return part


def from_file(path: str, filename: str | None = None) -> dict:
    """Helper — crea dict de adjunto desde una ruta de archivo."""
    p = Path(path)
    return {"path": str(p), "filename": filename or p.name}


def from_bytes(data: bytes, filename: str, mimetype: str = "application/octet-stream") -> dict:
    """Helper — crea dict de adjunto desde bytes."""
    return {"data": data, "filename": filename, "mimetype": mimetype}


def from_b64(b64_string: str, filename: str, mimetype: str = "application/pdf") -> dict:
    """Helper — crea dict de adjunto desde string base64 (PDF de Flutter)."""
    return {"data_b64": b64_string, "filename": filename, "mimetype": mimetype}


def from_json(obj: dict | list, filename: str = "data.json") -> dict:
    """Helper — serializa un dict/list como adjunto JSON."""
    data = json.dumps(obj, ensure_ascii=False, indent=2).encode("utf-8")
    return {"data": data, "filename": filename, "mimetype": "application/json"}


# ──────────────────────────────────────────────────────────────────────────────

def _resolve_data(att: dict) -> bytes:
    if "data_b64" in att:
        return base64.b64decode(att["data_b64"])
    if "data" in att:
        return att["data"]
    if "path" in att:
        return Path(att["path"]).read_bytes()
    raise ValueError(f"El adjunto no tiene 'data', 'data_b64' ni 'path': {att}")


def _guess_mime(filename: str) -> str:
    mime, _ = mimetypes.guess_type(filename)
    return mime or "application/octet-stream"
