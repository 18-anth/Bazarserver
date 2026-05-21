import base64
import os
import re
import smtplib
import subprocess
import sys
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter()

EMAIL_USER = os.getenv("EMAIL_USER")
EMAIL_PASS = os.getenv("EMAIL_PASS")


class InvoiceRequest(BaseModel):
    recipient: str
    pdf_base64: str
    subject: str
    html_body: str


def _is_valid_email(email: str) -> bool:
    return bool(re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email))


@router.post("/send-invoice")
async def send_invoice(request: InvoiceRequest):
    """Recibe un PDF en base64 y lo envía por correo via Gmail SMTP."""

    if not _is_valid_email(request.recipient):
        raise HTTPException(status_code=400,
                            detail=f"Formato de correo no válido: {request.recipient}")

    if not EMAIL_USER or not EMAIL_PASS:
        raise HTTPException(status_code=500,
                            detail="EMAIL_USER o EMAIL_PASS no configurados en .env")

    try:
        pdf_bytes = base64.b64decode(request.pdf_base64)
    except Exception as exc:
        raise HTTPException(status_code=400,
                            detail=f"Error al decodificar PDF base64: {exc}") from exc

    msg = MIMEMultipart()
    msg["From"] = EMAIL_USER
    msg["To"] = request.recipient
    msg["Subject"] = request.subject
    msg.attach(MIMEText(request.html_body, "html"))

    part = MIMEApplication(pdf_bytes, Name="guia.pdf")
    part["Content-Disposition"] = 'attachment; filename="guia.pdf"'
    msg.attach(part)

    try:
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(EMAIL_USER, EMAIL_PASS)
            server.sendmail(EMAIL_USER, request.recipient, msg.as_string())
    except smtplib.SMTPRecipientsRefused:
        raise HTTPException(status_code=400,
                            detail=f"Destinatario rechazado: {request.recipient}")
    except smtplib.SMTPAuthenticationError:
        raise HTTPException(status_code=500,
                            detail="Error de autenticación Gmail. Verifica EMAIL_USER y EMAIL_PASS.")
    except Exception as exc:
        raise HTTPException(status_code=500,
                            detail=f"Error SMTP: {exc}") from exc

    return {"message": "Correo enviado con éxito", "to": request.recipient}


# ── Envío rápido (usado por el dashboard) ─────────────────────────────────────

ALLOWED_TYPES = {"sales_report", "stock_alert",
                 "analytics", "backup", "invoice"}


class QuickSendRequest(BaseModel):
    type: str


@router.post("/quick-send")
async def quick_send(req: QuickSendRequest):
    """Ejecuta send_email.py --type <type> como subproceso."""
    if req.type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400, detail=f"Tipo no permitido: {req.type}")

    if not EMAIL_USER or not EMAIL_PASS:
        raise HTTPException(
            status_code=500, detail="EMAIL_USER o EMAIL_PASS no configurados")

    env = {**os.environ, "EMAIL_USER": EMAIL_USER, "EMAIL_PASS": EMAIL_PASS}
    result = subprocess.run(
        [sys.executable, "send_email.py", "--type", req.type],
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
    )

    if result.returncode != 0:
        raise HTTPException(
            status_code=500,
            detail=result.stderr.strip() or "Error al ejecutar send_email.py",
        )

    return {"message": f"Correo '{req.type}' enviado correctamente", "log": result.stdout.strip()}
