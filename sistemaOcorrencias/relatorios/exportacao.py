"""Safe CSV and PDF exports for administrative statistics."""

import csv
from html import escape
from io import BytesIO, StringIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _rows(report):
    rows = [("Seção", "Indicador", "Categoria", "Valor")]
    for section, values in report.items():
        if not isinstance(values, dict):
            continue
        for indicator, value in values.items():
            if isinstance(value, dict):
                for category, amount in sorted(value.items(), key=lambda item: str(item[0])):
                    rows.append((section, indicator, category, amount))
            else:
                rows.append((section, indicator, "", value))
    return rows


def _safe_cell(value):
    text = "" if value is None else str(value)
    if text.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + text
    return text


def gerar_csv(report):
    """Return a UTF-8 CSV with BOM and formula-safe cells."""
    buffer = StringIO(newline="")
    writer = csv.writer(buffer, delimiter=";")
    writer.writerows(tuple(_safe_cell(value) for value in row) for row in _rows(report))
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def gerar_pdf(report):
    """Return a readable A4 PDF report generated in memory."""
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=42,
        rightMargin=42,
        topMargin=40,
        bottomMargin=40,
        title="Relatório administrativo de ocorrências",
    )
    styles = getSampleStyleSheet()
    story = [
        Paragraph("Relatório administrativo de ocorrências", styles["Title"]),
        Spacer(1, 14),
    ]

    for section, values in report.items():
        if not isinstance(values, dict):
            continue
        story.append(Paragraph(escape(str(section).replace("_", " ").title()), styles["Heading2"]))
        rows = [["Indicador", "Categoria", "Valor"]]
        for indicator, value in values.items():
            if isinstance(value, dict):
                for category, amount in sorted(value.items(), key=lambda item: str(item[0])):
                    rows.append([str(indicator), str(category), str(amount)])
            else:
                rows.append([str(indicator), "", str(value)])
        table = Table(
            [[Paragraph(escape(str(cell)), styles["BodyText"]) for cell in row] for row in rows],
            colWidths=[150, 245, 100],
            repeatRows=1,
            hAlign="LEFT",
        )
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e9edf2")),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.extend([table, Spacer(1, 12)])

    document.build(story)
    return buffer.getvalue()
