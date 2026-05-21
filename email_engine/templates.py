"""
email_engine/templates.py
Plantillas HTML profesionales para cada tipo de correo empresarial.
"""

from datetime import datetime

BRAND_COLOR = "#1565C0"
ACCENT_COLOR = "#E3F2FD"
COMPANY = "Bazar & Papelería Nicole"


def _base(title: str, body_html: str) -> str:
    now = datetime.now().strftime("%d/%m/%Y %H:%M")
    return f"""
<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8"/>
  <style>
    body {{ font-family: Arial, sans-serif; background:#f5f5f5; margin:0; padding:0; }}
    .wrap {{ max-width:640px; margin:24px auto; background:#fff; border-radius:8px;
             box-shadow:0 2px 8px rgba(0,0,0,.12); overflow:hidden; }}
    .header {{ background:{BRAND_COLOR}; color:#fff; padding:24px 32px; }}
    .header h1 {{ margin:0; font-size:20px; }}
    .header p  {{ margin:4px 0 0; font-size:12px; opacity:.8; }}
    .body {{ padding:28px 32px; color:#333; font-size:14px; line-height:1.6; }}
    .kpi-grid {{ display:flex; flex-wrap:wrap; gap:12px; margin:16px 0; }}
    .kpi {{ background:{ACCENT_COLOR}; border-left:4px solid {BRAND_COLOR};
            border-radius:4px; padding:12px 16px; flex:1; min-width:140px; }}
    .kpi .label {{ font-size:11px; color:#666; text-transform:uppercase; }}
    .kpi .value {{ font-size:22px; font-weight:700; color:{BRAND_COLOR}; }}
    table {{ width:100%; border-collapse:collapse; margin:16px 0; font-size:13px; }}
    th {{ background:{BRAND_COLOR}; color:#fff; padding:8px 10px; text-align:left; }}
    td {{ padding:7px 10px; border-bottom:1px solid #eee; }}
    tr:nth-child(even) td {{ background:#fafafa; }}
    .alert {{ background:#FFF3E0; border-left:4px solid #FF6F00;
              border-radius:4px; padding:12px 16px; margin:12px 0; font-size:13px; }}
    .footer {{ background:#f0f0f0; padding:12px 32px; font-size:11px; color:#888; text-align:center; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="header">
      <h1>{title}</h1>
      <p>{COMPANY} · Generado el {now}</p>
    </div>
    <div class="body">
      {body_html}
    </div>
    <div class="footer">
      Este correo fue generado automáticamente por GitHub Actions · {COMPANY}
    </div>
  </div>
</body>
</html>
"""


# ──────────────────────────────────────────────────────────────────────────────
# Plantillas específicas
# ──────────────────────────────────────────────────────────────────────────────

def sales_report(data: dict) -> tuple[str, str]:
    """Retorna (subject, html) para el reporte diario de ventas."""
    date_str = datetime.now().strftime("%d/%m/%Y")
    revenue  = data.get("revenue_total", 0)
    txn      = data.get("transactions", 0)
    margin   = data.get("margin_pct", 0)
    top      = data.get("top_products", [])

    rows = "".join(
        f"<tr><td>{p['name']}</td><td>${p['revenue']:,.2f}</td><td>{p['qty']}</td></tr>"
        for p in top[:10]
    )

    body = f"""
    <div class="kpi-grid">
      <div class="kpi"><div class="label">Ingresos del día</div><div class="value">${revenue:,.2f}</div></div>
      <div class="kpi"><div class="label">Transacciones</div><div class="value">{txn:,}</div></div>
      <div class="kpi"><div class="label">Margen bruto</div><div class="value">{margin:.1f}%</div></div>
    </div>
    <h3 style="color:{BRAND_COLOR}">Top productos</h3>
    <table><tr><th>Producto</th><th>Ingresos</th><th>Unidades</th></tr>{rows}</table>
    """
    return f"📊 Reporte de ventas — {date_str}", _base(f"Reporte de Ventas {date_str}", body)


def stock_alert(low_stock: list) -> tuple[str, str]:
    """Retorna (subject, html) para alertas de stock bajo."""
    rows = "".join(
        f"<tr><td>{p['name']}</td><td style='color:#c62828;font-weight:700'>{p['stock']}</td>"
        f"<td>{p.get('min_stock', '—')}</td></tr>"
        for p in low_stock
    )
    body = f"""
    <div class="alert">⚠️ Se detectaron <b>{len(low_stock)} productos</b> con stock bajo o agotado.
    Revisa el inventario a la brevedad.</div>
    <table>
      <tr><th>Producto</th><th>Stock actual</th><th>Mínimo</th></tr>
      {rows}
    </table>
    """
    return f"⚠️ Alerta de stock bajo — {len(low_stock)} productos", _base("Alerta de Stock Bajo", body)


def backup_notification(meta: dict) -> tuple[str, str]:
    """Retorna (subject, html) para notificación de backup."""
    body = f"""
    <div class="kpi-grid">
      <div class="kpi"><div class="label">Archivo</div><div class="value" style="font-size:14px">{meta.get('filename','—')}</div></div>
      <div class="kpi"><div class="label">Tamaño</div><div class="value">{meta.get('size_mb',0):.2f} MB</div></div>
      <div class="kpi"><div class="label">Registros</div><div class="value">{meta.get('records',0):,}</div></div>
    </div>
    <p style="font-size:12px;color:#666">SHA256: <code>{meta.get('sha256','—')}</code></p>
    <p>✅ El backup fue generado y comprimido exitosamente.</p>
    """
    date_str = datetime.now().strftime("%d/%m/%Y")
    return f"💾 Backup automático completado — {date_str}", _base("Backup SQLite Completado", body)


def analytics_summary(data: dict) -> tuple[str, str]:
    """Retorna (subject, html) para el resumen analítico empresarial."""
    insights = data.get("insights", [])
    items = "".join(f"<li>{i}</li>" for i in insights[:5])
    forecast = data.get("forecast_next_month", 0)

    body = f"""
    <div class="kpi-grid">
      <div class="kpi"><div class="label">Forecast próximo mes</div><div class="value">${forecast:,.0f}</div></div>
    </div>
    <h3 style="color:{BRAND_COLOR}">Insights de IA</h3>
    <ul>{items}</ul>
    <p style="font-size:12px;color:#888">Dashboards JSON adjuntos para importar en Flutter.</p>
    """
    date_str = datetime.now().strftime("%d/%m/%Y")
    return f"🤖 Analytics empresariales — {date_str}", _base("Resumen Analytics IA", body)


def invoice_email(recipient_name: str) -> tuple[str, str]:
    """Retorna (subject, html) para envío de factura PDF."""
    body = f"""
    <p>Estimado/a <b>{recipient_name}</b>,</p>
    <p>Adjunto encontrará su factura/documento en formato PDF.</p>
    <p>Si tiene alguna duda, no dude en contactarnos.</p>
    <p>Gracias por su preferencia.</p>
    """
    return "📄 Tu documento de Nicole", _base("Documento Adjunto", body)
