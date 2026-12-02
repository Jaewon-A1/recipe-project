"""저장한 영수증들을 일자별로 묶은 제출용 PDF('영수증 제출 자료')로 내보낸다."""
import os
from itertools import groupby

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

FONT, FONT_BOLD = "MalgunGothic", "MalgunGothicBold"
FONT_DIR = r"C:\Windows\Fonts"
INK_SUB = colors.HexColor("#6B7078")
RULE = colors.HexColor("#C4C8C1")
BAND = colors.HexColor("#ECEEE9")
NO_DATE = "일자 없음"


def _register_fonts():
    if FONT in pdfmetrics.getRegisteredFontNames():
        return
    regular = os.path.join(FONT_DIR, "malgun.ttf")
    if not os.path.isfile(regular):
        raise RuntimeError("한글 글꼴(맑은 고딕)을 찾을 수 없어 PDF를 만들 수 없습니다.")
    bold = os.path.join(FONT_DIR, "malgunbd.ttf")
    pdfmetrics.registerFont(TTFont(FONT, regular))
    pdfmetrics.registerFont(TTFont(FONT_BOLD, bold if os.path.isfile(bold) else regular))


def won(n):
    return "-" if n is None else f"{n:,}원"


def status_of(rec):
    return "확인됨" if rec.get("confirmed") else "검토 필요"


def group_by_date(records):
    """일자 오름차순(일자 없음은 맨 뒤)으로 [(일자, [기록...]), ...]를 돌려준다."""
    ordered = sorted(records, key=lambda r: (not r.get("date"), r.get("date") or "",
                                             r.get("saved_at", "")))
    return [(d or NO_DATE, list(g)) for d, g in groupby(ordered, key=lambda r: r.get("date"))]


def export_pdf(records, out_path):
    _register_fonts()
    title = ParagraphStyle("title", fontName=FONT_BOLD, fontSize=16, leading=22, spaceAfter=10)
    total_style = ParagraphStyle("total", fontName=FONT_BOLD, fontSize=11, leading=16,
                                 alignment=2)

    rows = [["사용처 / 품목", "분류 / 수량", "금액", "상태"]]
    styles = [
        ("FONT", (0, 0), (-1, -1), FONT, 9),
        ("TEXTCOLOR", (0, 0), (-1, 0), INK_SUB),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, RULE),
        ("ALIGN", (2, 0), (2, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    grand = 0
    for date, recs in group_by_date(records):
        r = len(rows)
        rows.append([f"{date}  ({len(recs)}건)", "", "", ""])
        styles += [("BACKGROUND", (0, r), (-1, r), BAND), ("FONT", (0, r), (-1, r), FONT_BOLD, 9),
                   ("SPAN", (0, r), (-1, r))]
        subtotal = 0
        for rec in recs:
            r = len(rows)
            rows.append([rec.get("store") or "-", rec.get("category") or "—",
                         won(rec.get("total")), status_of(rec)])
            styles.append(("FONT", (0, r), (-1, r), FONT_BOLD, 9))
            subtotal += rec.get("total") or 0
            for it in rec.get("items") or []:
                r = len(rows)
                rows.append([it["name"], f"{it['qty']}개", won(it["qty"] * it["price"]), ""])
                styles += [("FONT", (0, r), (-1, r), FONT, 8),
                           ("TEXTCOLOR", (0, r), (-1, r), INK_SUB),
                           ("LEFTPADDING", (0, r), (0, r), 16),
                           ("TOPPADDING", (0, r), (-1, r), 1),
                           ("BOTTOMPADDING", (0, r), (-1, r), 1)]
        r = len(rows)
        rows.append(["소계", "", won(subtotal), ""])
        styles += [("FONT", (0, r), (-1, r), FONT_BOLD, 9), ("LINEABOVE", (0, r), (-1, r), 0.4, RULE)]
        grand += subtotal

    table = Table(rows, colWidths=[85 * mm, 30 * mm, 33 * mm, 22 * mm], repeatRows=1)
    table.setStyle(TableStyle(styles))
    story = [Paragraph("영수증 제출 자료", title), table, Spacer(1, 6 * mm),
             Paragraph(f"{len(records)}건, 합계 {grand:,}원", total_style)]

    SimpleDocTemplate(out_path, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                      topMargin=20 * mm, bottomMargin=20 * mm, title="영수증 제출 자료").build(story)
    return out_path
