"""
Script: notify_slack.py
Descripción: Envía notificaciones profesionales a Slack con resultados del pipeline
Uso: python scripts/notify_slack.py
"""

import os
import json
import logging
import requests
from datetime import datetime

logging.basicConfig(level=logging.INFO, format='%(asctime)s | %(levelname)s | %(message)s')
logger = logging.getLogger(__name__)

SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL", "")
RUN_ID = os.getenv("RUN_ID", "N/A")
STATUS = os.getenv("STATUS", "unknown")
ENVIRONMENT = os.getenv("ENVIRONMENT", "production")
GITHUB_REPO = os.getenv("GITHUB_REPOSITORY", "")
GITHUB_SHA = os.getenv("GITHUB_SHA", "")[:7]
GITHUB_RUN_URL = f"https://github.com/{GITHUB_REPO}/actions/runs/{RUN_ID}"


def build_slack_message() -> dict:
    """Construye el mensaje Slack con formato Block Kit profesional."""
    is_success = STATUS in ("success", "completed")
    emoji = "✅" if is_success else "❌"
    color = "#36a64f" if is_success else "#ff0000"
    status_text = "EXITOSO" if is_success else "FALLIDO"

    return {
        "attachments": [
            {
                "color": color,
                "blocks": [
                    {
                        "type": "header",
                        "text": {
                            "type": "plain_text",
                            "text": f"{emoji} Pipeline Analytics — {status_text}",
                            "emoji": True
                        }
                    },
                    {
                        "type": "section",
                        "fields": [
                            {"type": "mrkdwn", "text": f"*Ambiente:*\n`{ENVIRONMENT}`"},
                            {"type": "mrkdwn", "text": f"*Estado:*\n`{STATUS}`"},
                            {"type": "mrkdwn", "text": f"*Repositorio:*\n`{GITHUB_REPO}`"},
                            {"type": "mrkdwn", "text": f"*Commit:*\n`{GITHUB_SHA}`"},
                            {"type": "mrkdwn", "text": f"*Fecha:*\n`{datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}`"},
                            {"type": "mrkdwn", "text": f"*Run ID:*\n`{RUN_ID}`"},
                        ]
                    },
                    {
                        "type": "actions",
                        "elements": [
                            {
                                "type": "button",
                                "text": {"type": "plain_text", "text": "Ver Pipeline"},
                                "url": GITHUB_RUN_URL,
                                "style": "primary"
                            }
                        ]
                    }
                ]
            }
        ]
    }


def send_slack_notification() -> None:
    if not SLACK_WEBHOOK_URL:
        logger.warning("SLACK_WEBHOOK_URL no configurado. Omitiendo notificación.")
        return

    message = build_slack_message()

    try:
        response = requests.post(
            SLACK_WEBHOOK_URL,
            data=json.dumps(message),
            headers={"Content-Type": "application/json"},
            timeout=10
        )
        response.raise_for_status()
        logger.info("✅ Notificación Slack enviada correctamente")
    except requests.exceptions.RequestException as e:
        logger.error(f"❌ Error al enviar a Slack: {e}")
        raise


if __name__ == "__main__":
    send_slack_notification()
