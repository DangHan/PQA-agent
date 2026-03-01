"""
Export PQA report to Excel (.xlsx) and Word (.docx).
Display strings from agent.i18n - no hardcoded UI text.
"""
import io
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

try:
    from docx import Document
    from docx.shared import Pt
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    HAS_DOCX = True
except ImportError:
    HAS_DOCX = False


def _report_to_dict(data: dict) -> dict:
    """Normalize report data from API dict format."""
    if not data:
        data = {}
    d = {
        "overall_status": data.get("overall_status", "N/A"),
        "DD": data.get("DD", "N/A"),
        "Source": data.get("Source", "N/A"),
        "IT/ST": data.get("IT/ST", "N/A"),
        "User_Guide": data.get("User_Guide", "N/A"),
        "Release_Note": data.get("Release_Note", "N/A"),
        "Overview": data.get("Overview", "N/A"),
        "violations": data.get("violations", []),
    }
    if data.get("validation_summary"):
        d["validation_summary"] = data["validation_summary"]
    if data.get("project_name"):
        d["project_name"] = data["project_name"]
    if data.get("scope"):
        d["scope"] = data["scope"]
    if data.get("release_info"):
        d["release_info"] = data["release_info"]
    return d


def _get_category_rows(d: dict, lang: str) -> list:
    """Return (label, status) rows for category table. Uses i18n for VI."""
    from agent.i18n import t

    mapping = [
        ("Overview", "category_overview"),
        ("DD", "category_dd"),
        ("Source", "category_source"),
        ("IT/ST", "category_it_st"),
        ("User_Guide", "category_user_guide"),
        ("Release_Note", "category_release_note"),
    ]
    return [(t(lk, lang), d.get(key, "N/A")) for key, lk in mapping]


def export_report_xlsx(report_dict: dict, lang: str = "vi") -> bytes:
    """Generate Excel file from PQA report. Returns bytes. lang: vi|en."""
    from agent.i18n import t

    d = _report_to_dict(report_dict)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = t("export_sheet_title", lang)[:31]

    header_font = Font(bold=True, size=12)
    pass_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
    fail_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
    thin_border = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin"),
    )

    vs = d.get("validation_summary", {})
    overall = d["overall_status"].upper()
    health_score = vs.get("health_score", 0) if vs else 0
    is_pass = overall == "PASS"

    if lang == "vi":
        _export_xlsx_vi(ws, d, vs, overall, health_score, is_pass, header_font, pass_fill, fail_fill, thin_border)
    else:
        _export_xlsx_en(ws, d, vs, overall, header_font, pass_fill, fail_fill, thin_border)

    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 28
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _export_xlsx_vi(ws, d, vs, overall, health_score, is_pass, header_font, pass_fill, fail_fill, thin_border):
    """Vietnamese Excel: 3 sections + conclusion."""
    from agent.i18n import t

    row = 1
    ws[f"A{row}"] = t("report_title", "vi")
    ws[f"A{row}"].font = Font(bold=True, size=14)
    ws.merge_cells(f"A{row}:B{row}")
    row += 1
    ws[f"A{row}"] = f"{t('export_assessment_date', 'vi')}: {datetime.now().strftime('%d/%m/%Y %H:%M')}"
    ws.merge_cells(f"A{row}:B{row}")
    row += 1
    if d.get("project_name"):
        ws[f"A{row}"] = f"{t('export_project', 'vi')}: {d['project_name']}"
        ws.merge_cells(f"A{row}:B{row}")
        row += 1
    if d.get("scope"):
        ws[f"A{row}"] = f"{t('export_scope', 'vi')}: {d['scope']}"
        ws.merge_cells(f"A{row}:B{row}")
        row += 1
    row += 1

    # Section B: Summary box
    summary_start = row
    ws[f"A{row}"] = t("export_validation_summary", "vi")
    ws[f"A{row}"].font = header_font
    row += 1
    status_key = "pass_qualified" if (is_pass and health_score == 100) else "fail_not_qualified"
    status_display = t(status_key, "vi")
    summary_rows = [
        (t("export_total_checks", "vi"), vs.get("total_checks", 0) if vs else 0),
        (t("export_passed", "vi"), vs.get("passed_checks", 0) if vs else 0),
        (t("export_failed", "vi"), vs.get("failed_checks", 0) if vs else 0),
        (t("export_health_score", "vi"), f"{vs.get('health_score', 0)}%" if vs else "0%"),
        (t("export_release_readiness", "vi"), status_display),
    ]
    for lbl, val in summary_rows:
        ws[f"A{row}"] = lbl
        ws[f"B{row}"] = val
        for col in ["A", "B"]:
            ws[f"{col}{row}"].border = thin_border
            if col == "B" and lbl == t("export_release_readiness", "vi"):
                ws[f"B{row}"].fill = pass_fill if is_pass else fail_fill
        row += 1
    row += 1

    # Section C: Detailed table
    ws[f"A{row}"] = t("export_category", "vi")
    ws[f"B{row}"] = t("export_status", "vi")
    for c in ["A", "B"]:
        ws[f"{c}{row}"].font = header_font
        ws[f"{c}{row}"].border = thin_border
    row += 1
    cat_rows = _get_category_rows(d, "vi")
    for label, status in cat_rows:
        ws[f"A{row}"] = label
        st = str(status).upper()
        status_display = t("pass", "vi") if st == "PASS" else (t("fail", "vi") if st == "FAIL" else status)
        ws[f"B{row}"] = status_display
        for col in ["A", "B"]:
            ws[f"{col}{row}"].border = thin_border
            if col == "B" and st == "PASS":
                ws[f"B{row}"].fill = pass_fill
            elif col == "B" and st == "FAIL":
                ws[f"B{row}"].fill = fail_fill
        row += 1
    row += 1

    # Section D: Conclusion
    concl = t("export_conclusion_pass", "vi") if is_pass else t("export_conclusion_fail", "vi")
    ws[f"A{row}"] = f"{t('export_conclusion', 'vi')}: {concl}"
    ws.merge_cells(f"A{row}:B{row}")
    ws[f"A{row}"].font = header_font
    row += 1

    # Violations (grouped, human-readable)
    if d["violations"]:
        from agent.reporting.formatter import format_grouped_errors
        row += 1
        ws[f"A{row}"] = t("export_violation_detail", "vi")
        ws[f"A{row}"].font = header_font
        row += 1
        for g in format_grouped_errors(d["violations"], lang="vi", humanize=True):
            for item in g["items"]:
                ws[f"A{row}"] = f"{g['category_label']}: {item}"
                ws.merge_cells(f"A{row}:B{row}")
                ws[f"A{row}"].alignment = Alignment(wrap_text=True)
                row += 1


def _export_xlsx_en(ws, d, vs, overall, header_font, pass_fill, fail_fill, thin_border):
    """English Excel: original structure."""
    from agent.i18n import t

    ws["A1"] = t("report_title", "en")
    ws["A1"].font = Font(bold=True, size=14)
    ws.merge_cells("A1:B1")
    ws["A2"] = f"{t('export_time', 'en')}: {datetime.now().strftime('%d/%m/%Y %H:%M')}"
    ws.merge_cells("A2:B2")
    if d.get("project_name"):
        ws["A3"] = f"{t('export_project', 'en')}: {d['project_name']}"
        ws.merge_cells("A3:B3")

    row = 5
    if vs:
        ws[f"A{row}"] = t("export_validation_summary", "en")
        ws[f"A{row}"].font = header_font
        row += 1
        for k, vk in [("total_checks", "total_checks"), ("passed", "passed_checks"), ("failed", "failed_checks"), ("health_score", "health_score")]:
            ws[f"A{row}"] = t(f"export_{k}", "en")
            ws[f"B{row}"] = f"{vs.get(vk, 0)}%" if k == "health_score" else vs.get(vk, 0)
            row += 1
        row += 1

    overall_display = t("pass", "en") if overall == "PASS" else t("fail", "en")
    ws[f"A{row}"] = t("export_release_readiness", "en")
    ws[f"A{row}"].font = header_font
    ws[f"B{row}"] = overall_display
    ws[f"B{row}"].fill = pass_fill if overall == "PASS" else fail_fill
    row += 2

    ws[f"A{row}"] = t("export_category", "en")
    ws[f"B{row}"] = t("export_status", "en")
    for c in [f"A{row}", f"B{row}"]:
        ws[c].font = header_font
        ws[c].border = thin_border
    row += 1
    for label, status in _get_category_rows(d, "en"):
        ws[f"A{row}"] = label
        st = str(status).upper()
        status_display = t("pass", "en") if st == "PASS" else (t("fail", "en") if st == "FAIL" else status)
        ws[f"B{row}"] = status_display
        for col in ["A", "B"]:
            ws[f"{col}{row}"].border = thin_border
            if col == "B" and st == "PASS":
                ws[f"B{row}"].fill = pass_fill
            elif col == "B" and st == "FAIL":
                ws[f"B{row}"].fill = fail_fill
        row += 1

    if d["violations"]:
        from agent.reporting.formatter import format_grouped_errors
        row += 2
        ws[f"A{row}"] = t("export_violation_detail", "en")
        ws[f"A{row}"].font = header_font
        row += 1
        for g in format_grouped_errors(d["violations"], lang="en", humanize=True):
            for item in g["items"]:
                ws[f"A{row}"] = f"{g['category_label']}: {item}"
                ws.merge_cells(f"A{row}:B{row}")
                ws[f"A{row}"].alignment = Alignment(wrap_text=True)
                row += 1


def _get_remark_for_category(cat_key: str, status: str, violations: list, lang: str) -> str:
    """Get remark for a category. Uses pass remarks or violation message."""
    from agent.i18n import t

    remark_map = {
        "Overview": "remark_overview",
        "DD": "remark_dd",
        "Source": "remark_source",
        "IT/ST": "remark_it_st",
        "User_Guide": "remark_user_guide",
        "Release_Note": "remark_release_note",
    }
    cat_to_violation = {"User_Guide": "User Guide", "Release_Note": "Release Note"}
    violation_cat = cat_to_violation.get(cat_key, cat_key)

    if str(status).upper() == "PASS":
        return t(remark_map.get(cat_key, "remark_overview"), lang)
    for v in violations:
        if v.get("category") == violation_cat:
            return v.get("message", "")
    return ""


def export_report_docx(report_dict: dict, lang: str = "vi") -> bytes:
    """Generate Word document from PQA report. Returns bytes. lang: vi|en."""
    if not HAS_DOCX:
        raise ImportError("python-docx is required for Word export. Install: pip install python-docx")
    from agent.i18n import t

    d = _report_to_dict(report_dict)
    vs = d.get("validation_summary", {})
    overall = d["overall_status"].upper()
    is_pass = overall == "PASS"

    if lang == "vi":
        return _export_docx_vi(d, vs, overall, is_pass)
    return _export_docx_en(d, vs, overall)


def _export_docx_vi(d, vs, overall, is_pass) -> bytes:
    """Vietnamese Word: narrative structure."""
    from agent.i18n import t

    doc = Document()

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(t("export_report_title_docx", "vi"))
    run.bold = True
    run.font.size = Pt(14)
    doc.add_paragraph()

    # I. Thông tin chung
    p = doc.add_paragraph()
    p.add_run("I. " + t("export_section_general", "vi")).bold = True
    p = doc.add_paragraph()
    if d.get("project_name"):
        p.add_run(f"{t('export_project', 'vi')}: ").bold = True
        p.add_run(d["project_name"] + "\n")
    p.add_run(f"{t('release', 'vi')}: ")
    if d.get("release_info"):
        for r in d.get("release_info", [])[:1]:
            p.add_run(f"{r.get('name', '')} | ")
    p.add_run(f"{t('export_assessment_date', 'vi')}: {datetime.now().strftime('%d/%m/%Y %H:%M')}\n")
    if d.get("scope"):
        p.add_run(f"{t('export_scope', 'vi')}: {d['scope']}")
    doc.add_paragraph()

    # II. Tổng quan kết quả
    p = doc.add_paragraph()
    p.add_run("II. " + t("export_section_summary", "vi")).bold = True
    p = doc.add_paragraph()
    total = vs.get("total_checks", 0) or 6
    failed = vs.get("failed_checks", 0) or 0
    score = vs.get("health_score", 0) or 0
    if is_pass:
        p.add_run(t("export_summary_para", "vi", n=total))
    else:
        p.add_run(t("export_summary_para_fail", "vi", n=total, failed=failed, score=score))
    doc.add_paragraph()

    # III. Chi tiết kiểm tra
    p = doc.add_paragraph()
    p.add_run("III. " + t("export_section_detail", "vi")).bold = True
    doc.add_paragraph()
    cat_keys = ["Overview", "DD", "Source", "IT/ST", "User_Guide", "Release_Note"]
    table = doc.add_table(rows=7, cols=3)
    table.style = "Table Grid"
    hdr = table.rows[0].cells
    hdr[0].text = t("export_category", "vi")
    hdr[1].text = t("export_result", "vi")
    hdr[2].text = t("export_remark", "vi")
    for c in hdr:
        if c.paragraphs:
            for r in c.paragraphs[0].runs:
                r.bold = True
    for i, (label, status) in enumerate(_get_category_rows(d, "vi")):
        cat_key = cat_keys[i]
        table.rows[i + 1].cells[0].text = label
        st = str(status).upper()
        status_display = t("pass", "vi") if st == "PASS" else (t("fail", "vi") if st == "FAIL" else str(status))
        table.rows[i + 1].cells[1].text = status_display
        remark = _get_remark_for_category(cat_key, status, d["violations"], "vi")
        table.rows[i + 1].cells[2].text = remark
    doc.add_paragraph()

    # IV. Kết luận
    p = doc.add_paragraph()
    p.add_run("IV. " + t("export_conclusion", "vi")).bold = True
    p = doc.add_paragraph()
    concl = t("export_conclusion_pass", "vi") if is_pass else t("export_conclusion_fail", "vi")
    p.add_run(concl)

    if d["violations"]:
        from agent.reporting.formatter import format_grouped_errors
        doc.add_paragraph()
        p = doc.add_paragraph()
        p.add_run(t("export_violation_detail_label", "vi") + ":").bold = True
        grouped = format_grouped_errors(d["violations"], lang="vi", humanize=True)
        for g in grouped:
            p = doc.add_paragraph()
            p.add_run(g["category_label"] + ":").bold = True
            for item in g["items"]:
                doc.add_paragraph("  • " + item, style="List Bullet")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _export_docx_en(d, vs, overall) -> bytes:
    """English Word: original structure."""
    from agent.i18n import t

    doc = Document()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(t("export_report_title_docx", "en"))
    run.bold = True
    run.font.size = Pt(14)
    doc.add_paragraph(f"{t('export_time', 'en')}: {datetime.now().strftime('%d/%m/%Y %H:%M')}")

    overall_display = t("pass", "en") if overall == "PASS" else t("fail", "en")
    p = doc.add_paragraph()
    p.add_run(t("export_overall_result", "en") + ": ").bold = True
    p.add_run(overall_display)
    doc.add_paragraph()

    table = doc.add_table(rows=7, cols=2)
    table.style = "Table Grid"
    h0, h1 = table.rows[0].cells[0], table.rows[0].cells[1]
    h0.text = t("export_category", "en")
    h1.text = t("export_status", "en")
    for c in [h0, h1]:
        if c.paragraphs:
            for r in c.paragraphs[0].runs:
                r.bold = True
    for i, (label, status) in enumerate(_get_category_rows(d, "en")):
        table.rows[i + 1].cells[0].text = label
        st = str(status).upper()
        status_display = t("pass", "en") if st == "PASS" else (t("fail", "en") if st == "FAIL" else str(status))
        table.rows[i + 1].cells[1].text = status_display

    if d["violations"]:
        from agent.reporting.formatter import format_grouped_errors
        doc.add_paragraph()
        p = doc.add_paragraph()
        p.add_run(t("export_violation_detail_label", "en") + ":").bold = True
        grouped = format_grouped_errors(d["violations"], lang="en", humanize=True)
        for g in grouped:
            p = doc.add_paragraph()
            p.add_run(g["category_label"] + ":").bold = True
            for item in g["items"]:
                doc.add_paragraph("  • " + item, style="List Bullet")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
