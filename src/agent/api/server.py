"""
FastAPI application for PQA check endpoint and chat UI.
"""
import shutil
from pathlib import Path
import json
import logging
from contextlib import asynccontextmanager
from typing import List, Optional, Union

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from agent.config import get_settings
from agent.graph.workflow import run_pqa_check
from agent.sharepoint.mock_client import _MOCK_UPLOADS_DIR, list_mock_children, list_projects_from_mock_uploads, seed_mock_uploads_for_project
from agent.validation.common import RequestMoreInfoResponse

# Thư mục gốc project: server.py nằm ở src/agent/api/ -> lên 4 cấp
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
_CHAT_HTML = _PROJECT_ROOT / "sharepoint" / "sample-webpart" / "chat.html"
_MOCK_SHAREPOINT_HTML = _PROJECT_ROOT / "sharepoint" / "sample-webpart" / "mock-sharepoint.html"

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: init release alert scheduler. Shutdown: stop scheduler."""
    from agent.release_alert.scheduler import get_scheduler
    get_scheduler()
    yield
    try:
        from agent.release_alert import scheduler as release_alert_scheduler
        if release_alert_scheduler._scheduler:
            release_alert_scheduler._scheduler.shutdown(wait=False)
    except Exception:
        pass


app = FastAPI(title="PQA SharePoint Agent", version="0.1.0", lifespan=lifespan)

# Ensure basic logging is configured so library loggers (workflow) are visible
log_level = logging.INFO
logging.basicConfig(level=log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

# Add file handler to capture logs in pqa.log as well
log_file = _PROJECT_ROOT / "pqa.log"
file_handler = logging.FileHandler(str(log_file), encoding="utf-8")
file_handler.setLevel(log_level)
file_formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
file_handler.setFormatter(file_formatter)
root_logger = logging.getLogger()
# Avoid adding duplicate handlers if already present
if not any(isinstance(h, logging.FileHandler) and getattr(h, "baseFilename", None) == str(log_file) for h in root_logger.handlers):
    root_logger.addHandler(file_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CheckReleaseRequest(BaseModel):
    input_text: str = Field(description="Free-text input (mục 4 format)")
    lang: Optional[str] = Field(default="vi", description="Language for display: vi (Vietnamese) | en (English)")
    project_code: Optional[str] = Field(default=None, description="Optional override project code")
    context_project: Optional[str] = Field(default=None, description="Project of current folder (mock UI). Chỉ cho phép kiểm tra dự án này.")
    partial_spec: Optional[dict] = Field(default=None, description="Từ REQUEST_MORE_INFO trước đó - merge để nhập dần.")
    previous_input: Optional[str] = Field(default=None, description="input_used từ lần trước - giữ nguyên Release 1 – DD, v.v.")
    options: Optional[dict] = Field(default=None)
    executed_by: Optional[str] = Field(default="chat-ui", description="User who triggered validation (for audit log)")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/governance/history")
def get_validation_history(project_name: Optional[str] = None, release_name: Optional[str] = None, limit: int = 10):
    """Get validation history (last N records). Filter by project_name and/or release_name."""
    from agent.governance.audit_log import get_validation_history as _get_history
    return {"history": _get_history(project_name=project_name, release_name=release_name, limit=limit)}


@app.get("/api/governance/dashboard")
def get_dashboard(project_name: Optional[str] = None, release_name: Optional[str] = None):
    """Get dashboard summary: total runs, pass/fail counts, fail rate."""
    from agent.governance.audit_log import get_dashboard_summary
    return get_dashboard_summary(project_name=project_name, release_name=release_name)


@app.get("/api/governance/statistics")
def get_global_statistics():
    """Get global project statistics from audit log."""
    from agent.governance.statistics_service import get_global_statistics as _get_stats
    return _get_stats()


@app.get("/api/debug/trace")
def debug_trace(q: str = "Dự án: PROJ1"):
    """
    Debug endpoint: trace full flow for given input.
    Returns: parser config, parse result, validation result, workflow result.
    """
    from agent.config import get_settings
    from agent.llm.parsers import parse_input_to_spec
    from agent.validation.common import validate_project_spec
    from agent.graph.workflow import run_pqa_check, run_pqa_check_state

    settings = get_settings()
    trace = {
        "input": q,
        "config": {
            "llm_api_key": "SET" if (settings.llm_api_key and settings.llm_api_key.strip()) else "EMPTY",
            "llm_chat_model": settings.llm_chat_model,
            "llm_base_url": settings.llm_base_url or "(default)",
        },
        "parse_result": None,
        "validation_result": None,
        "workflow_result_type": None,
        "workflow_state_keys": None,
        "final_response_status": None,
    }
    try:
        try:
            spec = parse_input_to_spec(q)
        except Exception as parse_err:
            trace["parse_error"] = str(parse_err)
            from agent.llm.parsers import _fallback_parse
            spec = _fallback_parse(q)
            trace["used_fallback"] = True
        trace["parse_result"] = {
            "project_name": spec.project_name,
            "releases_count": len(spec.releases),
            "releases": [{"name": r.name, "date": str(r.release_date), "deliverables": r.deliverables} for r in spec.releases],
        }
        need_more = validate_project_spec(spec)
        trace["validation_result"] = {
            "need_more_info": need_more is not None,
            "missing_fields": need_more.missing_fields if need_more else [],
        }
        final = run_pqa_check(q)
        trace["workflow_result_type"] = type(final).__name__
        trace["final_response_status"] = final.get("status") if isinstance(final, dict) else getattr(final, "overall_status", None)
        state = run_pqa_check_state(q)
        trace["workflow_state_keys"] = list(state.keys()) if isinstance(state, dict) else None
    except Exception as e:
        trace["error"] = str(e)
        import traceback
        trace["traceback"] = traceback.format_exc()
    return trace


@app.get("/chat", response_class=FileResponse)
def chat_page():
    """Trang giao diện chat PQA Agent – dùng khi tích hợp SharePoint (link/icon mở chat)."""
    if not _CHAT_HTML.exists():
        raise HTTPException(status_code=404, detail="Chat UI not found")
    return FileResponse(
        _CHAT_HTML,
        media_type="text/html",
        headers={"Cache-Control": "no-cache, no-store, must-revalidate", "Pragma": "no-cache"},
    )


@app.get("/api/mock/children")
def mock_children(path: str = "", project_name: str = "DEMOPROJ"):
    """Mock SharePoint: trả về danh sách con (folder + file) của path cho UI giống SharePoint."""
    children = list_mock_children(path, project_name=project_name)
    return {"path": path or "", "children": children}


@app.post("/api/mock/create-folder")
def mock_create_folder(path: str = "", folder_name: str = ""):
    """
    Tạo thư mục mới trong mock SharePoint.
    Cấu trúc: {project}/Deliverables/Release_X (project trước, Deliverables sau).
    path: đường dẫn cha (vd: "" | DEMOPROJ | DEMOPROJ/Deliverables).
    folder_name: tên thư mục cần tạo.
    """
    if not folder_name or not folder_name.strip():
        raise HTTPException(status_code=400, detail="folder_name is required")
    safe_name = "".join(c for c in folder_name.strip() if c.isalnum() or c in "._- ")
    if not safe_name:
        raise HTTPException(status_code=400, detail="Invalid folder name")
    base_path = (path or "").strip()
    full_path = f"{base_path}/{safe_name}".strip("/") if base_path else safe_name
    target = _safe_upload_path(full_path)
    try:
        target.mkdir(parents=True, exist_ok=True)
        return {"path": full_path, "created": safe_name}
    except OSError as e:
        raise HTTPException(status_code=500, detail=str(e))


def _save_report_if_enabled(report_dict: dict) -> Optional[Path]:
    """Lưu báo cáo ra file JSON trong thư mục reports/ nếu PQA_SAVE_REPORT=True."""
    try:
        settings = get_settings()
        if not getattr(settings, "save_report_to_file", True):
            return None
        reports_dir = _PROJECT_ROOT / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)
        from datetime import datetime
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = reports_dir / f"PQA_Report_{ts}.json"
        import json
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(report_dict, f, ensure_ascii=False, indent=2)
        logging.getLogger(__name__).info("Report saved to %s", out_path)
        return out_path
    except Exception as e:
        logging.getLogger(__name__).warning("Failed to save report: %s", e)
        return None


def _safe_upload_path(base_path: str) -> Path:
    """Tạo path an toàn trong mock_uploads, chặn path traversal."""
    safe = base_path.strip("/").replace("..", "").replace("\\", "/")
    target = _MOCK_UPLOADS_DIR / safe
    try:
        target_resolved = target.resolve()
        base_resolved = _MOCK_UPLOADS_DIR.resolve()
        target_resolved.relative_to(base_resolved)
        return target_resolved
    except (ValueError, OSError):
        raise HTTPException(status_code=400, detail="Invalid path")


@app.post("/api/mock/upload")
async def mock_upload(path: str = "", project_name: str = "DEMOPROJ", files: list[UploadFile] = File(default=[])):
    """
    Upload file vào mock SharePoint.
    Cấu trúc: {project}/Deliverables/Release_X.
    path: đường dẫn tương đối (vd: DEMOPROJ/Deliverables/Release_1).
    Nếu path rỗng, dùng {project_name}/Deliverables làm mặc định.
    """
    if not files:
        raise HTTPException(status_code=400, detail="No files provided")
    base_path = path.strip() or f"{project_name}/Deliverables"
    target_dir = _safe_upload_path(base_path)
    target_dir.mkdir(parents=True, exist_ok=True)
    saved = []
    for uf in files:
        if not uf.filename or uf.filename.strip() == "":
            continue
        # Sanitize filename
        safe_name = "".join(c for c in uf.filename if c.isalnum() or c in "._- ")
        if not safe_name:
            safe_name = "uploaded_file"
        dest = target_dir / safe_name.strip()
        content = await uf.read()
        dest.write_bytes(content)
        saved.append(safe_name.strip())
    return {"path": base_path, "saved": saved}


@app.delete("/api/mock/delete")
def mock_delete(path: str = "", name: str = ""):
    """
    Xóa file hoặc thư mục trong mock SharePoint.
    path: đường dẫn cha (vd: DEMOPROJ/Deliverables/Release_1).
    name: tên file hoặc thư mục cần xóa.
    Hỗ trợ cả cấu trúc mới (project/Deliverables) và cũ (Deliverables/project).
    """
    if not name or not name.strip():
        raise HTTPException(status_code=400, detail="name is required")
    safe_name = "".join(c for c in name.strip() if c.isalnum() or c in "._- ")
    if not safe_name:
        raise HTTPException(status_code=400, detail="Invalid name")
    base_path = (path or "").strip()
    full_path = f"{base_path}/{safe_name}".strip("/") if base_path else safe_name
    target = _safe_upload_path(full_path)
    if not target.exists():
        # Cấu trúc cũ: project ở root có thể nằm trong Deliverables/
        if not base_path:
            alt = _safe_upload_path(f"Deliverables/{safe_name}")
            if alt.exists():
                target = alt
                full_path = f"Deliverables/{safe_name}"
        if not target.exists():
            raise HTTPException(status_code=404, detail="Not found")
    try:
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()
        return {"path": full_path, "deleted": safe_name}
    except OSError as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/mock/seed")
def mock_seed(project: str = "DEMOPROJECT"):
    """
    Tạo mock thư mục và file cho 3 release trong Deliverables của project.
    Dùng cho test: Release_1 (DD), Release_2 (Source, IT, ST, Test evidence, User guide),
    Release_3 (đầy đủ + Release Note).
    """
    safe = "".join(c for c in (project or "DEMOPROJECT").strip() if c.isalnum() or c in "._- ") or "DEMOPROJECT"
    created = seed_mock_uploads_for_project(safe)
    return {"project": safe, "created": created, "count": len(created)}


@app.get("/sharepoint", response_class=FileResponse)
def mock_sharepoint_page():
    """Trang mock SharePoint – giao diện giống thư viện tài liệu SharePoint cho demo."""
    if not _MOCK_SHAREPOINT_HTML.exists():
        raise HTTPException(status_code=404, detail="Mock SharePoint UI not found")
    return FileResponse(_MOCK_SHAREPOINT_HTML, media_type="text/html")


class SendAlertRequest(BaseModel):
    """Request body for POST /api/release/send-alert."""
    project_name: str = Field(default="", description="Project name")
    release_name: str = Field(default="", description="Release name")
    health_score: float = Field(default=0, description="Health score (0-100)")
    failed_items: List[dict] = Field(default_factory=list, description="List of failed items")
    recipients: List[str] = Field(description="Email recipients")
    cc: Optional[List[str]] = Field(default=None, description="CC recipients")
    language: str = Field(default="vi", description="vi | en")
    schedule_reminder: bool = Field(default=False, description="Schedule reminder email")
    reminder_days: int = Field(default=1, description="Days until reminder (1, 3, or 7)")
    # new field: optionally schedule relative to a release date instead of now
    release_date: Optional[str] = Field(default=None, description="Release date (YYYY-MM-DD) used for computing reminder time")
    sent_by: str = Field(description="User who triggered the alert")
    full_report: Optional[dict] = Field(default=None, description="Full project evaluation (releases, project_summary) for single-email summary")


class ExportReportRequest(BaseModel):
    report: dict = Field(description="PQA report data from check-release response")


VALID_REMINDER_DAYS = (1, 3, 7)


@app.post("/api/release/send-alert")
def send_release_alert(req: SendAlertRequest):
    """
    Send release alert email when release_status == NOT_READY.
    Optionally schedule a reminder to resend if release still not ready after N days.
    """
    logger = logging.getLogger(__name__)
    try:
        if req.schedule_reminder and req.reminder_days not in VALID_REMINDER_DAYS:
            raise HTTPException(
                status_code=400,
                detail=f"reminder_days must be one of {VALID_REMINDER_DAYS}",
            )
        if not req.recipients:
            raise HTTPException(status_code=400, detail="recipients is required")

        from agent.release_alert.database import get_db_session
        from agent.release_alert.models import ReleaseAlertLog
        from agent.release_alert.scheduler import schedule_reminder
        from agent.release_alert.service import ReleaseAlertService, get_risk_level
        from agent.reporting.formatter import format_email_summary

        if req.full_report and req.full_report.get("releases"):
            formatted = format_email_summary(req.full_report, lang=req.language)
            subject = formatted["subject"]
            body = formatted["body_html"]
            project_name = req.full_report.get("project_name") or req.project_name or "Unknown"
            summary = req.full_report.get("project_summary") or {}
            health_score = int(sum(r.get("health_score", 0) for r in req.full_report.get("releases", [])) / max(1, len(req.full_report.get("releases", []))))
            release_name = f"{summary.get('total_releases', 0)} releases"
            risk_level = get_risk_level(health_score)
        else:
            risk_level = get_risk_level(req.health_score)
            svc = ReleaseAlertService()
            subject = svc.generate_subject(req.project_name, req.release_name, risk_level, req.language)
            body = svc.generate_body(
                req.project_name,
                req.release_name,
                req.health_score,
                risk_level,
                req.failed_items,
                req.language,
            )
            project_name = req.project_name
            release_name = req.release_name
            health_score = req.health_score
            risk_level = get_risk_level(health_score)

        svc = ReleaseAlertService()
        svc.send_email(req.recipients, subject, body, cc=req.cc)

        recipients_str = ",".join(req.recipients)
        cc_str = json.dumps(req.cc) if req.cc else None
        failed_json = None
        if req.full_report and req.full_report.get("violations"):
            failed_json = json.dumps(req.full_report["violations"])
        elif req.failed_items:
            failed_json = json.dumps(req.failed_items)

        with get_db_session() as session:
            log = ReleaseAlertLog(
                project_name=project_name,
                release_name=release_name,
                health_score=health_score,
                risk_level=risk_level,
                recipients=recipients_str,
                sent_by=req.sent_by,
                reminder_scheduled=req.schedule_reminder,
                reminder_triggered=False,
                failed_items_json=failed_json,
                cc_json=cc_str,
                language=req.language or "vi",
            )
            session.add(log)
            session.flush()
            alert_id = log.id

        if req.schedule_reminder:
            # pass release_date through; schedule_reminder will interpret it
            schedule_reminder(alert_id, req.reminder_days, req.release_date)

        return {
            "status": "ok",
            "message": "Release alert email sent",
            "alert_id": alert_id,
            "reminder_scheduled": req.schedule_reminder,
        }
    except HTTPException:
        raise
    except ValueError as e:
        logger.exception("Release alert validation error: %s", e)
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("Release alert failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/report/export")
def export_report(req: ExportReportRequest, format: str = "xlsx", lang: str = "vi"):
    """
    Export PQA report to Excel (.xlsx) or Word (.docx).
    format: xlsx | docx
    lang: vi | en for display strings
    """
    try:
        from agent.reporting.export import export_report_xlsx, export_report_docx
        from datetime import datetime

        if not req.report:
            raise HTTPException(status_code=400, detail="report is required")
        lang = (lang or req.report.get("lang") or "vi").strip().lower()
        if lang not in ("vi", "en"):
            lang = "vi"
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        if format.lower() == "xlsx":
            content = export_report_xlsx(req.report, lang=lang)
            return Response(
                content=content,
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"Content-Disposition": f'attachment; filename="PQA_Report_{ts}.xlsx"'},
            )
        elif format.lower() == "docx":
            content = export_report_docx(req.report, lang=lang)
            return Response(
                content=content,
                media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                headers={"Content-Disposition": f'attachment; filename="PQA_Report_{ts}.docx"'},
            )
        else:
            raise HTTPException(status_code=400, detail="format must be xlsx or docx")
    except ImportError as e:
        raise HTTPException(status_code=500, detail=f"Export not available: {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/check-release")
def check_release(req: CheckReleaseRequest) -> Union[dict, dict]:
    """
    Run PQA check on the given input. Returns:
    - REQUEST_MORE_INFO if input is incomplete (ask user for more details)
    - PQA Report if validation passes (status=PASS/FAIL, categories, violations)
    """
    try:
        # If caller requested debug, return full workflow state for inspection
        if req.options and isinstance(req.options, dict) and req.options.get("debug"):
            from agent.graph.workflow import run_pqa_check_state

            state = run_pqa_check_state(req.input_text)
            # Try to include a best-effort report object if present
            report = None
            if isinstance(state, dict):
                report = state.get("report")
            return {"debug_state": state, "report": report}

        lang = (req.lang or "vi").strip().lower()
        if lang not in ("vi", "en"):
            lang = "vi"

        # Chỉ cho phép kiểm tra dự án của thư mục hiện tại (khi context_project được truyền từ mock UI)
        ctx = (req.context_project or "").strip()
        if ctx:
            from agent.llm.parsers import parse_input_to_spec, _fallback_parse
            from agent.graph.workflow import _merge_input_for_parse
            merged = _merge_input_for_parse(
                req.input_text or "",
                previous_input=req.previous_input,
                partial_spec=req.partial_spec,
            )
            try:
                spec = parse_input_to_spec(merged)
            except Exception:
                spec = _fallback_parse(merged)
            parsed_project = (spec.project_name or "").strip()
            if parsed_project and parsed_project.upper() != ctx.upper():
                err_vi = f"Tên dự án không đúng. Bạn đang ở thư mục dự án '{ctx}'. Chỉ được kiểm tra dự án của thư mục hiện tại."
                err_en = f"Project name mismatch. You are in project folder '{ctx}'. Only the current folder's project can be validated."
                return {
                    "status": "REQUEST_MORE_INFO",
                    "prompt": err_vi if lang == "vi" else err_en,
                    "missing_fields": ["project_name"],
                }

        result = run_pqa_check(
            req.input_text,
            lang=lang,
            partial_spec=req.partial_spec,
            previous_input=req.previous_input,
        )

        # Check if result is request for more info
        if isinstance(result, dict) and result.get("status") == "REQUEST_MORE_INFO":
            return result

        # Otherwise return PQA report
        report_dict = None
        if hasattr(result, "to_api_dict"):
            report_dict = result.to_api_dict(lang=lang)
        elif isinstance(result, dict):
            report_dict = result
        else:
            return {"status": "FAIL", "error": "Invalid report format"}

        # Lưu báo cáo ra file nếu được cấu hình
        if report_dict:
            _save_report_if_enabled(report_dict)
        # Audit log (Governance Phase 1)
        if report_dict and report_dict.get("overall_status"):
            try:
                from agent.governance.audit_log import save_validation_log
                user = req.executed_by or "chat-ui"
                save_validation_log(report_dict, user=user)
            except Exception as e:
                logging.getLogger(__name__).warning("Audit log save failed: %s", e)

        return report_dict
            
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        import traceback
        logging.getLogger(__name__).exception("check_release failed: %s", e)
        logging.getLogger(__name__).error("Traceback: %s", traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))
