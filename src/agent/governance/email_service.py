"""
Email service for release alerts. Wraps ReleaseAlertService.
"""
from typing import List, Optional

from agent.release_alert.service import ReleaseAlertService, get_risk_level


def send_release_alert(
    project_name: str,
    release_name: str,
    health_score: float,
    failed_items: List[dict],
    recipients: List[str],
    cc: Optional[List[str]] = None,
    language: str = "vi",
    sent_by: str = "system",
) -> None:
    """Send release alert email via SMTP."""
    svc = ReleaseAlertService()
    risk_level = get_risk_level(health_score)
    subject = svc.generate_subject(project_name, release_name, risk_level, language)
    body = svc.generate_body(
        project_name,
        release_name,
        health_score,
        risk_level,
        failed_items,
        language,
    )
    svc.send_email(recipients, subject, body, cc=cc)
