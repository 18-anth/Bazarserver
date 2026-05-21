"""
scripts/notify_email.py
Notificaciones por email — Azaktilza S.A
Envía resumen del pipeline de analytics vía SMTP.
Variables de entorno requeridas (opcional si no se quiere notificar):
  SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, NOTIFY_EMAIL
"""

import logging
import os
import smtplib
import sys
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)

SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
NOTIFY_EMAIL = os.getenv("NOTIFY_EMAIL", "")
COMPANY_NAME = os.getenv("COMPANY_NAME", "Azaktilza S.A")
ENVIRONMENT = os.getenv("ENVIRONMENT", "production")
RUN_ID = os.getenv("RUN_ID", "N/A")
STATUS = os.getenv("STATUS", "success")
GITHUB_REPOSITORY = os.getenv("GITHUB_REPOSITORY", "")
GITHUB_SHA = os.getenv("GITHUB_SHA", "")


def build_html(status: str) -> str:
    """Construye el cuerpo HTML del email."""
    color = "#4CAF50" if status == "success" else "#F44336"
    icon = "OK" if status == "success" else "FALLO"
    ts = datetime.now().strftime("%d/%m/%Y %H:%M UTC")
    sha_short = GITHUB_SHA[:7] if GITHUB_SHA else "N/A"

    return f"""
<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="font-family: Arial, sans-serif; background: #f5f5f5; padding: 20px;">
  <div style="max-width: 600px; margin: auto; background: white; border-radius: 8px;
              box-shadow: 0 2px 4px rgba(0,0,0,0.1); overflow: hidden;">
    <div style="background: {color}; color: white; padding: 24px; text-align: center;">
      <h1 style="margin: 0; font-size: 22px;">{COMPANY_NAME}</h1>
      <p style="margin: 8px 0 0; font-size: 16px;">Pipeline Analytics - {icon}</p>
    </div>
    <div style="padding: 24px;">
      <table style="width: 100%; border-collapse: collapse;">
        <tr><td style="padding: 8px; color: #666;">Estado</td>
            <td style="padding: 8px; font-weight: bold; color: {color};">{status.upper()}</td></tr>
        <tr><td style="padding: 8px; color: #666;">Entorno</td>
            <td style="padding: 8px;">{ENVIRONMENT}</td></tr>
        <tr><td style="padding: 8px; color: #666;">Run ID</td>
            <td style="padding: 8px;">{RUN_ID}</td></tr>
        <tr><td style="padding: 8px; color: #666;">Repositorio</td>
            <td style="padding: 8px;">{GITHUB_REPOSITORY or 'N/A'}</td></tr>
        <tr><td style="padding: 8px; color: #666;">Commit</td>
            <td style="padding: 8px;">{sha_short}</td></tr>
        <tr><td style="padding: 8px; color: #666;">Generado</td>
            <td style="padding: 8px;">{ts}</td></tr>
      </table>
    </div>
    <div style="background: #f5f5f5; padding: 16px; text-align: center;
                font-size: 12px; color: #999;">
      {COMPANY_NAME} - Sistema de Analytics Automatizado
    </div>
  </div>
</body>
</html>"""


def send_email() -> bool:
    """Envía el email de notificación. Retorna True si fue exitoso."""
    if not all([SMTP_HOST, SMTP_USER, SMTP_PASSWORD, NOTIFY_EMAIL]):
        logger.warning(
            "Variables SMTP no configuradas. "
            "Omitiendo notificación por email. "
            "(Configura SMTP_HOST, SMTP_USER, SMTP_PASSWORD, NOTIFY_EMAIL)"
        )
        return False

    subject = (
        f"[{ENVIRONMENT.upper()}] Pipeline Analytics - "
        f"{'OK' if STATUS == 'success' else 'FALLO'} | {COMPANY_NAME}"
    )

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = SMTP_USER
    msg["To"] = NOTIFY_EMAIL

    html_content = build_html(STATUS)
    msg.attach(MIMEText(html_content, "html", "utf-8"))

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as server:
            server.ehlo()
            server.starttls()
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.sendmail(SMTP_USER, [NOTIFY_EMAIL], msg.as_string())

        logger.info(f"✅ Email enviado a {NOTIFY_EMAIL}")
        return True

    except smtplib.SMTPAuthenticationError:
        logger.error("Error de autenticación SMTP. Verifica SMTP_USER y SMTP_PASSWORD.")
    except smtplib.SMTPConnectError:
        logger.error(f"No se pudo conectar a {SMTP_HOST}:{SMTP_PORT}.")
    except Exception as e:
        logger.error(f"Error enviando email: {e}")

    return False


if __name__ == "__main__":
    logger.info("=== Iniciando notificación por email ===")
    logger.info(f"Estado del pipeline: {STATUS}")
    success = send_email()
    if not success:
        logger.info("Notificación email omitida (sin configuración SMTP).")
    logger.info("=== Notificación completada ===")
    sys.exit(0)  # No falla el pipeline si el email no se envía
