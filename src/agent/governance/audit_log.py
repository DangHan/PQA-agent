"""
Audit log for validation runs. Persists every validation to SQLite.
"""
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from agent.release_alert.database import get_db_session
from agent.release_alert.models import ValidationLog

logger = logging.getLogger(__name__)


def _to_iso_utc(dt: datetime) -> str:
    """Trả về ISO string có timezone (UTC). Trình duyệt chuyển sang giờ local của user."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def save_validation_log(result: Dict[str, Any], user: str = "system") -> Optional[str]:
    """
    Save a validation run to audit log.
    result: report dict from workflow (overall_status, validation_summary, project_name, release_info).
    user: executed_by (e.g. chat-ui, system, user email).
    Returns run_id or None on error.
    """
    try:
        run_id = str(uuid.uuid4())
        vs = result.get("validation_summary") or {}
        project_name = result.get("project_name") or "Unknown"
        release_info = result.get("release_info") or []
        first_release = release_info[0] if release_info else None
        release_name = first_release.get("name", "Release") if isinstance(first_release, dict) else (first_release or "Release")
        overall = (result.get("overall_status") or "FAIL").upper()
        # Map PASS/FAIL to status; WARNING if present
        status = "WARNING" if overall == "WARNING" else ("PASS" if overall == "PASS" else "FAIL")

        with get_db_session() as session:
            log = ValidationLog(
                run_id=run_id,
                project_name=project_name,
                release_name=release_name,
                executed_by=user,
                total_checks=vs.get("total_checks", 0),
                failed_checks=vs.get("failed_checks", 0),
                health_score=float(vs.get("health_score", 0)),
                status=status,
                email_sent=False,  # Updated when send-alert is called
            )
            session.add(log)
        logger.info("Validation log saved: run_id=%s project=%s release=%s status=%s", run_id, project_name, release_name, status)
        return run_id
    except Exception as e:
        logger.exception("Failed to save validation log: %s", e)
        return None


def mark_email_sent(run_id: str) -> bool:
    """Mark that email was sent for this validation run."""
    try:
        with get_db_session() as session:
            log = session.query(ValidationLog).filter(ValidationLog.run_id == run_id).first()
            if log:
                log.email_sent = True
                return True
        return False
    except Exception as e:
        logger.exception("Failed to mark email sent: %s", e)
        return False


def get_validation_history(
    project_name: Optional[str] = None,
    release_name: Optional[str] = None,
    limit: int = 10,
) -> List[Dict[str, Any]]:
    """
    Get validation history. Filter by project_name and/or release_name.
    Returns last N records.
    """
    try:
        with get_db_session() as session:
            q = session.query(ValidationLog).order_by(ValidationLog.executed_at.desc())
            if project_name:
                q = q.filter(ValidationLog.project_name == project_name)
            if release_name:
                q = q.filter(ValidationLog.release_name == release_name)
            rows = q.limit(limit).all()
            return [
                {
                    "run_id": r.run_id,
                    "project_name": r.project_name,
                    "release_name": r.release_name,
                    "executed_by": r.executed_by,
                    "executed_at": _to_iso_utc(r.executed_at) if r.executed_at else None,
                    "total_checks": r.total_checks,
                    "failed_checks": r.failed_checks,
                    "health_score": r.health_score,
                    "status": r.status,
                }
                for r in rows
            ]
    except Exception as e:
        logger.exception("Failed to get validation history: %s", e)
        return []


def get_dashboard_summary(
    project_name: Optional[str] = None,
    release_name: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Get dashboard summary: total runs, pass count, fail count, fail rate.
    """
    try:
        with get_db_session() as session:
            q = session.query(ValidationLog)
            if project_name:
                q = q.filter(ValidationLog.project_name == project_name)
            if release_name:
                q = q.filter(ValidationLog.release_name == release_name)
            all_rows = q.all()
            total = len(all_rows)
            pass_count = sum(1 for r in all_rows if r.status == "PASS")
            fail_count = sum(1 for r in all_rows if r.status == "FAIL")
            warning_count = sum(1 for r in all_rows if r.status == "WARNING")
            fail_rate = (fail_count / total * 100) if total else 0
            return {
                "total_runs": total,
                "pass_count": pass_count,
                "fail_count": fail_count,
                "warning_count": warning_count,
                "fail_rate_pct": round(fail_rate, 1),
            }
    except Exception as e:
        logger.exception("Failed to get dashboard summary: %s", e)
        return {"total_runs": 0, "pass_count": 0, "fail_count": 0, "warning_count": 0, "fail_rate_pct": 0}
