"""
IT / ST validation: IT report, ST report, Test evidence; naming; Record of Change; A1; all test Pass.
"""
from pathlib import Path
from typing import List

from agent.parsing.excel_reader import (
    check_all_pass_no_fail_not_tested,
    content_starts_at_a1,
    has_record_of_change_and_content,
)
from agent.sharepoint.models import FileMetadata
from agent.validation.common import Category, ValidationResult, Violation


def _matches_it_report(name: str) -> bool:
    n = name.lower()
    return "it" in n and ("report" in n or "bao cao" in n)


def _matches_st_report(name: str) -> bool:
    n = name.lower()
    return "st report" in n or "st_report" in n or "system test" in n or "bao cao st" in n


def _matches_test_evidence(name: str) -> bool:
    n = name.lower()
    return "test evidence" in n or "evidence" in n and "test" in n


def validate_it_st(
    files: List[FileMetadata],
    project_code: str,
    naming_pattern_ok_fn=None,
    download_fn=None,
    expected_types: dict | None = None,
) -> ValidationResult:
    """
    Check: IT report, ST report, Test evidence present (based on expected_types); naming; Record of Change; A1; all Pass.
    expected_types: dict with keys it_report, st_report, test_evidence. If None, require all.
    naming_pattern_ok_fn: optional (filename) -> bool. If None, skip strict naming.
    download_fn: optional (FileMetadata) -> Path for Excel checks.
    """
    exp = expected_types or {"it_report": True, "st_report": True, "test_evidence": True}
    if not exp.get("it_report") and not exp.get("st_report") and not exp.get("test_evidence"):
        return ValidationResult(category=Category.IT_ST, passed=True, violations=[])

    violations: List[Violation] = []
    excel_extensions = {".xlsx", ".xls"}

    it_files = [f for f in files if _matches_it_report(f.name)]
    st_files = [f for f in files if _matches_st_report(f.name)]
    evidence_files = [f for f in files if _matches_test_evidence(f.name)]

    if exp.get("it_report") and not it_files:
        violations.append(
            Violation(category=Category.IT_ST, code="MISSING_IT_REPORT", message="IT report missing", file_paths=[])
        )
    if exp.get("st_report") and not st_files:
        violations.append(
            Violation(category=Category.IT_ST, code="MISSING_ST_REPORT", message="ST report missing", file_paths=[])
        )
    if exp.get("test_evidence") and not evidence_files:
        violations.append(
            Violation(category=Category.IT_ST, code="MISSING_TEST_EVIDENCE", message="Test evidence missing", file_paths=[])
        )

    all_reports = it_files + st_files + evidence_files
    for f in all_reports:
        if naming_pattern_ok_fn and not naming_pattern_ok_fn(f.name):
            violations.append(
                Violation(
                    category=Category.IT_ST,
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
                            category=Category.IT_ST,
                            code="NO_RECORD_OF_CHANGE",
                            message=err or "Record of Change missing or empty",
                            file_paths=[f.path],
                        )
                    )
                ok_a1, _ = content_starts_at_a1(local)
                if not ok_a1:
                    violations.append(
                        Violation(
                            category=Category.IT_ST,
                            code="CONTENT_NOT_A1",
                            message="Content does not start at A1",
                            file_paths=[f.path],
                        )
                    )
                passed_tc, err_tc = check_all_pass_no_fail_not_tested(local)
                if not passed_tc:
                    violations.append(
                        Violation(
                            category=Category.IT_ST,
                            code="TEST_CASE_FAIL_OR_NOT_TESTED",
                            message=err_tc or "All test cases must be Pass; no Fail or Not Tested",
                            file_paths=[f.path],
                        )
                    )
            except Exception as e:
                violations.append(
                    Violation(
                        category=Category.IT_ST,
                        code="EXCEL_CHECK_ERROR",
                        message=str(e),
                        file_paths=[f.path],
                    )
                )

    return ValidationResult(
        category=Category.IT_ST,
        passed=len(violations) == 0,
        violations=violations,
    )
