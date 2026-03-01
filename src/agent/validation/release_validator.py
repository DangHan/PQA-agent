"""
Release-based validation: validate each release independently.
validate_release(release) -> ReleaseEvaluation
validate_project(project) -> ProjectEvaluationResult
"""
from datetime import datetime
from typing import Any, Dict, List, Optional

from agent.validation.common import (
    Category,
    ProjectSpec,
    ReleaseSpec,
    Violation,
    VIOLATION_SEVERITY,
    get_expected_deliverables,
)
from agent.sharepoint.models import FileMetadata


def _status_from_severities(severities: set) -> str:
    """Critical→FAIL, Major only→WARNING, Minor only→PASS."""
    if "Critical" in severities:
        return "FAIL"
    if "Major" in severities:
        return "WARNING"
    if severities:
        return "PASS"  # Minor only
    return "PASS"


def _violation_to_failed_item(v: Violation, lang: str = "vi") -> Dict[str, Any]:
    """Convert Violation to failed_items format: category, severity, description."""
    from agent.i18n import t

    vd = v.model_dump() if hasattr(v, "model_dump") else (v if isinstance(v, dict) else {})
    code = vd.get("code", "")
    msg_key = f"error_{code}" if code else "error_ERROR"
    desc = t(msg_key, lang) if t(msg_key, lang) != msg_key else vd.get("message", "")
    sev = VIOLATION_SEVERITY.get(code, "Major")
    return {
        "category": vd.get("category", ""),
        "severity": sev,
        "description": desc,
    }


def validate_release(
    release: ReleaseSpec,
    release_index: int,
    release_files: List[FileMetadata],
    release_classified: Dict[str, List[Any]],
    project_name: str,
    download_fn,
    project_spec: Optional[ProjectSpec] = None,
    lang: str = "vi",
) -> Dict[str, Any]:
    """
    Validate a single release independently.
    Returns: release_name, release_date, total_checks, failed_checks, health_score, status, failed_items
    """
    from agent.validation.dd import validate_dd
    from agent.validation.source import validate_source
    from agent.validation.it_st import validate_it_st
    from agent.validation.user_guide import validate_user_guide
    from agent.validation.release_note import validate_release_note
    from agent.validation.overview import validate_commit_time

    def _to_file_list(x: List[Any]) -> List[FileMetadata]:
        out: List[FileMetadata] = []
        for item in x:
            if isinstance(item, FileMetadata):
                out.append(item)
            elif isinstance(item, dict):
                dt = item.get("last_modified_datetime")
                if isinstance(dt, str):
                    try:
                        dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
                    except Exception:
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

    exp = get_expected_deliverables(release)
    classified = release_classified or {}
    dd_files = _to_file_list(classified.get("DD", []))
    source_files = _to_file_list(classified.get("Source", []))
    it_st_files = _to_file_list(classified.get("IT/ST", []))
    ug_files = _to_file_list(classified.get("User Guide", []))
    rn_files = _to_file_list(classified.get("Release Note", []))

    results = []
    violations: List[Violation] = []

    r_overview = validate_commit_time(release, release_files)
    results.append(r_overview)
    violations.extend(r_overview.violations)

    if exp.get("dd") or exp.get("db_design") or exp.get("api_design"):
        r_dd = validate_dd(release, dd_files, project_name, download_fn=download_fn, expected_dd_types=exp)
        results.append(r_dd)
        violations.extend(r_dd.violations)

    if exp.get("source"):
        r_source = validate_source(source_files, download_fn=download_fn)
        results.append(r_source)
        violations.extend(r_source.violations)

    if exp.get("it_report") or exp.get("st_report") or exp.get("test_evidence"):
        r_it_st = validate_it_st(it_st_files, project_name, download_fn=download_fn, expected_types=exp)
        results.append(r_it_st)
        violations.extend(r_it_st.violations)

    if exp.get("user_guide"):
        r_ug = validate_user_guide(ug_files, download_fn=download_fn)
        results.append(r_ug)
        violations.extend(r_ug.violations)

    if exp.get("release_note"):
        r_rn = validate_release_note(rn_files, project_spec=project_spec or ProjectSpec(project_name=project_name, releases=[release]), release_index=release_index, release_spec=release, read_file_content_fn=None)
        results.append(r_rn)
        violations.extend(r_rn.violations)

    total_checks = len([r for r in results if r.category != Category.OVERVIEW or r.violations])
    if total_checks == 0:
        total_checks = len(results)
    failed_checks = len([r for r in results if not r.passed])
    health_score = int((len([r for r in results if r.passed]) / len(results) * 100)) if results else 100

    severities = {VIOLATION_SEVERITY.get(v.model_dump().get("code", ""), "Major") for v in violations}
    status = _status_from_severities(severities) if violations else "PASS"

    failed_items = [_violation_to_failed_item(v, lang) for v in violations]

    return {
        "release_name": release.name,
        "release_date": str(release.release_date),
        "total_checks": total_checks,
        "failed_checks": failed_checks,
        "health_score": health_score,
        "status": status,
        "failed_items": failed_items,
        "violations": [v.model_dump() if hasattr(v, "model_dump") else v for v in violations],
    }


def validate_project(
    spec: ProjectSpec,
    release_files_list: List[List[FileMetadata]],
    release_classified_list: List[Dict[str, List[Any]]],
    download_fn,
    lang: str = "vi",
) -> Dict[str, Any]:
    """
    Validate all releases and return project-level result.
    """
    evaluation_date = datetime.now().strftime("%d/%m/%Y %H:%M")
    releases: List[Dict[str, Any]] = []

    for i in range(min(len(spec.releases), len(release_files_list), len(release_classified_list))):
        rel = spec.releases[i]
        files = release_files_list[i] or []
        classified = release_classified_list[i] if i < len(release_classified_list) else {}
        classified = classified or {}
        rel_result = validate_release(
            release=rel,
            release_index=i,
            release_files=files,
            release_classified=classified,
            project_name=spec.project_name,
            download_fn=download_fn,
            project_spec=spec,
            lang=lang,
        )
        releases.append(rel_result)

    pass_count = sum(1 for r in releases if r["status"] == "PASS")
    warning_count = sum(1 for r in releases if r["status"] == "WARNING")
    fail_count = sum(1 for r in releases if r["status"] == "FAIL")

    return {
        "project_name": spec.project_name,
        "evaluation_date": evaluation_date,
        "releases": releases,
        "project_summary": {
            "total_releases": len(releases),
            "pass_count": pass_count,
            "warning_count": warning_count,
            "fail_count": fail_count,
        },
        "scope": spec.scope,
    }
