"""Rapor ve audit log disa aktarma katmani: Strategy + Factory (RP-4 CSV, RP-5 PDF, Y-3).

CSV: UTF-8 BOM ile (Excel Turkce karakter uyumlu).
PDF: ReportLab + sistem Unicode TTF fontu (Turkce karakter uyumlu).
"""
import csv
import io
import os
from abc import ABC, abstractmethod

from django.http import HttpResponse
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config.api import IsKuraliHatasi

# macOS, Ubuntu/Debian ve Windows sistemlerinde Turkce destekli TTF font adaylari.
_FONT_CANDIDATES = (
    # (regular, bold)
    ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    ("/Library/Fonts/Arial Unicode.ttf", None),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
)

_REGISTERED_FONTS = None


def _pdf_fonts():
    """Turkce karakter destekleyen TTF fontunu bir kez kaydeder; bulunamazsa Helvetica'ya duser."""
    global _REGISTERED_FONTS
    if _REGISTERED_FONTS is not None:
        return _REGISTERED_FONTS
    for regular, bold in _FONT_CANDIDATES:
        if os.path.exists(regular):
            pdfmetrics.registerFont(TTFont("AppFont", regular))
            if bold and os.path.exists(bold):
                pdfmetrics.registerFont(TTFont("AppFontBold", bold))
                _REGISTERED_FONTS = ("AppFont", "AppFontBold")
            else:
                _REGISTERED_FONTS = ("AppFont", "AppFont")
            return _REGISTERED_FONTS
    _REGISTERED_FONTS = ("Helvetica", "Helvetica-Bold")
    return _REGISTERED_FONTS


class DisaAktarmaHatasi(IsKuraliHatasi):
    pass


class TabloExporter(ABC):
    """Strategy arayuzu: bir veya birden fazla tabloyu dosya yanitina donusturur."""

    content_type: str
    extension: str

    @abstractmethod
    def render(self, title: str, sections: list[dict], subtitle: str = "") -> bytes:
        """sections: [{"title": "...", "headers": [...], "rows": [[...], ...]}]"""

    def to_response(self, filename_stem: str, title: str, sections: list[dict], subtitle: str = "") -> HttpResponse:
        content = self.render(title, sections, subtitle=subtitle)
        response = HttpResponse(content, content_type=self.content_type)
        response["Content-Disposition"] = f'attachment; filename="{filename_stem}.{self.extension}"'
        return response


class CsvExporter(TabloExporter):
    """RP-4: UTF-8 BOM + noktali virgulsuz standart virgullu CSV."""

    content_type = "text/csv; charset=utf-8"
    extension = "csv"

    def render(self, title: str, sections: list[dict], subtitle: str = "") -> bytes:
        buf = io.StringIO()
        writer = csv.writer(buf)
        multiple = len(sections) > 1
        for idx, section in enumerate(sections):
            if multiple:
                if idx > 0:
                    writer.writerow([])
                writer.writerow([section["title"]])
            writer.writerow(section["headers"])
            for row in section["rows"]:
                writer.writerow(["" if v is None else str(v) for v in row])
        return ("\ufeff" + buf.getvalue()).encode("utf-8")


class PdfExporter(TabloExporter):
    """RP-5: ReportLab ile tablo tabanli PDF raporu."""

    content_type = "application/pdf"
    extension = "pdf"

    def render(self, title: str, sections: list[dict], subtitle: str = "") -> bytes:
        font_reg, font_bold = _pdf_fonts()
        buf = io.BytesIO()
        max_cols = max((len(s["headers"]) for s in sections), default=1)
        pagesize = landscape(A4) if max_cols >= 6 else A4
        doc = SimpleDocTemplate(
            buf,
            pagesize=pagesize,
            leftMargin=14 * mm,
            rightMargin=14 * mm,
            topMargin=14 * mm,
            bottomMargin=14 * mm,
            title=title,
        )
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle("TrTitle", parent=styles["Heading1"], fontName=font_bold, fontSize=15, spaceAfter=4)
        sub_style = ParagraphStyle("TrSub", parent=styles["Normal"], fontName=font_reg, fontSize=9, textColor=colors.HexColor("#555555"), spaceAfter=10)
        sec_style = ParagraphStyle("TrSec", parent=styles["Heading2"], fontName=font_bold, fontSize=11, spaceBefore=10, spaceAfter=4)
        cell_style = ParagraphStyle("TrCell", parent=styles["Normal"], fontName=font_reg, fontSize=8, leading=10)
        head_style = ParagraphStyle("TrHead", parent=styles["Normal"], fontName=font_bold, fontSize=8, leading=10, textColor=colors.white)

        story = [Paragraph(_esc(title), title_style)]
        if subtitle:
            story.append(Paragraph(_esc(subtitle), sub_style))

        avail_w = pagesize[0] - 28 * mm
        for section in sections:
            if section.get("title"):
                story.append(Paragraph(_esc(section["title"]), sec_style))
            headers = [Paragraph(_esc(str(h)), head_style) for h in section["headers"]]
            rows = section["rows"]
            if not rows:
                story.append(Paragraph("Kayıt bulunamadı.", cell_style))
                story.append(Spacer(1, 6))
                continue
            data = [headers] + [[Paragraph(_esc("" if v is None else str(v)), cell_style) for v in row] for row in rows]
            col_w = avail_w / max(len(headers), 1)
            table = Table(data, colWidths=[col_w] * len(headers), repeatRows=1)
            table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                        ("LEFTPADDING", (0, 0), (-1, -1), 4),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ]
                )
            )
            story.append(table)
            story.append(Spacer(1, 8))

        doc.build(story)
        return buf.getvalue()


def _esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


_EXPORTERS = {
    "csv": CsvExporter,
    "pdf": PdfExporter,
}


def exporter_olustur(fmt: str) -> TabloExporter:
    """Factory: bicime gore CSV ya da PDF exporter uretir."""
    cls = _EXPORTERS.get((fmt or "").lower())
    if cls is None:
        raise DisaAktarmaHatasi(f"Desteklenmeyen dışa aktarma biçimi: {fmt}")
    return cls()
