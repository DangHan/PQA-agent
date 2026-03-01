"""
Release Note validation: file exists and lists all expected deliverables.
"""
from pathlib import Path
from typing import List, Set

from agent.sharepoint.models import FileMetadata
from agent.validation.common import Category, ProjectSpec, ReleaseSpec, ValidationResult, Violation


def _normalize_deliverable_name(s: str) -> str:
    s = (s or "").strip().lower()
    # Map common variants to canonical
    if "detail design" in s or "dd" == s:
        return "detail design"
    if "source code" in s or "source code" in s:
        return "source code"
    if "it report" in s:
        return "it report"
    if "st report" in s:
        return "st report"
    if "test evidence" in s:
        return "test evidence"
    if "user guide" in s or "huong dan" in s or "tài liệu hướng dẫn" in s:
        return "user guide"
    return s


def _extract_deliverables_from_text(text: str) -> Set[str]:
    """Heuristic: look for common deliverable phrases in release note text."""
    text = (text or "").lower()
    found: Set[str] = set()
    phrases = [
        "detail design", "dd", "source code", "it report", "st report",
        "test evidence", "user guide", "tài liệu hướng dẫn", "release note",
        "db design", "api design",
    ]
    for p in phrases:
        if p in text:
            if p in ("dd", "detail design"):
                found.add("detail design")
            elif p in ("it report",):
                found.add("it report")
            elif p in ("st report",):
                found.add("st report")
            elif p in ("test evidence",):
                found.add("test evidence")
            elif p in ("user guide", "tài liệu hướng dẫn"):
                found.add("user guide")
            elif p in ("source code",):
                found.add("source code")
            elif p in ("db design",):
                found.add("db design")
            elif p in ("api design",):
                found.add("api design")
    return found


def validate_release_note(
    files: List[FileMetadata],
    project_spec: ProjectSpec,
    release_index: int,
    release_spec: ReleaseSpec,
    read_file_content_fn=None,
) -> ValidationResult:
    """
    Check: Release Note file exists; its content lists all deliverables for this release.
    read_file_content_fn: optional (FileMetadata) -> str to get file text (e.g. from .docx or .txt).
    """
    violations: List[Violation] = []
    rn_files = [
        f for f in files
        if "release note" in f.name.lower() or "release_note" in f.name.lower()
    ]

    if not rn_files:
        violations.append(
            Violation(
                category=Category.RELEASE_NOTE,
                code="MISSING_FILE",
                message="Release Note file missing",
                file_paths=[],
            )
        )
        return ValidationResult(category=Category.RELEASE_NOTE, passed=False, violations=violations)

    expected = set()
    for d in release_spec.deliverables:
        expected.add(_normalize_deliverable_name(d))
    # Ensure we have at least the key names
    if "detail design (dd)" in [d.lower() for d in release_spec.deliverables]:
        expected.add("detail design")
    if "source code" in [d.lower() for d in release_spec.deliverables]:
        expected.add("source code")

    if not read_file_content_fn:
        # Cannot verify content; pass if file exists
        return ValidationResult(category=Category.RELEASE_NOTE, passed=True, violations=[])

    for rn in rn_files:
        try:
            content = read_file_content_fn(rn)
            found = _extract_deliverables_from_text(content)
            missing = expected - found
            if missing:
                violations.append(
                    Violation(
                        category=Category.RELEASE_NOTE,
                        code="MISSING_IN_RELEASE_NOTE",
                        message=f"Release Note does not list: {', '.join(sorted(missing))}",
                        file_paths=[rn.path],
                        details=f"Expected: {expected}, found in text: {found}",
                    )
                )
        except Exception as e:
            violations.append(
                Violation(
                    category=Category.RELEASE_NOTE,
                    code="READ_ERROR",
                    message=str(e),
                    file_paths=[rn.path],
                )
            )

    return ValidationResult(
        category=Category.RELEASE_NOTE,
        passed=len(violations) == 0,
        violations=violations,
    )
