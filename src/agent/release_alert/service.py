"""
Release Alert Service: generate subject, body, send email via SMTP.
"""
import json
import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import List, Optional

from agent.config import get_settings

logger = logging.getLogger(__name__)

RISK_CRITICAL = "CRITICAL"
RISK_WARNING = "WARNING"
RISK_MINOR = "MINOR"


def get_risk_level(health_score: float) -> str:
    """
    Map health_score to risk level:
    < 60 → CRITICAL
    60–79 → WARNING
    >= 80 → MINOR
    """
    if health_score < 60:
        return RISK_CRITICAL
    if health_score < 80:
        return RISK_WARNING
    return RISK_MINOR


class ReleaseAlertService:
    """Service for generating and sending release alert emails."""

    def __init__(self):
        self._settings = get_settings()

    def generate_subject(
        self,
        project_name: str,
        release_name: str,
        risk_level: str,
        language: str = "vi",
    ) -> str:
        """Generate email subject per enterprise template."""
        from agent.reporting.formatter import format_summary

        result = {"overall_status": "FAIL", "validation_summary": {}}
        status_text = format_summary(result, language)["header"]
        if (language or "vi").strip().lower() == "en":
            return f"[Release Assessment Notification] {project_name} – {release_name} ({status_text})"
        return f"[Thông báo đánh giá phát hành] {project_name} – {release_name} ({status_text})"

    def generate_body(
        self,
        project_name: str,
        release_name: str,
        health_score: float,
        risk_level: str,
        failed_items: List[dict],
        language: str = "vi",
    ) -> str:
        """Generate HTML email body (enterprise template)."""
        from agent.reporting.formatter import format_email

        result = {
            "overall_status": "FAIL",
            "validation_summary": {"health_score": health_score},
            "violations": failed_items,
        }
        formatted = format_email(project_name, release_name, result, language)
        return formatted["body_html"]

    def send_email(
        self,
        recipients: List[str],
        subject: str,
        body_html: str,
        cc: Optional[List[str]] = None,
    ) -> None:
        """Send email via SMTP (config from env)."""
        settings = self._settings
        if not settings.smtp_host:
            raise ValueError("SMTP_HOST is not configured. Set SMTP_HOST in .env")
        if not recipients:
            raise ValueError("No recipients provided")

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = settings.email_from or settings.pm_email or settings.smtp_user or "noreply@localhost"
        msg["To"] = ", ".join(recipients)
        if cc:
            msg["Cc"] = ", ".join(cc)

        msg.attach(MIMEText(body_html, "html", "utf-8"))

        to_addrs = list(recipients)
        if cc:
            to_addrs.extend(cc)

        use_tls = settings.smtp_use_tls
        try:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
                if use_tls:
                    server.starttls()
                if settings.smtp_user and settings.smtp_password:
                    server.login(settings.smtp_user, settings.smtp_password)
                server.sendmail(msg["From"], to_addrs, msg.as_string())
            logger.info("Release alert email sent to %s", recipients)
        except smtplib.SMTPException as e:
            logger.exception("SMTP error sending release alert: %s", e)
            raise
        except Exception as e:
            logger.exception("Failed to send release alert email: %s", e)
            raise
