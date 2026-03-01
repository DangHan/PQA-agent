"""
APScheduler integration for Release Alert reminders.
"""
import json
import logging
from datetime import datetime, timedelta
from typing import Any, List, Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.date import DateTrigger

from agent.graph.workflow import run_pqa_check
from agent.release_alert.database import get_db_session
from agent.release_alert.models import ReleaseAlertLog
from agent.release_alert.service import ReleaseAlertService, get_risk_level

logger = logging.getLogger(__name__)

_scheduler: Optional[BackgroundScheduler] = None


def get_scheduler() -> BackgroundScheduler:
    """Get or create the global scheduler instance."""
    global _scheduler
    if _scheduler is None:
        _scheduler = BackgroundScheduler()
        _scheduler.start()
        logger.info("APScheduler started for release alert reminders")
    return _scheduler


def _run_reminder_job(alert_log_id: int) -> None:
    """
    Execute reminder: check if release still NOT_READY, then resend email.
    Update reminder_triggered = True.
    """
    logger.info("Running reminder job for alert_log_id=%s", alert_log_id)
    try:
        with get_db_session() as session:
            log = session.get(ReleaseAlertLog, alert_log_id)
            if not log:
                logger.warning("ReleaseAlertLog id=%s not found, skipping reminder", alert_log_id)
                return
            if log.reminder_triggered:
                logger.info("Reminder already triggered for alert_log_id=%s", alert_log_id)
                return

            # Check if release still NOT_READY (overall_status == FAIL)
            input_text = f"Dự án: {log.project_name}, Release: {log.release_name}"
            try:
                result = run_pqa_check(input_text, lang=log.language or "vi")
            except Exception as e:
                logger.warning("PQA check failed for reminder: %s. Will resend anyway.", e)
                result = None

            still_not_ready = False
            if result is not None:
                if isinstance(result, dict):
                    status = result.get("overall_status", result.get("status", ""))
                else:
                    status = getattr(result, "overall_status", "")
                still_not_ready = str(status).upper() == "FAIL"

            if not still_not_ready and result is not None:
                logger.info("Release %s/%s is now ready, skipping reminder resend", log.project_name, log.release_name)
                log.reminder_triggered = True
                return

            # Resend email
            recipients = [r.strip() for r in log.recipients.split(",") if r.strip()]
            if not recipients:
                logger.warning("No recipients for reminder, marking as triggered")
                log.reminder_triggered = True
                return

            failed_items: List[dict] = []
            if log.failed_items_json:
                try:
                    failed_items = json.loads(log.failed_items_json)
                except json.JSONDecodeError:
                    pass

            cc: List[str] = []
            if log.cc_json:
                try:
                    cc = json.loads(log.cc_json)
                except json.JSONDecodeError:
                    pass

            svc = ReleaseAlertService()
            subject = svc.generate_subject(log.project_name, log.release_name, log.risk_level, log.language)
            body = svc.generate_body(
                log.project_name,
                log.release_name,
                log.health_score,
                log.risk_level,
                failed_items,
                log.language,
            )
            svc.send_email(recipients, subject, body, cc=cc if cc else None)

            log.reminder_triggered = True
            logger.info("Reminder email resent for alert_log_id=%s", alert_log_id)
    except Exception as e:
        logger.exception("Reminder job failed for alert_log_id=%s: %s", alert_log_id, e)
        raise


def schedule_reminder(
    alert_log_id: int,
    reminder_days: int,
    release_date: Optional[str] = None,
) -> None:
    """Schedule a reminder job to run after reminder_days.

    If ``release_date`` (ISO format) is provided, the reminder time will be
    calculated as ``release_date - reminder_days`` (clamped to now if that
    date is already past). Otherwise it uses ``now + reminder_days`` as before.
    """
    now = datetime.now()
    run_at = now + timedelta(days=reminder_days)
    if release_date:
        try:
            rd = datetime.fromisoformat(release_date)
            candidate = rd - timedelta(days=reminder_days)
            # do not schedule in the past; fall back to now
            if candidate > now:
                run_at = candidate
        except Exception:
            # if parsing fails, just use default
            pass
    sched = get_scheduler()
    job_id = f"release_alert_reminder_{alert_log_id}"
    sched.add_job(
        _run_reminder_job,
        trigger=DateTrigger(run_date=run_at),
        args=[alert_log_id],
        id=job_id,
        replace_existing=True,
    )
    logger.info(
        "Scheduled reminder for alert_log_id=%s in %s days (run_at=%s, release_date=%s)",
        alert_log_id,
        reminder_days,
        run_at,
        release_date,
    )
