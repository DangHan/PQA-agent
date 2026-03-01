"""
Detail Design (DD) validation: required files, naming, Record of Change, A1.
"""
import re
from pathlib import Path
from typing import List

from agent.parsing.excel_reader import (
    content_starts_at_a1,
    has_record_of_change_and_content,
)
from agent.sharepoint.models import FileMetadata
from agent.validation.common import Category, ReleaseSpec, ValidationResult, Violation

# Expected file type keywords for DD (quy ước: {project}_DetailDesign/DBDesign/APIDesign_{version}.xlsx)
DD_KEYWORDS = ["dd", "detail design", "detaildesign", "design"]
DB_DESIGN_KEYWORDS = ["db design", "dbdesign", "database design"]
API_DESIGN_KEYWORDS = ["api design", "apidesign"]


def _matches_naming_pattern(name: str, project_code: str) -> bool:
    # {PROJECT}_{Feature}_{Version}.ext (vd: DEMOPROJECT_DetailDesign_v1.0.xlsx)
    code = (project_code or "").strip()
    if not code:
        return True
    pattern = re.compile(rf"^{re.escape(code)}_.+_.+", re.IGNORECASE)
    return bool(pattern.match(name))


def _classify_dd_file(name: str) -> str | None:
    n = name.lower()
    if any(k in n for k in DD_KEYWORDS) and "design" in n and "db" not in n and "api" not in n:
        return "DD"
    if any(k in n for k in DB_DESIGN_KEYWORDS):
        return "DB Design"
    if any(k in n for k in API_DESIGN_KEYWORDS):
        return "API Design"
    return None


def validate_dd(
    release_spec: ReleaseSpec,
    files: List[FileMetadata],
    project_code: str,
    download_fn=None,
    expected_dd_types: dict | None = None,
) -> ValidationResult:
    """
    Check: required DD/DB Design/API Design files based on expected_dd_types; naming; Record of Change; A1.
    expected_dd_types: dict with keys dd, db_design, api_design. If None, infer from release_spec.
    download_fn: optional callable (file_metadata) -> Path to get local path for Excel checks.
    """
    from agent.validation.common import get_expected_deliverables

    exp = expected_dd_types or get_expected_deliverables(release_spec)
    if not exp.get("dd") and not exp.get("db_design") and not exp.get("api_design"):
        return ValidationResult(category=Category.DD, passed=True, violations=[])

    violations: List[Violation] = []
    excel_extensions = {".xlsx", ".xls"}
    dd_files = [f for f in files if _classify_dd_file(f.name) is not None]

    found_types = set()
    for f in dd_files:
        t = _classify_dd_file(f.name)
        if t:
            found_types.add(t)
        if not _matches_naming_pattern(f.name, project_code):
            violations.append(
                Violation(
                    category=Category.DD,
                    code="BAD_NAMING",
                    message=f"File name does not match pattern {{PROJECT}}_{{Feature}}_{{Version}}",
                    file_paths=[f.path],
                )
            )

    if exp.get("dd") and "DD" not in found_types:
        violations.append(
            Violation(category=Category.DD, code="MISSING_FILE", message="Missing DD file", file_paths=[])
        )
    if exp.get("db_design") and "DB Design" not in found_types:
        violations.append(
            Violation(category=Category.DD, code="MISSING_FILE", message="Missing DB Design file", file_paths=[])
        )
    if exp.get("api_design") and "API Design" not in found_types:
        violations.append(
            Violation(category=Category.DD, code="MISSING_FILE", message="Missing API Design file", file_paths=[])
        )

    for f in dd_files:
        if Path(f.name).suffix.lower() in excel_extensions and download_fn:
            try:
                local = download_fn(f)
                ok, err = has_record_of_change_and_content(local)
                if not ok:
                    violations.append(
                        Violation(
                            category=Category.DD,
                            code="NO_RECORD_OF_CHANGE",
                            message=err or "Record of Change missing or empty",
                            file_paths=[f.path],
                        )
                    )
                ok_a1, err_a1 = content_starts_at_a1(local)
                if not ok_a1:
                    violations.append(
                        Violation(
                            category=Category.DD,
                            code="CONTENT_NOT_A1",
                            message=err_a1 or "Content does not start at A1",
                            file_paths=[f.path],
                        )
                    )
            except Exception as e:
                violations.append(
                    Violation(
                        category=Category.DD,
                        code="EXCEL_CHECK_ERROR",
                        message=str(e),
                        file_paths=[f.path],
                    )
                )

    return ValidationResult(
        category=Category.DD,
        passed=len(violations) == 0,
        violations=violations,
    )
