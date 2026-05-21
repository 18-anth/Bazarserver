"""
Módulo: reports/generate_pdf_report.py
Descripción: Genera reportes PDF ejecutivos con fpdf2
             Incluye tablas, métricas y formato corporativo
Uso: python reports/generate_pdf_report.py
"""

import os
import json
import logging
import sqlite3
from datetime import datetime
from pathlib import Path

logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s | %(levelname)s | %(message)s')
logger = logging.getLogger(__name__)

OUTPUT_DIR = os.getenv("OUTPUT_DIR", "reports/output")
DB_PATH = os.getenv("DB_PATH", "data/analytics.db")
COMPANY_NAME = os.getenv("COMPANY_NAME", "Azaktilza S.A")
REPORT_DATE = datetime.now().strftime("%Y%m%d_%H%M%S")


def get_sales_summary() -> dict:
    """Obtiene resumen de ventas para el reporte."""
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.cursor()

        totals = cur.execute("""
            SELECT
                ROUND(SUM(total), 2) as revenue_total,
                COUNT(*) as transacciones,
                ROUND(AVG(total), 2) as ticket_promedio
            FROM ventas
            WHERE fecha_venta >= DATE('now', '-30 days')
        """).fetchone()

        top_cats = cur.execute("""
            SELECT p.categoria, ROUND(SUM(v.total), 2) as revenue, COUNT(*) as trans
            FROM ventas v JOIN productos p ON v.producto_id = p.id
            WHERE v.fecha_venta >= DATE('now', '-30 days')
            GROUP BY p.categoria ORDER BY revenue DESC LIMIT 5
        """).fetchall()

        top_prods = cur.execute("""
            SELECT p.nombre, ROUND(SUM(v.total), 2) as revenue, SUM(v.cantidad) as unidades
            FROM ventas v JOIN productos p ON v.producto_id = p.id
            WHERE v.fecha_venta >= DATE('now', '-30 days')
            GROUP BY p.id ORDER BY revenue DESC LIMIT 5
        """).fetchall()

        return {
            "revenue_total": totals[0] or 0,
            "transacciones": totals[1] or 0,
            "ticket_promedio": totals[2] or 0,
            "top_categorias": [{"categoria": r[0], "revenue": r[1], "transacciones": r[2]} for r in top_cats],
            "top_productos": [{"nombre": r[0], "revenue": r[1], "unidades": r[2]} for r in top_prods],
        }
    finally:
        conn.close()


def generate_pdf_report(data: dict) -> str:
    """Genera PDF con fpdf2."""
    try:
        from fpdf import FPDF

        def safe(text: str) -> str:
            """Limpia caracteres no soportados por fuentes Helvetica de fpdf2."""
            replacements = {
                "\u2014": "-", "\u2013": "-", "\u2018": "'", "\u2019": "'",
                "\u00e1": "a", "\u00e9": "e", "\u00ed": "i",
                "\u00f3": "o", "\u00fa": "u", "\u00f1": "n",
                "\u00c1": "A", "\u00c9": "E", "\u00cd": "I",
                "\u00d3": "O", "\u00da": "U", "\u00d1": "N",
                "\u00fc": "u", "\u00e0": "a", "\u00e8": "e",
            }
            for orig, repl in replacements.items():
                text = text.replace(orig, repl)
            return text

        class ReportePDF(FPDF):
            def header(self):
                self.set_font("Helvetica", "B", 16)
                self.set_fill_color(33, 150, 243)
                self.set_text_color(255, 255, 255)
                self.cell(
                    0, 14, safe(f"  {COMPANY_NAME} - Reporte Ejecutivo"), fill=True, ln=True)
                self.set_text_color(0, 0, 0)
                self.set_font("Helvetica", "", 9)
                self.cell(
                    0, 6, f"  Generado: {datetime.now().strftime('%d/%m/%Y %H:%M')} UTC", ln=True)
                self.ln(4)

            def footer(self):
                self.set_y(-15)
                self.set_font("Helvetica", "I", 8)
                self.set_text_color(150, 150, 150)
                self.cell(
                    0, 10, safe(f"Pagina {self.page_no()} | {COMPANY_NAME} - Reporte Confidencial"), align="C")

        pdf = ReportePDF()
        pdf.add_page()
        pdf.set_auto_page_break(auto=True, margin=15)

        # Seccion KPIs
        pdf.set_font("Helvetica", "B", 13)
        pdf.set_fill_color(240, 240, 240)
        pdf.cell(0, 10, safe("Resumen Ejecutivo - Ultimos 30 dias"),
                 fill=True, ln=True)
        pdf.ln(3)

        pdf.set_font("Helvetica", "", 11)
        kpis = [
            ("Revenue Total", f"${data['revenue_total']:,.2f}"),
            ("Transacciones", f"{data['transacciones']:,}"),
            ("Ticket Promedio", f"${data['ticket_promedio']:,.2f}"),
        ]
        for label, value in kpis:
            pdf.set_font("Helvetica", "B", 11)
            pdf.cell(70, 9, f"  {label}:", border="B")
            pdf.set_font("Helvetica", "", 11)
            pdf.cell(0, 9, f"  {value}", border="B", ln=True)

        pdf.ln(8)

        # Top Categorias
        pdf.set_font("Helvetica", "B", 13)
        pdf.set_fill_color(240, 240, 240)
        pdf.cell(0, 10, "Top Categorias por Revenue", fill=True, ln=True)
        pdf.ln(3)

        pdf.set_font("Helvetica", "B", 10)
        pdf.set_fill_color(33, 150, 243)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(80, 8, "  Categoria", fill=True)
        pdf.cell(50, 8, "Revenue (USD)", fill=True, align="R")
        pdf.cell(0, 8, "Transacciones", fill=True, align="R", ln=True)
        pdf.set_text_color(0, 0, 0)

        for i, cat in enumerate(data["top_categorias"]):
            fill = i % 2 == 0
            pdf.set_fill_color(245, 245, 245)
            pdf.set_font("Helvetica", "", 10)
            pdf.cell(
                80, 8, safe(f"  {cat['categoria'].title()}"), fill=fill, border="B")
            pdf.cell(50, 8, f"${cat['revenue']:,.2f}",
                     fill=fill, border="B", align="R")
            pdf.cell(0, 8, f"{cat['transacciones']:,}",
                     fill=fill, border="B", align="R", ln=True)

        pdf.ln(8)

        # Top Productos
        pdf.set_font("Helvetica", "B", 13)
        pdf.set_fill_color(240, 240, 240)
        pdf.cell(0, 10, "Top 5 Productos por Revenue", fill=True, ln=True)
        pdf.ln(3)

        pdf.set_font("Helvetica", "B", 10)
        pdf.set_fill_color(33, 150, 243)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(100, 8, "  Producto", fill=True)
        pdf.cell(40, 8, "Revenue", fill=True, align="R")
        pdf.cell(0, 8, "Unidades", fill=True, align="R", ln=True)
        pdf.set_text_color(0, 0, 0)

        for i, prod in enumerate(data["top_productos"]):
            fill = i % 2 == 0
            pdf.set_fill_color(245, 245, 245)
            pdf.set_font("Helvetica", "", 10)
            nombre = prod["nombre"][:45] + \
                "..." if len(prod["nombre"]) > 45 else prod["nombre"]
            pdf.cell(100, 8, safe(f"  {nombre}"), fill=fill, border="B")
            pdf.cell(40, 8, f"${prod['revenue']:,.2f}",
                     fill=fill, border="B", align="R")
            pdf.cell(0, 8, f"{prod['unidades']:,}",
                     fill=fill, border="B", align="R", ln=True)

        filename = os.path.join(
            OUTPUT_DIR, f"reporte_ejecutivo_{REPORT_DATE}.pdf")
        pdf.output(filename)
        logger.info(f"✅ PDF generado: {filename}")
        return filename

    except ImportError:
        logger.warning(
            "fpdf2 no instalado. Generando reporte en TXT como fallback.")
        return generate_txt_fallback(data)


def generate_txt_fallback(data: dict) -> str:
    """Fallback: genera reporte en texto plano si fpdf2 no está disponible."""
    lines = [
        "=" * 60,
        f"{COMPANY_NAME} - REPORTE EJECUTIVO",
        f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M')}",
        "Período: Últimos 30 días",
        "=" * 60,
        "",
        "📊 KPIs PRINCIPALES",
        f"  Revenue Total:     ${data['revenue_total']:>12,.2f}",
        f"  Transacciones:     {data['transacciones']:>12,}",
        f"  Ticket Promedio:   ${data['ticket_promedio']:>12,.2f}",
        "",
        "🏆 TOP CATEGORÍAS",
    ]

    for cat in data["top_categorias"]:
        lines.append(
            f"  {cat['categoria']:<20} ${cat['revenue']:>10,.2f}   {cat['transacciones']:>6,} ventas")

    lines += ["", "📦 TOP PRODUCTOS"]
    for prod in data["top_productos"]:
        lines.append(f"  {prod['nombre'][:40]:<40} ${prod['revenue']:>10,.2f}")

    filename = os.path.join(OUTPUT_DIR, f"reporte_ejecutivo_{REPORT_DATE}.txt")
    with open(filename, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    logger.info(f"✅ Reporte TXT generado: {filename}")
    return filename


def main() -> None:
    logger.info("=" * 60)
    logger.info("📄 GENERANDO REPORTE PDF/EJECUTIVO")
    logger.info("=" * 60)

    Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)

    if not Path(DB_PATH).exists():
        logger.error(f"❌ DB no encontrada: {DB_PATH}")
        raise FileNotFoundError(DB_PATH)

    data = get_sales_summary()
    generate_pdf_report(data)
    logger.info("✅ Reporte ejecutivo completado")


if __name__ == "__main__":
    main()
