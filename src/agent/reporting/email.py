"""
Build and send warning emails via Microsoft Graph when violations occur.
"""
import logging
from typing import Any, Dict, List

from agent.reporting.models import PQAReport
from agent.sharepoint.client import send_email
from agent.validation.common import Violation

logger = logging.getLogger(__name__)


def send_release_validation_email(
    result: Dict[str, Any],
    to_emails: List[str],
    cc_emails: List[str] | None = None,
    lang: str = "vi",
) -> None:
    """
    Send ONE email per validation run summarizing all releases.
    Uses format_email_summary for subject and body.
    """
    if not to_emails:
        logger.warning("No recipient for release validation email")
        return
    from agent.reporting.formatter import format_email_summary

    formatted = format_email_summary(result, lang=lang)
    send_email(
        to_emails=to_emails,
        subject=formatted["subject"],
        body_html=formatted["body_html"],
        cc_emails=cc_emails or [],
    )


def build_email_body(
    project_name: str,
    violations: List[Violation],
    report: PQAReport,
    sharepoint_link: str = "",
) -> str:
    """Build HTML body for warning email."""
    lines = [
        f"<p>PQA Agent phát hiện vi phạm cho dự án <strong>{project_name}</strong>.</p>",
        "<ul>",
    ]
    for v in violations:
        lines.append(f"<li>[{v.category}] {v.code}: {v.message}")
        if v.file_paths:
            lines.append(f" File(s): {', '.join(v.file_paths)}")
        if v.details:
            lines.append(f" ({v.details})")
        lines.append("</li>")
    lines.append("</ul>")
    if sharepoint_link:
        lines.append(f'<p>Link SharePoint: <a href="{sharepoint_link}">{sharepoint_link}</a></p>')
    lines.append("<p>Vui lòng kiểm tra và khắc phục.</p>")
    return "\n".join(lines)


def send_violation_email(
    project_name: str,
    violations: List[Violation],
    report: PQAReport,
    to_emails: List[str],
    cc_emails: List[str] | None = None,
    sharepoint_link: str = "",
) -> None:
    """Send warning email to PM (and optionally CC committers)."""
    if not to_emails:
        logger.warning("No recipient for violation email")
        return
    subject = f"[PQA] Cảnh báo vi phạm - {project_name}"
    body = build_email_body(project_name, violations, report, sharepoint_link)
    send_email(
        to_emails=to_emails,
        subject=subject,
        body_html=body,
        cc_emails=cc_emails or [],
    )
