"""
email_engine/sender.py
Motor SMTP Gmail con retry automático y logging profesional.
"""

import logging
import smtplib
import time
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import List

from email_engine.attachments import build_attachment

logger = logging.getLogger(__name__)

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587
MAX_RETRIES = 3
RETRY_DELAY = 5  # segundos entre reintentos


class EmailSender:
    def __init__(self, user: str, password: str):
        self.user = user
        self.password = password

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------

    def send(
        self,
        to: str | List[str],
        subject: str,
        html_body: str,
        attachments: list | None = None,
        retries: int = MAX_RETRIES,
    ) -> dict:
        """
        Envía un correo con attachments opcionales.

        attachments: lista de dicts con claves:
            - path (str): ruta al archivo  O
            - data (bytes): contenido binario
            - filename (str): nombre que verá el destinatario
            - mimetype (str, opcional): default "application/octet-stream"
        """
        recipients = [to] if isinstance(to, str) else to
        msg = self._build_message(recipients, subject, html_body, attachments or [])
        return self._send_with_retry(recipients, msg, retries)

    # ------------------------------------------------------------------
    # Construcción del mensaje
    # ------------------------------------------------------------------

    def _build_message(
        self,
        recipients: List[str],
        subject: str,
        html_body: str,
        attachments: list,
    ) -> MIMEMultipart:
        msg = MIMEMultipart("mixed")
        msg["From"] = self.user
        msg["To"] = ", ".join(recipients)
        msg["Subject"] = subject

        # Parte HTML
        alt = MIMEMultipart("alternative")
        alt.attach(MIMEText(html_body, "html", "utf-8"))
        msg.attach(alt)

        # Adjuntos
        for att in attachments:
            msg.attach(build_attachment(att))

        return msg

    # ------------------------------------------------------------------
    # Envío con retry
    # ------------------------------------------------------------------

    def _send_with_retry(
        self, recipients: List[str], msg: MIMEMultipart, retries: int
    ) -> dict:
        last_error = None

        for attempt in range(1, retries + 1):
            try:
                logger.info("Intento %d/%d → %s", attempt, retries, recipients)
                with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30) as server:
                    server.ehlo()
                    server.starttls()
                    server.ehlo()
                    server.login(self.user, self.password)
                    server.sendmail(self.user, recipients, msg.as_string())

                logger.info("✅ Correo enviado a %s", recipients)
                return {"ok": True, "to": recipients, "attempts": attempt}

            except smtplib.SMTPAuthenticationError as exc:
                # No reintenta — credenciales incorrectas
                logger.error("❌ Autenticación fallida: %s", exc)
                raise RuntimeError(
                    "Autenticación Gmail fallida. Verifica EMAIL_USER y EMAIL_PASS."
                ) from exc

            except smtplib.SMTPRecipientsRefused as exc:
                logger.error("❌ Destinatario rechazado: %s", exc)
                raise RuntimeError(f"Destinatario inválido: {recipients}") from exc

            except (smtplib.SMTPException, OSError, TimeoutError) as exc:
                last_error = exc
                logger.warning(
                    "⚠️  Intento %d fallido: %s. Reintentando en %ds…",
                    attempt,
                    exc,
                    RETRY_DELAY,
                )
                if attempt < retries:
                    time.sleep(RETRY_DELAY)

        raise RuntimeError(
            f"No se pudo enviar tras {retries} intentos. Último error: {last_error}"
        )
