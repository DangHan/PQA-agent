"""
User Guide validation: file exists, naming, Record of Change, A1.
"""
from pathlib import Path
from typing import List

from agent.parsing.excel_reader import content_starts_at_a1, has_record_of_change_and_content
from agent.sharepoint.models import FileMetadata
from agent.validation.common import Category, ValidationResult, Violation


def _is_user_guide_file(name: str) -> bool:
    n = name.lower()
    return (
        "user guide" in n
        or "userguide" in n
        or "huong dan" in n
        or "tài liệu hướng dẫn" in n
        or "tai lieu huong dan" in n
    )


def validate_user_guide(
    files: List[FileMetadata],
    naming_pattern_ok_fn=None,
    download_fn=None,
) -> ValidationResult:
    """
    Check: at least one user guide file; naming; Record of Change; content at A1.
    """
    violations: List[Violation] = []
    guides = [f for f in files if _is_user_guide_file(f.name)]

    if not guides:
        violations.append(
            Violation(
                category=Category.USER_GUIDE,
                code="MISSING_FILE",
                message="User guide / tài liệu hướng dẫn missing",
                file_paths=[],
            )
        )
        return ValidationResult(category=Category.USER_GUIDE, passed=False, violations=violations)

    excel_extensions = {".xlsx", ".xls"}
    for f in guides:
        if naming_pattern_ok_fn and not naming_pattern_ok_fn(f.name):
            violations.append(
                Violation(
                    category=Category.USER_GUIDE,
                    code="BAD_NAMING",
                    message="File name does not match standard",
                    file_paths=[f.path],
                )
            )
        if Path(f.name).suffix.lower() in excel_extensions and download_fn:
            try:
                local = download_fn(f)
                ok, err = has_record_of_change_and_content(local)
                if not ok:
                    violations.append(
                        Violation(
                            category=Category.USER_GUIDE,
                            code="NO_RECORD_OF_CHANGE",
                            message=err or "Record of Change missing or empty",
                            file_paths=[f.path],
                        )
                    )
                ok_a1, err_a1 = content_starts_at_a1(local)
                if not ok_a1:
                    violations.append(
                        Violation(
                            category=Category.USER_GUIDE,
                            code="CONTENT_NOT_A1",
                            message=err_a1 or "Content does not start at A1",
                            file_paths=[f.path],
                        )
                    )
            except Exception as e:
                violations.append(
                    Violation(
                        category=Category.USER_GUIDE,
                        code="EXCEL_CHECK_ERROR",
                        message=str(e),
                        file_paths=[f.path],
                    )
                )

    return ValidationResult(
        category=Category.USER_GUIDE,
        passed=len(violations) == 0,
        violations=violations,
    )
