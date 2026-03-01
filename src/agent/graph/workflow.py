"""
LangGraph workflow: receive input -> parse -> traverse SharePoint -> classify -> validate -> aggregate -> notify -> report.
"""
import logging
import re
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, TypedDict, Union
from datetime import date

from langgraph.graph import END, StateGraph

from agent.config import get_settings
from agent.graph.classifier import classify_files
from agent.llm.parsers import parse_input_to_spec, _fallback_parse
from agent.reporting.email import send_violation_email
from agent.reporting.models import CategoryStatus, PQAReport
from agent.sharepoint.client import list_deliverables_for_path
from agent.sharepoint.mock_client import (
    create_mock_download_fn,
    list_deliverables_for_path_mock,
)
from agent.sharepoint.models import FileMetadata
from agent.validation.common import Category, ProjectSpec, ReleaseSpec, ValidationResult, Violation, validate_project_spec, RequestMoreInfoResponse, get_project_scope

logger = logging.getLogger(__name__)


def _make_download_fn(token: Optional[str] = None):
    """Create a function (FileMetadata) -> Path that downloads to temp and returns path."""
    try:
        from agent.sharepoint.client import download_file, get_access_token
        t = token or get_access_token()
    except Exception:
        return None
    temp_dir = Path(tempfile.mkdtemp(prefix="pqa_"))

    def download(meta: FileMetadata) -> Path:
        if not meta.download_url:
            raise ValueError(f"No download URL for {meta.path}")
        return download_file(meta.download_url, token=t, save_path=temp_dir / (meta.name or "file"))

    return download


def _read_file_content_fn(_meta: FileMetadata) -> str:
    """Stub: read file content for Release Note. Could use download + python-docx for .docx."""
    return ""


# --- State type for the graph
class WorkflowState(TypedDict, total=False):
    input_text: str
    lang: str  # vi | en for display strings
    project_spec: Optional[ProjectSpec]
    request_more_info: Optional[dict]
    needs_user_input: Optional[bool]
    more_info_request: Optional[dict]
    project_not_found: Optional[bool]
    release_files: List[List[FileMetadata]]
    release_classified: List[Dict[str, List[Any]]]
    validation_results: List[ValidationResult]
    violations: List[Violation]
    report: Optional[PQAReport]
    error: Optional[str]
    token: Optional[str]


def receive_input(state: WorkflowState) -> WorkflowState:
    """Normalize input and ensure request id / log."""
    text = (state.get("input_text") or "").strip()
    if not text:
        return {**state, "error": "Input text is empty"}
    return {**state, "input_text": text}


def parse_input_llm(state: WorkflowState) -> WorkflowState:
    """Parse free text to ProjectSpec and validate it. Use fallback first for short input, else LLM."""
    if state.get("error"):
        logger.warning("[WORKFLOW] parse_input_llm SKIP (error in state): %s", state.get("error"))
        return state
    input_text = (state.get("input_text") or "").strip()
    logger.info("[WORKFLOW] parse_input_llm: input_text=%s", input_text[:100] if input_text else "(empty)")

    spec = None
    settings = get_settings()
    has_llm = bool(getattr(settings, "llm_api_key", "") and str(settings.llm_api_key).strip())
    # Khi có LLM: luôn thử parse bằng LLM (kể cả input ngắn/tự nhiên). Fallback chỉ khi LLM lỗi.
    # Khi không có LLM: input ngắn hoặc thiếu 🔹 -> dùng fallback ngay (tránh gọi LLM không cần thiết).
    if not has_llm and (len(input_text) < 80 or "🔹" not in input_text):
        spec = _fallback_parse(input_text)
        logger.info("[WORKFLOW] Used fallback (no LLM, short input): project_name=%s, releases=%d", spec.project_name, len(spec.releases))
    else:
        try:
            spec = parse_input_to_spec(input_text)
        except Exception as e:
            logger.warning("[WORKFLOW] LLM failed, fallback: %s", e)
            spec = _fallback_parse(input_text)

    try:
        spec_serial = spec.model_dump() if hasattr(spec, "model_dump") else spec.dict()
    except Exception:
        spec_serial = str(spec)
    logger.info("[WORKFLOW] Parsed spec: project_name=%s, releases=%d", spec.project_name, len(spec.releases))

    lang = (state.get("lang") or "vi").strip().lower()
    need_more_info = validate_project_spec(spec, lang=lang)
    missing = getattr(need_more_info, "missing_fields", []) if need_more_info else []
    logger.info("[WORKFLOW] validate_project_spec: need_more_info=%s, missing=%s", need_more_info is not None, missing)

    if need_more_info:
        logger.info("[WORKFLOW] Returning REQUEST_MORE_INFO")
        return {
            **state,
            "lang": lang,
            "request_more_info": need_more_info.model_dump(),
            "partial_spec": spec_serial,
            "needs_user_input": True,
        }

    logger.info("[WORKFLOW] Spec complete -> traverse_sharepoint")
    return {**state, "project_spec": spec_serial, "needs_user_input": False}


def check_if_spec_complete(state: WorkflowState) -> str:
    """
    Conditional node: check if spec is complete.
    Returns: "continue_processing" or "request_more_info"
    """
    if state.get("needs_user_input"):
        logger.info("[WORKFLOW] check_if_spec_complete -> request_more_info (needs_user_input)")
        return "request_more_info"
    if state.get("project_spec"):
        logger.info("[WORKFLOW] check_if_spec_complete -> continue_processing (has project_spec)")
        return "continue_processing"
    if state.get("error"):
        logger.info("[WORKFLOW] check_if_spec_complete -> handle_error")
        return "handle_error"
    logger.info("[WORKFLOW] check_if_spec_complete -> request_more_info (default)")
    return "request_more_info"


def request_more_info_node(state: WorkflowState) -> WorkflowState:
    """
    Return response asking user for more information.
    This is returned to the user; they should provide more input.
    """
    req = state.get("request_more_info")
    if not req:
        return {**state, "error": "Unknown validation error"}
    
    return {**state, "more_info_request": req}


def _check_project_exists(project_name: str, spec: ProjectSpec) -> tuple[bool, str | None, dict | None]:
    """
    Check if project exists. Returns (exists, error_key, params).
    If project not found, returns (False, key, {"project": ..., "sample": ...}).
    """
    settings = get_settings()
    use_mock = (
        settings.use_mock_graph
        or not settings.sharepoint_drive_id
        or not settings.azure_client_id
    )
    pn = (project_name or "").strip()

    if use_mock:
        from agent.sharepoint.mock_client import list_projects_from_mock_uploads
        allowed = list_projects_from_mock_uploads()
        if not allowed:
            valid_cfg = getattr(settings, "valid_projects", "") or ""
            allowed = [p.strip().upper() for p in valid_cfg.split(",") if p.strip()]
        if allowed and pn.upper() not in [a.upper() for a in allowed]:
            sample = ", ".join(sorted(allowed)[:20])
            if len(allowed) > 20:
                sample += "..."
            return False, "project_not_found_mock", {"project": pn, "sample": sample}
    else:
        try:
            from agent.sharepoint.client import get_access_token, list_projects_in_deliverables
            token = get_access_token()
            projects = list_projects_in_deliverables(token=token)
            projects_upper = {p.upper(): p for p in projects}
            if projects and pn.upper() not in projects_upper:
                sample = ", ".join(sorted(projects)[:20])
                if len(projects) > 20:
                    sample += "..."
                return False, "project_not_found_sharepoint", {"project": pn, "sample": sample}
        except Exception as e:
            logger.warning("Project check failed (continuing): %s", e)

    return True, None, None


def _release_folder_from_name(rel_name: str, index: int) -> str:
    """
    Map release name to folder: "Release 2 – Trước UAT" -> Release_2.
    Fallback: Release_{index+1} when name has no number.
    """
    if not rel_name:
        return f"Release_{index + 1}"
    m = re.search(r"Release[\s_]*(?:số\s*)?(\d+)", rel_name, re.IGNORECASE)
    if m:
        return f"Release_{m.group(1)}"
    return f"Release_{index + 1}"


def traverse_sharepoint(state: WorkflowState) -> WorkflowState:
    """For each release, list files under Deliverables/{project}/{release}. 
    
    When using mock, generate files based on user's actual project spec.
    Dùng mock khi chưa có Azure/Drive ID.
    Nếu không tìm thấy dự án -> yêu cầu người dùng nhập lại.
    """
    if state.get("error") or not state.get("project_spec"):
        return state
    spec_raw = state["project_spec"]
    spec = ProjectSpec(**spec_raw) if isinstance(spec_raw, dict) else spec_raw
    settings = get_settings()
    use_mock = (
        settings.use_mock_graph
        or not settings.sharepoint_drive_id
        or not settings.azure_client_id
    )

    # Kiểm tra dự án tồn tại trước khi traverse
    exists, err_key, err_params = _check_project_exists(spec.project_name, spec)
    if not exists and err_key:
        from agent.i18n import t
        lang = (state.get("lang") or "vi").strip().lower()
        prompt = t(err_key, lang, **err_params) if err_params else ""
        req = RequestMoreInfoResponse(
            status="REQUEST_MORE_INFO",
            missing_fields=[t("missing_project_name", lang)],
            prompt=prompt,
            partial_spec=spec
        )
        logger.info("[WORKFLOW] Project not found: %s -> REQUEST_MORE_INFO", spec.project_name)
        return {
            **state,
            "project_not_found": True,
            "request_more_info": req.model_dump(),
            "needs_user_input": True,
        }

    if use_mock:
        # Mock SharePoint: trả về file mẫu dựa trên user input spec
        # Files generated sẽ match những deliverables user đã chỉ định
        release_files: List[List[FileMetadata]] = []
        spec_dict = spec.model_dump() if hasattr(spec, 'model_dump') else spec.dict()
        logger.info("[WORKFLOW] traverse_sharepoint (mock): releases=%d", len(spec.releases))
        for i in range(len(spec.releases)):
            rel = spec.releases[i]
            release_folder = _release_folder_from_name(getattr(rel, "name", "") or "", i)
            try:
                # Pass spec so mock generates files based on user deliverables input
                files = list_deliverables_for_path_mock(
                    release_folder,
                    project_name=spec.project_name,
                    spec=spec_dict
                )
                release_files.append(files)
            except Exception as e:
                logger.warning("Mock list failed for %s/%s: %s", spec.project_name, release_folder, e)
                release_files.append([])
        logger.info("[WORKFLOW] traverse_sharepoint (mock): returned %d release file lists", len(release_files))
        return {**state, "release_files": release_files, "token": None, "use_mock": True}

    token = None
    try:
        token = state.get("token")
        if not token:
            from agent.sharepoint.client import get_access_token
            token = get_access_token()
    except Exception as e:
        logger.warning("Graph auth failed (demo mode?): %s", e)
        return {**state, "release_files": [[] for _ in spec.releases], "token": None}

    release_files = []
    for i, rel in enumerate(spec.releases):
        release_folder = _release_folder_from_name(getattr(rel, "name", "") or "", i)
        folder = f"{spec.project_name}/Deliverables/{release_folder}"
        try:
            files = list_deliverables_for_path(folder, token=token)
            release_files.append(files)
        except Exception as e:
            logger.warning("List files failed for %s: %s", folder, e)
            release_files.append([])

    return {**state, "release_files": release_files, "token": token}


def classify_files_node(state: WorkflowState) -> WorkflowState:
    """Classify files per release into categories."""
    if state.get("error"):
        return state
    release_files = state.get("release_files") or []
    release_classified: List[Dict[str, List[Any]]] = []
    for files in release_files:
        classified = classify_files(files)
        # Serialize for state (LangGraph state must be JSON-serializable or copyable)
        release_classified.append({
            cat.value: list(files)
            for cat, files in classified.items()
        })
    return {**state, "release_classified": release_classified}


def run_validations(state: WorkflowState) -> WorkflowState:
    """Run validators per release independently. Returns release_results for aggregate_result."""
    has_spec = bool(state.get("project_spec"))
    has_files = bool(state.get("release_files"))
    has_classified = bool(state.get("release_classified"))
    logger.info("[WORKFLOW] run_validations: has_spec=%s has_files=%s has_classified=%s", has_spec, has_files, has_classified)
    if state.get("error") or not has_spec:
        if not has_spec:
            logger.warning("[WORKFLOW] run_validations SKIP: no project_spec in state")
        return state
    try:
        from agent.validation.release_validator import validate_project

        spec_raw = state["project_spec"]
        spec = ProjectSpec(**spec_raw) if isinstance(spec_raw, dict) else spec_raw
        release_files = state.get("release_files") or []
        release_classified = state.get("release_classified") or []
        use_mock = state.get("use_mock", False)
        token = state.get("token")
        download_fn = create_mock_download_fn() if use_mock else _make_download_fn(token)
        lang = (state.get("lang") or "vi").strip().lower()

        files_list = [_to_file_list(f) for f in release_files]
        classified_list = release_classified

        project_eval = validate_project(
            spec=spec,
            release_files_list=files_list,
            release_classified_list=classified_list,
            download_fn=download_fn,
            lang=lang,
        )
        all_violations = []
        for r in project_eval.get("releases", []) or []:
            r = r or {}
            for v in (r.get("violations") or []):
                all_violations.append(Violation(**v) if isinstance(v, dict) else v)

        return {
            **state,
            "project_evaluation": project_eval,
            "violations": all_violations,
        }
    except Exception as e:
        logger.exception("run_validations failed: %s", e)
        return {**state, "error": str(e), "project_evaluation": None, "violations": []}


def _to_file_list(x: List[Any]) -> List[FileMetadata]:
    """Convert state-stored items back to FileMetadata if they are dicts."""
    out: List[FileMetadata] = []
    for item in (x or []):
        if isinstance(item, FileMetadata):
            out.append(item)
        elif isinstance(item, dict):
            dt = item.get("last_modified_datetime")
            if isinstance(dt, str):
                try:
                    from datetime import datetime
                    dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
                except Exception:
                    dt = None
            elif dt is not None and not hasattr(dt, "date"):
                dt = None
            out.append(FileMetadata(
                id=item.get("id", ""),
                name=item.get("name", ""),
                path=item.get("path", ""),
                size=int(item.get("size", 0) or 0),
                last_modified_datetime=dt,
                last_modified_by=item.get("last_modified_by"),
                download_url=item.get("download_url"),
            ))
    return out


def _normalize_validation_result(r: Any) -> ValidationResult:
    """State có thể chứa dict sau khi LangGraph truyền qua các node."""
    if isinstance(r, ValidationResult):
        return r
    if isinstance(r, dict):
        cat = r.get("category")
        if isinstance(cat, str):
            try:
                cat = Category(cat)
            except ValueError:
                cat = Category.OVERVIEW
        return ValidationResult(
            category=cat,
            passed=bool(r.get("passed", True)),
            violations=[Violation(**v) if isinstance(v, dict) else v for v in (r.get("violations") or [])],
        )
    raise TypeError(f"Unexpected type: {type(r)}")


def _make_fallback_report(state: WorkflowState, message: str) -> WorkflowState:
    """Luôn trả về state có report (dict) để LangGraph không làm mất khi serialize."""
    report = PQAReport(
        overall_status="FAIL",
        category_results=[],
        violations=[{"category": "System", "code": "ERROR", "message": message, "file_paths": []}],
        details=message,
    )
    return {**state, "report": report.model_dump()}


def _validation_summary(releases: list, overall: str = "FAIL") -> dict:
    """Tính validation_summary: health_score = passed_checks/total_checks (0% khi tất cả fail)."""
    total = sum((r or {}).get("total_checks", 0) for r in (releases or []))
    passed = sum((r or {}).get("total_checks", 0) - (r or {}).get("failed_checks", 0) for r in (releases or []))
    failed = sum((r or {}).get("failed_checks", 0) for r in (releases or []))
    health = int((passed / total) * 100) if total else 0
    return {
        "total_checks": total,
        "passed_checks": passed,
        "failed_checks": failed,
        "release_readiness_status": overall,
        "health_score": health,
    }


def aggregate_result(state: WorkflowState) -> WorkflowState:
    """Build PQAReport from validation results and violations. Luôn trả về state có 'report'."""
    try:
        if state.get("error"):
            err = state.get("error", "Unknown error")
            report = PQAReport(
                overall_status="FAIL",
                category_results=[],
                violations=[{"category": "System", "code": "ERROR", "message": str(err), "file_paths": []}],
                details=str(err),
            )
            return {**state, "report": report.model_dump()}
        from agent.reporting.formatter import format_release_output, format_project_summary, format_grouped_errors

        project_eval = state.get("project_evaluation")
        if not project_eval:
            # Fallback: run validation here if we have the required state (e.g. run_validations returned early)
            spec_raw = state.get("project_spec")
            release_files = state.get("release_files") or []
            release_classified = state.get("release_classified") or []
            if spec_raw and release_files and release_classified:
                try:
                    from agent.validation.release_validator import validate_project
                    spec = ProjectSpec(**spec_raw) if isinstance(spec_raw, dict) else spec_raw
                    use_mock = state.get("use_mock", False)
                    token = state.get("token")
                    download_fn = create_mock_download_fn() if use_mock else _make_download_fn(token)
                    lang = (state.get("lang") or "vi").strip().lower()
                    files_list = [_to_file_list(f) for f in release_files]
                    project_eval = validate_project(
                        spec=spec,
                        release_files_list=files_list,
                        release_classified_list=release_classified,
                        download_fn=download_fn,
                        lang=lang,
                    )
                    logger.info("[WORKFLOW] aggregate_result: ran validate_project fallback, releases=%d", len(project_eval.get("releases", [])))
                except Exception as fallback_err:
                    logger.warning("[WORKFLOW] aggregate_result fallback validate_project failed: %s", fallback_err)
            if not project_eval:
                return _make_fallback_report(state, "No project evaluation")

        spec_raw = state.get("project_spec")
        spec = ProjectSpec(**spec_raw) if isinstance(spec_raw, dict) else spec_raw
        lang = (state.get("lang") or "vi").strip().lower()
        violations = state.get("violations") or []

        summary = project_eval.get("project_summary") or {}
        fail_count = summary.get("fail_count", 0)
        warning_count = summary.get("warning_count", 0)
        if fail_count > 0:
            overall = "FAIL"
        elif warning_count > 0:
            overall = "WARNING"
        else:
            overall = "PASS"

        releases = project_eval.get("releases") or []
        all_violations = [v.model_dump() if hasattr(v, "model_dump") else v for v in violations]

        enterprise_lines = [
            "==================================",
            "ĐÁNH GIÁ SẴN SÀNG PHÁT HÀNH" if lang == "vi" else "RELEASE READINESS ASSESSMENT",
            "==================================",
            "",
            f"{'Tên dự án' if lang == 'vi' else 'Project'}: {project_eval.get('project_name', '')}",
            f"{'Ngày đánh giá' if lang == 'vi' else 'Evaluation date'}: {project_eval.get('evaluation_date', '')}",
            "",
        ]
        for r in releases:
            enterprise_lines.append(format_release_output(r, lang))
            enterprise_lines.append("")
        enterprise_lines.append(format_project_summary(project_eval, lang))

        enterprise_report = "\n".join(enterprise_lines)

        # Derive category status for UI table: in-scope = PASS/FAIL, out-of-scope = N/A
        project_scope = get_project_scope(spec)
        cat_fail = {c: False for c in ("DD", "Source", "IT/ST", "User Guide", "Release Note", "Overview")}
        for v in all_violations:
            c = v.get("category") if isinstance(v, dict) else getattr(v, "category", None)
            if c and c in cat_fail:
                cat_fail[c] = True
        def _cat_status(scope_key: str, fail_key: str) -> str:
            if not project_scope.get(scope_key, False):
                return "N/A"
            return "FAIL" if cat_fail.get(fail_key) else "PASS"

        report_dict = {
            "overall_status": overall,
            "project_name": project_eval.get("project_name"),
            "evaluation_date": project_eval.get("evaluation_date"),
            "releases": releases,
            "project_summary": summary,
            "scope": project_eval.get("scope"),
            "violations": all_violations,
            "enterprise_report": enterprise_report,
            "release_info": [{"name": (r or {}).get("release_name"), "release_date": (r or {}).get("release_date")} for r in (releases or [])],
            "DD": _cat_status("DD", "DD"),
            "Source": _cat_status("Source", "Source"),
            "IT/ST": _cat_status("IT/ST", "IT/ST"),
            "User_Guide": _cat_status("User_Guide", "User Guide"),
            "Release_Note": _cat_status("Release_Note", "Release Note"),
            "Overview": _cat_status("Overview", "Overview"),
            "validation_summary": _validation_summary(releases, overall),
            "has_fail_or_warning": fail_count > 0 or warning_count > 0,
            "category_results": [],
            "grouped_violations": format_grouped_errors(all_violations, lang=lang, humanize=True, include_severity=True) if all_violations else [],
            "lang": lang,
        }

        logger.info("Aggregate result: overall=%s, releases=%d, pass=%d warn=%d fail=%d", overall, len(releases), summary.get("pass_count", 0), warning_count, fail_count)
        return {**state, "report": report_dict}
    except Exception as e:
        logger.exception("aggregate_result failed: %s", e)
        return _make_fallback_report(state, f"Aggregate error: {e}")


def decision_and_notify(state: WorkflowState) -> WorkflowState:
    """
    Email: Send ONLY ONE per validation run when user clicks "Send Release Alert".
    Release-based: do NOT auto-send; user explicitly triggers via UI.
    Legacy: auto-send violation email when violations exist.
    """
    if state.get("error"):
        return state
    report = state.get("report")
    spec = state.get("project_spec")
    if not report or not spec:
        return state

    # Release-based: no auto-send; user clicks "Send Release Alert" -> API uses format_email_summary
    if isinstance(report, dict) and report.get("releases"):
        return state

    # Legacy: auto-send violation email
    violations = state.get("violations") or []
    if not violations:
        return state

    settings = get_settings()
    to_emails = [settings.pm_email] if settings.pm_email else []
    if not to_emails:
        return state

    try:
        report_obj = PQAReport(**report) if isinstance(report, dict) else report
        send_violation_email(
            spec.get("project_name", "") if isinstance(spec, dict) else getattr(spec, "project_name", ""),
            [v if isinstance(v, Violation) else Violation(**v) for v in violations],
            report_obj,
            to_emails,
            cc_emails=[],
        )
    except Exception as e:
        logger.warning("Send violation email failed: %s", e)
    return state


def build_graph():
    """Build and compile the LangGraph workflow."""
    workflow = StateGraph(WorkflowState)

    workflow.add_node("receive_input", receive_input)
    workflow.add_node("parse_input_llm", parse_input_llm)
    workflow.add_node("check_completion", lambda s: s)  # Dummy node, will use conditional
    workflow.add_node("request_more_info", request_more_info_node)
    workflow.add_node("traverse_sharepoint", traverse_sharepoint)
    workflow.add_node("classify_files", classify_files_node)
    workflow.add_node("run_validations", run_validations)
    workflow.add_node("aggregate_result", aggregate_result)
    workflow.add_node("decision_and_notify", decision_and_notify)

    workflow.set_entry_point("receive_input")
    workflow.add_edge("receive_input", "parse_input_llm")
    
    # Conditional edge after parsing
    workflow.add_conditional_edges(
        "parse_input_llm",
        check_if_spec_complete,
        {
            "request_more_info": "request_more_info",
            "continue_processing": "traverse_sharepoint",
            "handle_error": "aggregate_result",
        }
    )
    
    # request_more_info ends workflow (user needs to provide more input)
    workflow.add_edge("request_more_info", END)

    def after_traverse_route(state: WorkflowState) -> str:
        if state.get("project_not_found"):
            return "request_more_info"
        return "classify_files"

    workflow.add_conditional_edges(
        "traverse_sharepoint",
        after_traverse_route,
        {"request_more_info": "request_more_info", "classify_files": "classify_files"},
    )
    workflow.add_edge("classify_files", "run_validations")
    workflow.add_edge("run_validations", "aggregate_result")
    workflow.add_edge("aggregate_result", "decision_and_notify")
    workflow.add_edge("decision_and_notify", END)

    return workflow.compile()


# Singleton compiled graph
_compiled = None


def get_workflow():
    global _compiled
    if _compiled is None:
        _compiled = build_graph()
    return _compiled


def _build_report_from_state(state: dict) -> Union[dict, PQAReport]:
    """
    Build report from state when result.get('report') is None.
    Prefer project_evaluation (release-based); fallback to validation_results (legacy).
    """
    if state.get("error"):
        return PQAReport(
            overall_status="FAIL",
            category_results=[],
            violations=[{"category": "System", "code": "ERROR", "message": str(state["error"]), "file_paths": []}],
            details=str(state["error"]),
        )

    # Release-based: project_evaluation has releases, project_summary
    project_eval = state.get("project_evaluation")
    if project_eval and project_eval.get("releases"):
        from agent.reporting.formatter import format_release_output, format_project_summary, format_grouped_errors

        summary = project_eval.get("project_summary") or {}
        fail_count = summary.get("fail_count", 0)
        warning_count = summary.get("warning_count", 0)
        overall = "FAIL" if fail_count > 0 else ("WARNING" if warning_count > 0 else "PASS")
        releases = project_eval.get("releases") or []
        lang = (state.get("lang") or "vi").strip().lower()
        violations = state.get("violations") or []
        all_violations = [v.model_dump() if hasattr(v, "model_dump") else v for v in violations]

        enterprise_lines = [
            "==================================",
            "ĐÁNH GIÁ SẴN SÀNG PHÁT HÀNH" if lang == "vi" else "RELEASE READINESS ASSESSMENT",
            "==================================",
            "",
            f"{'Tên dự án' if lang == 'vi' else 'Project'}: {project_eval.get('project_name', '')}",
            f"{'Ngày đánh giá' if lang == 'vi' else 'Evaluation date'}: {project_eval.get('evaluation_date', '')}",
            "",
        ]
        for r in releases:
            enterprise_lines.append(format_release_output(r, lang))
            enterprise_lines.append("")
        enterprise_lines.append(format_project_summary(project_eval, lang))

        spec_raw = state.get("project_spec")
        spec_fallback = ProjectSpec(**spec_raw) if isinstance(spec_raw, dict) else None
        project_scope = get_project_scope(spec_fallback) if spec_fallback else {k: True for k in ("DD", "Source", "IT/ST", "User_Guide", "Release_Note", "Overview")}
        cat_fail = {c: False for c in ("DD", "Source", "IT/ST", "User Guide", "Release Note", "Overview")}
        for v in all_violations:
            c = v.get("category") if isinstance(v, dict) else getattr(v, "category", None)
            if c and c in cat_fail:
                cat_fail[c] = True

        def _cat_status(scope_key: str, fail_key: str) -> str:
            if not project_scope.get(scope_key, False):
                return "N/A"
            return "FAIL" if cat_fail.get(fail_key) else "PASS"

        return {
            "overall_status": overall,
            "project_name": project_eval.get("project_name"),
            "evaluation_date": project_eval.get("evaluation_date"),
            "releases": releases,
            "project_summary": summary,
            "violations": all_violations,
            "enterprise_report": "\n".join(enterprise_lines),
            "release_info": [{"name": (r or {}).get("release_name"), "release_date": (r or {}).get("release_date")} for r in (releases or [])],
            "DD": _cat_status("DD", "DD"),
            "Source": _cat_status("Source", "Source"),
            "IT/ST": _cat_status("IT/ST", "IT/ST"),
            "User_Guide": _cat_status("User_Guide", "User Guide"),
            "Release_Note": _cat_status("Release_Note", "Release Note"),
            "Overview": _cat_status("Overview", "Overview"),
            "validation_summary": _validation_summary(releases, overall),
            "has_fail_or_warning": fail_count > 0 or warning_count > 0,
            "grouped_violations": format_grouped_errors(all_violations, lang=lang, humanize=True, include_severity=True) if all_violations else [],
            "lang": lang,
        }
    # Legacy: validation_results
    results = state.get("validation_results") or []
    violations = state.get("violations") or []

    norm_results: List[ValidationResult] = []
    for r in results:
        try:
            norm_results.append(_normalize_validation_result(r))
        except Exception as e:
            logger.warning("Skip invalid result in fallback: %s", e)
            continue

    by_cat: Dict[Category, ValidationResult] = {}
    for r in norm_results:
        if r.category not in by_cat or not r.passed:
            by_cat[r.category] = r

    category_results = [
        CategoryStatus(
            category=cat.value,
            status=by_cat[cat].status if cat in by_cat else "N/A",
            violations=[v.model_dump() if hasattr(v, "model_dump") else v for v in (by_cat[cat].violations if cat in by_cat else [])],
        )
        for cat in (Category.OVERVIEW, Category.DD, Category.SOURCE, Category.IT_ST, Category.USER_GUIDE, Category.RELEASE_NOTE)
    ]
    overall = "PASS" if not violations else "FAIL"
    return PQAReport(
        overall_status=overall,
        category_results=category_results,
        violations=[v.model_dump() if hasattr(v, "model_dump") else v for v in violations],
    )


def _merge_input_for_parse(
    input_text: str,
    previous_input: Optional[str] = None,
    partial_spec: Optional[dict] = None,
) -> str:
    """
    Merge input_text với previous_input hoặc partial_spec để parser có đủ ngữ cảnh.
    - Nếu có previous_input: ưu tiên (giữ Release 1 – DD). Chỉ merge khi input_text
      không chứa đủ ngữ cảnh (user chỉ gửi phần bổ sung).
    - Nếu không có previous_input: dùng partial_spec.
    """
    new = (input_text or "").strip()
    prev = (previous_input or "").strip()
    if prev and new:
        has_context = (
            "tên dự án" in new.lower() or "mốc release" in new.lower()
            or re.search(r"release\s*\d+", new, re.IGNORECASE)
        )
        if has_context:
            return new
        return prev + "\n\n" + new
    if prev:
        return prev
    return _merge_partial_spec_with_input(partial_spec or {}, new) or new


def _merge_partial_spec_with_input(partial_spec: dict, input_text: str) -> str:
    """
    Merge partial_spec (từ REQUEST_MORE_INFO) với input mới để parser có đủ ngữ cảnh.
    Cho phép nhập dần: lần sau chỉ cần bổ sung thông tin thiếu.
    """
    if not partial_spec:
        return (input_text or "").strip()
    lines = []
    pn = partial_spec.get("project_name") or ""
    if pn and str(pn).lower() != "unknown":
        lines.append(f"Tên dự án: {pn}")
    tr = partial_spec.get("time_range")
    if tr:
        lines.append(f"Thời gian thực hiện: {tr}")
    sc = partial_spec.get("scope")
    if sc:
        lines.append(f"Scope: {sc}")
    releases = partial_spec.get("releases") or []
    if releases:
        lines.append("MỐC RELEASE")
        for r in releases:
            if isinstance(r, dict):
                name = r.get("name") or ""
                rd = r.get("release_date")
                dels = r.get("deliverables") or []
                if name:
                    lines.append(f"🔹 {name}")
                if rd:
                    lines.append(f"Ngày release: {rd}")
                if dels:
                    lines.append("Sản phẩm bàn giao: " + ", ".join(str(x) for x in dels))
                lines.append("")
            else:
                lines.append(str(r))
    base = "\n".join(lines).strip()
    new = (input_text or "").strip()
    if not new:
        return base
    return f"{base}\n\n{new}" if base else new


def run_pqa_check(
    input_text: str,
    lang: str = "vi",
    partial_spec: Optional[dict] = None,
    previous_input: Optional[str] = None,
) -> Union[dict, "PQAReport"]:  # type: ignore
    """
    High-level: run full PQA check and return report.
    lang: vi | en for display strings.
    partial_spec: optional dict from previous REQUEST_MORE_INFO - merge với input để nhập dần.
    previous_input: input gốc từ lần trước (input_used) - ưu tiên merge để giữ Release 1 – DD, v.v.
    Returns:
    - dict with REQUEST_MORE_INFO if input is incomplete (ask user for more)
    - PQAReport on success or processing error
    """
    w = get_workflow()
    lang = (lang or "vi").strip().lower()
    if lang not in ("vi", "en"):
        lang = "vi"
    merged_input = _merge_input_for_parse(
        input_text or "",
        previous_input=previous_input,
        partial_spec=partial_spec,
    )
    if not merged_input.strip():
        merged_input = (input_text or "").strip()
    initial: WorkflowState = {"input_text": merged_input, "lang": lang}
    try:
        result = w.invoke(initial)
    except Exception as e:
        logger.exception("Workflow failed")
        return PQAReport(
            overall_status="FAIL",
            category_results=[],
            violations=[{"category": "System", "code": "ERROR", "message": str(e), "file_paths": []}],
            details=str(e),
        )


    # Check if user needs to provide more information
    if result.get("more_info_request"):
        logger.info("[WORKFLOW] Returning REQUEST_MORE_INFO to caller")
        req = result.get("more_info_request")
        req_dict = req if isinstance(req, dict) else (req.model_dump() if hasattr(req, "model_dump") else {})
        req_dict["input_used"] = result.get("input_text", "")
        return req_dict
    
    if result.get("error"):
        return PQAReport(
            overall_status="FAIL",
            category_results=[],
            violations=[{"category": "System", "code": "ERROR", "message": str(result["error"]), "file_paths": []}],
            details=str(result["error"]),
        )
    
    report = result.get("report")
    if report is not None:
        if isinstance(report, dict) and "releases" in report:
            return report
        if isinstance(report, dict):
            try:
                return PQAReport(**report)
            except Exception:
                return report
        return report

    # Fallback: build from project_evaluation (release-based) or validation_results (legacy)
    try:
        return _build_report_from_state(result)
    except Exception as e:
        logger.exception("Fallback build report failed: %s", e)
        return PQAReport(
            overall_status="FAIL",
            category_results=[],
            violations=[{"category": "System", "code": "ERROR", "message": str(e), "file_paths": []}],
            details=str(e),
        )


def _serialize_state(obj: Any) -> Any:
    """Recursively convert pydantic models / custom objects to serializable dicts/lists."""
    # Pydantic v2 uses model_dump
    if hasattr(obj, "model_dump") and callable(getattr(obj, "model_dump")):
        try:
            return obj.model_dump()
        except Exception:
            pass
    # Dataclasses or objects implementing to_dict
    if hasattr(obj, "to_api_dict") and callable(getattr(obj, "to_api_dict")):
        try:
            return obj.to_api_dict()
        except Exception:
            pass
    if isinstance(obj, dict):
        return {k: _serialize_state(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_serialize_state(i) for i in obj]
    return obj


def run_pqa_check_state(input_text: str) -> dict:
    """Run workflow and return the full internal state (serialized) for debugging.

    Returns a dict with keys that represent workflow state (e.g. project_spec, release_files,
    validation_results, violations, report, error).
    """
    w = get_workflow()
    initial: WorkflowState = {"input_text": input_text}
    try:
        result = w.invoke(initial)
    except Exception as e:
        logger.exception("Workflow failed (state)")
        return {"error": str(e)}

    # Serialize returned state so it's JSON-friendly
    try:
        return _serialize_state(result)
    except Exception as e:
        logger.exception("Serialize state failed: %s", e)
        return {"error": f"Serialize failed: {e}"}
