"""
Formatting layer for Release Validation Agent.
Standardizes all outputs (Console, HTML, Word, Email) to enterprise Vietnamese format.
"""
from typing import Any, Dict, List, Optional

from agent.i18n import t


# Category display names (Vietnamese enterprise)
CATEGORY_LABELS_VI: Dict[str, str] = {
    "Overview": "Tổng quan",
    "DD": "Tài liệu thiết kế (DD)",
    "Source": "Mã nguồn",
    "IT/ST": "IT/ST",
    "User Guide": "Tài liệu hướng dẫn",
    "User_Guide": "Tài liệu hướng dẫn",
    "Release Note": "Ghi chú phát hành",
    "Release_Note": "Ghi chú phát hành",
}


# Message patterns -> human-readable (Vietnamese)
_MESSAGE_TO_HUMAN_VI: Dict[str, str] = {
    "st report missing": "Thiếu báo cáo ST",
    "it report missing": "Thiếu báo cáo IT",
    "test evidence missing": "Thiếu Test Evidence",
    "missing user guide": "Thiếu tài liệu hướng dẫn sử dụng",
    "user guide missing": "Thiếu tài liệu hướng dẫn sử dụng",
    "missing dd file": "Thiếu tài liệu thiết kế DD",
    "missing db design file": "Thiếu tài liệu thiết kế DB",
    "missing api design file": "Thiếu tài liệu thiết kế API",
}


def _humanize_message(code: str, message: str, lang: str = "vi") -> str:
    """Convert raw error code/message to business-readable description."""
    msg_lower = (message or "").strip().lower()
    if lang == "vi" and msg_lower in _MESSAGE_TO_HUMAN_VI:
        return _MESSAGE_TO_HUMAN_VI[msg_lower]
    key = f"error_{code}" if code else "error_ERROR"
    human = t(key, lang)
    if human and human != key:
        return human
    return message or t("error_ERROR", lang)


def _get_category_label(category: str, lang: str = "vi") -> str:
    """Get display label for category."""
    if lang == "vi":
        return CATEGORY_LABELS_VI.get(category, category)
    return category


def _deduplicate_violations(violations: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Remove duplicate errors (same category + message)."""
    seen: set = set()
    unique: List[Dict[str, Any]] = []
    for v in violations:
        cat = v.get("category", "")
        msg = v.get("message", "").strip()
        key = (str(cat).strip(), msg)
        if key not in seen:
            seen.add(key)
            unique.append(v)
    return unique


def format_grouped_errors(
    violations: List[Dict[str, Any]],
    lang: str = "vi",
    humanize: bool = True,
    include_severity: bool = False,
) -> List[Dict[str, Any]]:
    """
    Group errors by category, remove duplicates.
    Returns list of {category, category_label, items: [str]}.
    If include_severity: items can be {message, severity} for UI display.
    """
    from agent.validation.common import VIOLATION_SEVERITY

    unique = _deduplicate_violations(violations)
    by_cat: Dict[str, List[Any]] = {}
    for v in unique:
        cat = v.get("category", "Khác")
        msg = v.get("message", "").strip()
        if humanize:
            code = v.get("code", "")
            msg = _humanize_message(code, msg, lang)
        if not msg:
            continue
        severity = VIOLATION_SEVERITY.get(v.get("code", ""), "Major")
        if cat not in by_cat:
            by_cat[cat] = []
        existing = {x.get("message", x) if isinstance(x, dict) else x for x in by_cat[cat]}
        if msg not in existing:
            by_cat[cat].append({"message": msg, "severity": severity} if include_severity else msg)

    result: List[Dict[str, Any]] = []
    for cat, items in sorted(by_cat.items()):
        if items:
            result.append({
                "category": cat,
                "category_label": _get_category_label(cat, lang),
                "items": items,
            })
    return result


def format_summary(
    result: Dict[str, Any],
    lang: str = "vi",
) -> Dict[str, Any]:
    """
    Format summary section for report.
    Returns dict with keys: header, summary_lines, conclusion, total_checks, failed_checks, percentage.
    """
    vs = result.get("validation_summary") or {}
    total = vs.get("total_checks", 0) or 6
    failed = vs.get("failed_checks", 0) or 0
    score = vs.get("health_score", 0) or 0
    overall = (result.get("overall_status") or "").upper()

    if overall == "PASS":
        header = "ĐỦ ĐIỀU KIỆN PHÁT HÀNH" if lang == "vi" else "ELIGIBLE FOR RELEASE"
        conclusion = "Đợt phát hành đáp ứng đầy đủ tiêu chí và có thể triển khai." if lang == "vi" else "Release meets all criteria and can proceed."
    elif overall == "WARNING" or (score >= 60 and score < 80):
        header = "CẦN BỔ SUNG TRƯỚC KHI PHÁT HÀNH" if lang == "vi" else "SUPPLEMENT REQUIRED BEFORE RELEASE"
        conclusion = "Căn cứ kết quả đánh giá, đợt phát hành cần bổ sung trước khi phát hành chính thức." if lang == "vi" else "Based on assessment, release requires supplementation before official release."
    else:
        header = "CHƯA ĐỦ ĐIỀU KIỆN PHÁT HÀNH" if lang == "vi" else "NOT ELIGIBLE FOR RELEASE"
        conclusion = "Căn cứ kết quả đánh giá, đợt phát hành hiện chưa đáp ứng đầy đủ điều kiện phát hành." if lang == "vi" else "Based on assessment, release does not meet deployment criteria."

    if lang == "vi":
        summary_lines = [
            f"Hệ thống đã thực hiện tổng cộng {total} hạng mục kiểm tra.",
            f"Có {failed} hạng mục chưa đạt yêu cầu.",
            f"Tỷ lệ hoàn thành tiêu chí: {score}%",
        ]
    else:
        summary_lines = [
            f"System performed {total} validation categories.",
            f"{failed} categories did not meet requirements.",
            f"Completion rate: {score}%",
        ]

    return {
        "header": header,
        "summary_lines": summary_lines,
        "conclusion": conclusion,
        "total_checks": total,
        "failed_checks": failed,
        "percentage": score,
        "overall": overall,
    }


def format_grouped_errors_text(
    violations: List[Dict[str, Any]],
    lang: str = "vi",
) -> str:
    """Format grouped errors as human-readable text (for console/enterprise report)."""
    grouped = format_grouped_errors(violations, lang=lang, humanize=True)
    if not grouped:
        return ""

    lines = []
    if lang == "vi":
        lines.append("Các hạng mục chưa đạt:")
    else:
        lines.append("Failed items:")
    lines.append("")

    for i, g in enumerate(grouped, 1):
        label = g["category_label"]
        lines.append(f"{i}. {label}")
        for item in g["items"]:
            lines.append(f"   - {item}")
        lines.append("")

    return "\n".join(lines).strip()


def format_email(
    project_name: str,
    release_name: str,
    result: Dict[str, Any],
    lang: str = "vi",
) -> Dict[str, str]:
    """
    Format email subject and body per enterprise template.
    Returns {subject, body_html}.
    """
    summary = format_summary(result, lang)
    grouped = format_grouped_errors(result.get("violations", []), lang=lang, humanize=True, include_severity=True)
    status_text = summary["header"]
    percentage = summary["percentage"]

    if lang == "vi":
        subject = f"[Thông báo đánh giá phát hành] {project_name} – {release_name} ({status_text})"
    else:
        subject = f"[Release Assessment Notification] {project_name} – {release_name} ({status_text})"

    body_html = (
        _build_email_html_vi(project_name, release_name, status_text, percentage, grouped)
        if lang == "vi"
        else _build_email_html_en(project_name, release_name, status_text, percentage, grouped)
    )
    return {"subject": subject, "body_html": body_html}


def _grouped_to_plain(grouped: List[Dict[str, Any]]) -> str:
    lines = []
    for g in grouped:
        lines.append(g["category_label"])
        for item in g["items"]:
            msg = item.get("message", item) if isinstance(item, dict) else item
            sev = item.get("severity", "") if isinstance(item, dict) else ""
            lines.append(f"  - [{sev}] {msg}" if sev else f"  - {msg}")
    return "\n".join(lines)


def _build_email_html_vi(
    project_name: str,
    release_name: str,
    status_text: str,
    percentage: int,
    grouped: List[Dict[str, Any]],
) -> str:
    rows = []
    for g in grouped:
        for item in g["items"]:
            msg = item.get("message", item) if isinstance(item, dict) else item
            sev = item.get("severity", "") if isinstance(item, dict) else ""
            sev_label = t(f"severity_{sev.lower()}", "vi") if sev else ""
            rows.append(f"<tr><td>{g['category_label']}</td><td>{sev_label}</td><td>{msg}</td></tr>")
    table = ""
    if rows:
        table = f"""<h3>Các hạng mục chưa đạt</h3>
<table border="1" cellpadding="6" cellspacing="0" style="border-collapse: collapse;">
<tr style="background: #f0f0f0;"><th>Hạng mục</th><th>Mức độ</th><th>Chi tiết</th></tr>
{"".join(rows)}
</table>"""
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"></head>
<body style="font-family: Arial, sans-serif; line-height: 1.6;">
<p>Kính gửi Anh/Chị,</p>
<p>Hệ thống đánh giá tự động đã hoàn tất kiểm tra đợt phát hành <strong>"{release_name}"</strong> của dự án <strong>"{project_name}"</strong>.</p>
<table style="margin: 16px 0;">
<tr><td><strong>Kết quả:</strong></td><td>{status_text}</td></tr>
<tr><td><strong>Tỷ lệ hoàn thành tiêu chí:</strong></td><td>{percentage}%</td></tr>
</table>
{table}
<p>Đề nghị nhóm dự án rà soát và bổ sung trước khi tiến hành phát hành chính thức.</p>
<p>Trân trọng.</p>
</body></html>"""


def _build_email_html_en(
    project_name: str,
    release_name: str,
    status_text: str,
    percentage: int,
    grouped: List[Dict[str, Any]],
) -> str:
    rows = []
    for g in grouped:
        for item in g["items"]:
            msg = item.get("message", item) if isinstance(item, dict) else item
            sev = item.get("severity", "") if isinstance(item, dict) else ""
            sev_label = t(f"severity_{sev.lower()}", "en") if sev else ""
            rows.append(f"<tr><td>{g['category_label']}</td><td>{sev_label}</td><td>{msg}</td></tr>")
    table = ""
    if rows:
        table = f"""<h3>Failed Items</h3>
<table border="1" cellpadding="6" cellspacing="0" style="border-collapse: collapse;">
<tr style="background: #f0f0f0;"><th>Category</th><th>Severity</th><th>Details</th></tr>
{"".join(rows)}
</table>"""
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"></head>
<body style="font-family: Arial, sans-serif; line-height: 1.6;">
<p>Dear Sir/Madam,</p>
<p>The automated assessment system has completed validation of release <strong>"{release_name}"</strong> for project <strong>"{project_name}"</strong>.</p>
<table style="margin: 16px 0;">
<tr><td><strong>Result:</strong></td><td>{status_text}</td></tr>
<tr><td><strong>Completion rate:</strong></td><td>{percentage}%</td></tr>
</table>
{table}
<p>Please review and supplement before proceeding with official release.</p>
<p>Best regards.</p>
</body></html>"""


def format_status_for_display(status: str, lang: str = "vi") -> str:
    """Map PASS/FAIL/WARNING to display terminology."""
    s = (status or "").upper()
    if s == "PASS":
        return "Đạt" if lang == "vi" else "Pass"
    if s == "FAIL":
        return "Không đạt" if lang == "vi" else "Fail"
    if s == "WARNING":
        return "Cần bổ sung" if lang == "vi" else "Warning"
    return status or ""


def format_release_output(release: Dict[str, Any], lang: str = "vi") -> str:
    """
    Format single release for UI/console output.
    ----------------------------------
    🔹 {release_name} ({release_date})
    ----------------------------------
    Trạng thái: {status}
    Tỷ lệ hoàn thành: {health_score}%
    If failed: Hạng mục chưa đạt: ...
    """
    release = release or {}
    lines = [
        "----------------------------------",
        f"🔹 {release.get('release_name', '')} ({release.get('release_date', '')})",
        "----------------------------------",
        f"{t('category_status', lang)}: {format_status_for_display(release.get('status', ''), lang)}",
        f"{t('health_score_alt', lang)}: {release.get('health_score', 0)}%",
    ]
    failed = release.get("failed_items") or []
    if failed:
        lines.append("")
        lines.append(f"{t('errors_by_section', lang)}:")
        for item in failed:
            cat = _get_category_label(item.get("category", ""), lang)
            desc = item.get("description", "")
            sev = item.get("severity", "")
            sev_label = t(f"severity_{sev.lower()}", lang) if sev else ""
            lines.append(f"- {cat}: {desc} ({t('severity', lang)}: {sev_label})")
    return "\n".join(lines)


def format_project_summary(result: Dict[str, Any], lang: str = "vi") -> str:
    """
    Format project summary section.
    ==================================
    TỔNG QUAN DỰ ÁN
    ==================================
    Tổng số release: X
    Đạt: X
    Cần bổ sung: X
    Không đạt: X
    """
    summary = result.get("project_summary") or {}
    total = summary.get("total_releases", 0)
    pass_count = summary.get("pass_count", 0)
    warning_count = summary.get("warning_count", 0)
    fail_count = summary.get("fail_count", 0)
    if lang == "vi":
        lines = [
            "==================================",
            "TỔNG QUAN DỰ ÁN",
            "==================================",
            f"Tổng số release: {total}",
            f"Đạt: {pass_count}",
            f"Cần bổ sung: {warning_count}",
            f"Không đạt: {fail_count}",
        ]
    else:
        lines = [
            "==================================",
            "PROJECT SUMMARY",
            "==================================",
            f"Total releases: {total}",
            f"Pass: {pass_count}",
            f"Warning: {warning_count}",
            f"Fail: {fail_count}",
        ]
    return "\n".join(lines)


def format_email_summary(result: Dict[str, Any], lang: str = "vi") -> Dict[str, str]:
    """
    Format single email for entire project (all releases).
    Returns {subject, body_html}.
    Subject: [Thông báo đánh giá phát hành] {ProjectName} – {FailCount} release cần xử lý
    """
    project_name = result.get("project_name", "Unknown")
    evaluation_date = result.get("evaluation_date", "")
    releases = result.get("releases") or []
    summary = result.get("project_summary") or {}
    fail_count = summary.get("fail_count", 0)
    warning_count = summary.get("warning_count", 0)
    total = summary.get("total_releases", 0)

    needs_action = fail_count + warning_count
    if lang == "vi":
        subject = f"[Thông báo đánh giá phát hành] {project_name} – {needs_action} release cần xử lý"
    else:
        subject = f"[Release Assessment Notification] {project_name} – {needs_action} release(s) need attention"

    body_parts = []
    if lang == "vi":
        body_parts.append("<p>Kính gửi Anh/Chị,</p>")
        body_parts.append(f'<p>Hệ thống đã hoàn tất đánh giá các mốc phát hành của dự án <strong>"{project_name}"</strong>.</p>')
        body_parts.append("<h3>Kết quả chi tiết:</h3>")
    else:
        body_parts.append("<p>Dear Sir/Madam,</p>")
        body_parts.append(f'<p>The system has completed assessment of all release milestones for project <strong>"{project_name}"</strong>.</p>')
        body_parts.append("<h3>Detailed results:</h3>")

    for r in releases:
        rn = r.get("release_name", "")
        rd = r.get("release_date", "")
        status = format_status_for_display(r.get("status", ""), lang)
        score = r.get("health_score", 0)
        body_parts.append(f"<div style='margin:16px 0;padding:12px;border:1px solid #e0e0e0;border-radius:6px;'>")
        body_parts.append(f"<strong>{rn}</strong> ({rd})<br>")
        body_parts.append(f"{t('category_status', lang)}: {status}<br>")
        body_parts.append(f"{t('health_score_alt', lang)}: {score}%")
        failed = r.get("failed_items") or []
        if failed:
            body_parts.append("<ul style='margin:8px 0 0 20px;'>")
            for item in failed:
                cat = _get_category_label(item.get("category", ""), lang)
                desc = item.get("description", "")
                body_parts.append(f"<li>{cat}: {desc}</li>")
            body_parts.append("</ul>")
        body_parts.append("</div>")

    if lang == "vi":
        body_parts.append("<h3>Tổng quan:</h3>")
        body_parts.append(f"<p>Tổng số release: {total}<br>")
        body_parts.append(f"Số release không đạt: {fail_count}<br>")
        body_parts.append(f"Số release cần bổ sung: {warning_count}</p>")
        body_parts.append("<p>Đề nghị nhóm dự án rà soát và bổ sung các hạng mục còn thiếu trước khi phát hành chính thức.</p>")
        body_parts.append("<p>Trân trọng.</p>")
    else:
        body_parts.append("<h3>Summary:</h3>")
        body_parts.append(f"<p>Total releases: {total}<br>")
        body_parts.append(f"Failed: {fail_count}<br>")
        body_parts.append(f"Warning: {warning_count}</p>")
        body_parts.append("<p>Please review and supplement missing items before official release.</p>")
        body_parts.append("<p>Best regards.</p>")

    body_html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"></head>
<body style="font-family: Arial, sans-serif; line-height: 1.6;">
{"".join(body_parts)}
</body></html>"""

    return {"subject": subject, "body_html": body_html}
