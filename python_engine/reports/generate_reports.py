"""
python_engine/reports/generate_reports.py
Generación de reportes CSV y PDF — Bazar & Papelería Nicole
Lee los dashboards JSON ya generados por analytics y produce reportes ejecutivos.
"""

import csv
import json
import logging
import os
import unicodedata
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

DASHBOARDS_DIR = Path(os.getenv("JSON_OUTPUT_DIR", "dashboards"))
REPORTS_DIR = Path(os.getenv("REPORTS_OUTPUT_DIR", "reports/nicole"))
TS = datetime.now().strftime("%Y%m%d_%H%M%S")


def _safe(text: str) -> str:
    """Reemplaza caracteres fuera del rango Latin-1 para fpdf2 con Helvetica."""
    repl = {
        "\u2014": "-", "\u2013": "-", "\u2018": "'", "\u2019": "'",
        "\u00e1": "a", "\u00e9": "e", "\u00ed": "i", "\u00f3": "o",
        "\u00fa": "u", "\u00f1": "n", "\u00c1": "A", "\u00c9": "E",
        "\u00cd": "I", "\u00d3": "O", "\u00da": "U", "\u00d1": "N",
        "\u00fc": "u",
    }
    for orig, rep in repl.items():
        text = text.replace(orig, rep)
    return text


def load_dashboard(name: str) -> dict:
    path = DASHBOARDS_DIR / f"{name}.json"
    if not path.exists():
        raise FileNotFoundError(f"Dashboard no encontrado: {path}")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ── CSV Reports ──────────────────────────────────────────────────────────────

def generate_csv_ventas(data: dict) -> Path:
    out = REPORTS_DIR / f"ventas_top_productos_{TS}.csv"
    fieldnames = ["id", "nombre", "categoria",
                  "revenue", "unidades", "margen_unitario"]
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(data["top_productos"])
    logger.info(f"✅ CSV ventas: {out}")
    return out


def generate_csv_inventario(data: dict) -> Path:
    out = REPORTS_DIR / f"inventario_alertas_{TS}.csv"
    rows = []
    for r in data.get("alertas_sin_stock", []):
        rows.append({**r, "estado": "SIN STOCK"})
    for r in data.get("alertas_stock_bajo", []):
        rows.append({**r, "estado": "STOCK BAJO"})
    if rows:
        with open(out, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
    logger.info(f"✅ CSV inventario: {out}")
    return out


def generate_csv_caja(data: dict) -> Path:
    out = REPORTS_DIR / f"caja_metodos_pago_{TS}.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f, fieldnames=["metodo", "total", "movimientos"])
        writer.writeheader()
        writer.writerows(data["por_metodo_pago"])
    logger.info(f"✅ CSV caja: {out}")
    return out


# ── PDF Report ───────────────────────────────────────────────────────────────

def generate_pdf_executive(sales: dict, inventory: dict, cash: dict) -> Path:
    """PDF ejecutivo consolidado multi-módulo."""
    try:
        from fpdf import FPDF, XPos, YPos

        COMPANY = "Bazar & Papeleria Nicole"
        COLOR_HEADER = (41, 128, 185)   # azul corporativo
        COLOR_ALT = (245, 245, 245)  # gris alterno

        class PDF(FPDF):
            def header(self):
                self.set_font("Helvetica", "B", 15)
                self.set_fill_color(*COLOR_HEADER)
                self.set_text_color(255, 255, 255)
                self.cell(0, 14, f"  {COMPANY} - Reporte Ejecutivo",
                          fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
                self.set_text_color(0, 0, 0)
                self.set_font("Helvetica", "", 8)
                self.cell(0, 6,
                          f"  Generado: {datetime.now().strftime('%d/%m/%Y %H:%M')}",
                          new_x=XPos.LMARGIN, new_y=YPos.NEXT)
                self.ln(3)

            def footer(self):
                self.set_y(-14)
                self.set_font("Helvetica", "I", 8)
                self.set_text_color(160, 160, 160)
                self.cell(0, 10,
                          f"Pagina {self.page_no()} | {COMPANY} - Confidencial",
                          align="C")

            def section_title(self, title: str):
                self.set_font("Helvetica", "B", 12)
                self.set_fill_color(*COLOR_HEADER)
                self.set_text_color(255, 255, 255)
                self.cell(0, 9, f"  {_safe(title)}", fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
                self.set_text_color(0, 0, 0)
                self.ln(2)

            def kpi_row(self, label: str, value: str, alt: bool = False):
                if alt:
                    self.set_fill_color(*COLOR_ALT)
                else:
                    self.set_fill_color(255, 255, 255)
                self.set_font("Helvetica", "B", 10)
                self.cell(90, 8, f"  {_safe(label)}", fill=True, border="B")
                self.set_font("Helvetica", "", 10)
                self.cell(0, 8, f"  {_safe(str(value))}",
                          fill=True, border="B", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf = PDF()
        pdf.add_page()
        pdf.set_auto_page_break(auto=True, margin=14)

        # ── VENTAS ──────────────────────────────────────────────────────
        pdf.section_title(
            f"Ventas — Ultimos {sales.get('periodo_dias', 30)} dias")
        kpis = sales["kpis"]
        pdf.kpi_row("Revenue Total", f"${kpis['revenue_total']:,.2f}")
        pdf.kpi_row("Transacciones", f"{kpis['transacciones']:,}", True)
        pdf.kpi_row("Ticket Promedio", f"${kpis['ticket_promedio']:,.2f}")
        pdf.kpi_row(
            "Margen Bruto", f"${kpis['margen_total']:,.2f} ({kpis['margen_porcentaje']}%)", True)
        pdf.kpi_row("Items Vendidos", f"{kpis['items_vendidos']:,}")
        pdf.kpi_row("Variacion Revenue",
                    f"{sales.get('variacion_revenue_pct', 0):+.1f}%", True)
        pdf.ln(5)

        # Top categorías
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_fill_color(*COLOR_HEADER)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(70, 7, "  Categoria", fill=True)
        pdf.cell(45, 7, "Revenue", fill=True, align="R")
        pdf.cell(0,  7, "Transacciones", fill=True, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_text_color(0, 0, 0)
        for i, cat in enumerate(sales.get("top_categorias", [])[:8]):
            alt = i % 2 == 0
            pdf.set_fill_color(*(COLOR_ALT if alt else (255, 255, 255)))
            pdf.set_font("Helvetica", "", 9)
            pdf.cell(
                70, 7, f"  {_safe(cat['categoria'])}", fill=True, border="B")
            pdf.cell(45, 7, f"${cat['revenue']:,.2f}",
                     fill=True, border="B", align="R")
            pdf.cell(0,  7, f"{cat['transacciones']:,}",
                     fill=True, border="B", align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(6)

        # ── INVENTARIO ──────────────────────────────────────────────────
        pdf.section_title("Inventario")
        inv = inventory["kpis"]
        pdf.kpi_row("Valor Total Inventario",
                    f"${inv['valor_total_inventario']:,.2f}")
        pdf.kpi_row("Total SKUs", f"{inv['total_skus']:,}", True)
        pdf.kpi_row("Sin Stock", f"{inv['sin_stock']} productos")
        pdf.kpi_row("Stock Bajo", f"{inv['stock_bajo']} productos", True)
        pdf.ln(5)

        # ── CAJA ────────────────────────────────────────────────────────
        pdf.section_title(
            f"Caja — Ultimos {cash.get('periodo_dias', 30)} dias")
        ck = cash["kpis_caja"]
        pdf.kpi_row("Ingresos Totales", f"${ck['ingresos_totales']:,.2f}")
        pdf.kpi_row("Egresos Totales", f"${ck['egresos_totales']:,.2f}", True)
        pdf.kpi_row("Flujo Neto", f"${ck['flujo_neto']:,.2f}")
        cr = cash["creditos"]
        pdf.kpi_row("Creditos Pendientes",
                    f"${cr['total_pendiente']:,.2f} ({cr['cuentas_pendientes']} cuentas)", True)
        pdf.kpi_row("Tasa de Cobro", f"{cr['tasa_cobro_pct']}%")

        out = REPORTS_DIR / f"reporte_ejecutivo_{TS}.pdf"
        pdf.output(str(out))
        logger.info(f"✅ PDF ejecutivo: {out}")
        return out

    except ImportError:
        logger.warning("fpdf2 no disponible — generando TXT como fallback.")
        return generate_txt_fallback(sales, inventory, cash)


def generate_txt_fallback(sales: dict, inventory: dict, cash: dict) -> Path:
    out = REPORTS_DIR / f"reporte_ejecutivo_{TS}.txt"
    lines = [
        "=" * 60,
        "Bazar & Papeleria Nicole - Reporte Ejecutivo",
        f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M')}",
        "=" * 60,
        "",
        ">> VENTAS",
    ]
    for k, v in sales["kpis"].items():
        lines.append(f"  {k}: {v}")
    lines += ["", ">> INVENTARIO"]
    for k, v in inventory["kpis"].items():
        lines.append(f"  {k}: {v}")
    lines += ["", ">> CAJA"]
    for k, v in cash["kpis_caja"].items():
        lines.append(f"  {k}: {v}")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    logger.info(f"✅ TXT ejecutivo: {out}")
    return out


def run() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    logger.info("Cargando dashboards...")
    sales = load_dashboard("sales_dashboard")
    inventory = load_dashboard("inventory_dashboard")
    cash = load_dashboard("cash_dashboard")

    generate_csv_ventas(sales)
    generate_csv_inventario(inventory)
    generate_csv_caja(cash)
    generate_pdf_executive(sales, inventory, cash)
    logger.info("✅ Todos los reportes generados correctamente")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s | %(levelname)s | %(message)s")
    run()
