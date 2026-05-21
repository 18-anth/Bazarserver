#!/usr/bin/env python3
"""
send_email.py — CLI principal para GitHub Actions.

Uso:
    python send_email.py --type sales_report
    python send_email.py --type stock_alert
    python send_email.py --type backup         --attachment backups/nicole/latest.db.gz
    python send_email.py --type analytics
    python send_email.py --type invoice        --recipient cliente@gmail.com --attachment exports/factura.pdf
    python send_email.py --type custom         --subject "Asunto" --body "body.html"

Variables de entorno requeridas:
    EMAIL_USER   → remitente Gmail (terrawasuffa@gmail.com)
    EMAIL_PASS   → App Password de Gmail (16 caracteres)
    TO_EMAIL     → destinatario por defecto

Opcionales:
    DB_PATH      → ruta a bazarnicole.db (default: data/bazarnicole.db)
"""

import argparse
import json
import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# ── Setup ──────────────────────────────────────────────────────────────────────
load_dotenv()
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# ── Credenciales ───────────────────────────────────────────────────────────────
EMAIL_USER = os.getenv("EMAIL_USER", "")
EMAIL_PASS = os.getenv("EMAIL_PASS", "")
TO_EMAIL   = os.getenv("TO_EMAIL", "")


def _require_env() -> None:
    missing = [k for k, v in {"EMAIL_USER": EMAIL_USER, "EMAIL_PASS": EMAIL_PASS, "TO_EMAIL": TO_EMAIL}.items() if not v]
    if missing:
        logger.error("❌ Variables de entorno faltantes: %s", missing)
        sys.exit(1)


# ── Importaciones del engine ────────────────────────────────────────────────────
from email_engine.sender import EmailSender
from email_engine import attachments as att_helper
import email_engine.templates as tpl


# ── Handlers por tipo ──────────────────────────────────────────────────────────

def handle_sales_report(sender: EmailSender, args) -> None:
    """Lee dashboards/sales_dashboard.json y envía reporte de ventas."""
    dash_path = Path("dashboards/sales_dashboard.json")
    data = json.loads(dash_path.read_text()) if dash_path.exists() else {}

    subject, html = tpl.sales_report(data)
    atts = []

    # Adjuntar CSV de top productos si existe
    for csv in Path("reports/nicole").glob("ventas_top_productos_*.csv"):
        atts.append(att_helper.from_file(str(csv)))
        break  # solo el más reciente

    sender.send(TO_EMAIL, subject, html, atts)
    logger.info("✅ Reporte de ventas enviado")


def handle_stock_alert(sender: EmailSender, args) -> None:
    """Lee dashboards/inventory_dashboard.json y envía alerta de stock bajo."""
    dash_path = Path("dashboards/inventory_dashboard.json")
    if not dash_path.exists():
        logger.warning("⚠️  No se encontró inventory_dashboard.json — omitiendo")
        return

    data = json.loads(dash_path.read_text())
    low = data.get("low_stock_products", [])
    if not low:
        logger.info("✅ Sin productos con stock bajo — correo no enviado")
        return

    subject, html = tpl.stock_alert(low)
    # Adjuntar inventario CSV
    atts = []
    for csv in Path("reports/nicole").glob("inventario_alertas_*.csv"):
        atts.append(att_helper.from_file(str(csv)))
        break

    sender.send(TO_EMAIL, subject, html, atts)
    logger.info("✅ Alerta de stock enviada — %d productos", len(low))


def handle_backup(sender: EmailSender, args) -> None:
    """Envía notificación de backup con metadata."""
    meta_path = Path("backups/nicole")
    meta_files = sorted(meta_path.glob("*.json"), reverse=True) if meta_path.exists() else []
    meta = json.loads(meta_files[0].read_text()) if meta_files else {}

    subject, html = tpl.backup_notification(meta)
    atts = []

    if args.attachment:
        atts.append(att_helper.from_file(args.attachment))

    sender.send(TO_EMAIL, subject, html, atts)
    logger.info("✅ Notificación de backup enviada")


def handle_analytics(sender: EmailSender, args) -> None:
    """Envía resumen analítico con dashboards JSON adjuntos."""
    ai_path = Path("dashboards/ai_insights.json")
    fc_path = Path("dashboards/sales_forecast.json")

    ai_data = json.loads(ai_path.read_text()) if ai_path.exists() else {}
    fc_data = json.loads(fc_path.read_text()) if fc_path.exists() else {}

    combined = {
        "insights": [i.get("text", str(i)) for i in ai_data.get("insights", [])],
        "forecast_next_month": fc_data.get("predictions", [{}])[-1].get("predicted_revenue", 0),
    }

    subject, html = tpl.analytics_summary(combined)
    atts = [
        att_helper.from_json(ai_data, "ai_insights.json"),
        att_helper.from_json(fc_data, "sales_forecast.json"),
    ]
    if Path("dashboards/flutter_dashboard.json").exists():
        atts.append(att_helper.from_file("dashboards/flutter_dashboard.json"))

    sender.send(TO_EMAIL, subject, html, atts)
    logger.info("✅ Analytics empresariales enviados")


def handle_invoice(sender: EmailSender, args) -> None:
    """Envía una factura PDF a un destinatario específico."""
    recipient = args.recipient or TO_EMAIL
    if not recipient:
        logger.error("❌ --recipient requerido para tipo 'invoice'")
        sys.exit(1)

    subject, html = tpl.invoice_email(recipient.split("@")[0].capitalize())
    atts = []
    if args.attachment:
        atts.append(att_helper.from_file(args.attachment, "factura.pdf"))

    sender.send(recipient, subject, html, atts)
    logger.info("✅ Factura enviada a %s", recipient)


def handle_custom(sender: EmailSender, args) -> None:
    """Envío personalizado con subject y body desde archivo o texto."""
    if not args.subject:
        logger.error("❌ --subject requerido para tipo 'custom'")
        sys.exit(1)

    # body puede ser ruta a archivo HTML o texto plano
    if args.body and Path(args.body).exists():
        html = Path(args.body).read_text(encoding="utf-8")
    else:
        html = args.body or "<p>Mensaje automático de Nicole.</p>"

    atts = [att_helper.from_file(args.attachment)] if args.attachment else []
    sender.send(TO_EMAIL, args.subject, html, atts)
    logger.info("✅ Correo personalizado enviado")


# ── Main ───────────────────────────────────────────────────────────────────────

HANDLERS = {
    "sales_report": handle_sales_report,
    "stock_alert":  handle_stock_alert,
    "backup":       handle_backup,
    "analytics":    handle_analytics,
    "invoice":      handle_invoice,
    "custom":       handle_custom,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Motor de envío de correos — Nicole")
    parser.add_argument("--type",       required=True, choices=HANDLERS.keys(), help="Tipo de correo a enviar")
    parser.add_argument("--recipient",  default="",    help="Destinatario (override TO_EMAIL)")
    parser.add_argument("--attachment", default="",    help="Ruta al archivo adjunto")
    parser.add_argument("--subject",    default="",    help="Asunto (para tipo 'custom')")
    parser.add_argument("--body",       default="",    help="Cuerpo HTML o ruta a archivo .html")
    args = parser.parse_args()

    _require_env()
    sender = EmailSender(EMAIL_USER, EMAIL_PASS)

    logger.info("── Tipo: %s ──", args.type)
    HANDLERS[args.type](sender, args)


if __name__ == "__main__":
    main()
