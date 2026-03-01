"""
Source Code validation: zip exists and is password-protected.
"""
from pathlib import Path
from typing import List

from agent.parsing.zip_checker import is_zip_password_protected
from agent.sharepoint.models import FileMetadata
from agent.validation.common import Category, ValidationResult, Violation


def validate_source(
    files: List[FileMetadata],
    download_fn=None,
) -> ValidationResult:
    """
    Check: at least one zip file; zip is password-protected.
    download_fn: optional (FileMetadata) -> Path for local path.
    """
    violations: List[Violation] = []
    zips = [f for f in files if Path(f.name).suffix.lower() == ".zip"]

    if not zips:
        violations.append(
            Violation(
                category=Category.SOURCE,
                code="MISSING_FILE",
                message="No source code zip file found",
                file_paths=[],
            )
        )
        return ValidationResult(category=Category.SOURCE, passed=False, violations=violations)

    for z in zips:
        if not download_fn:
            continue
        try:
            local = download_fn(z)
            if not is_zip_password_protected(local):
                violations.append(
                    Violation(
                        category=Category.SOURCE,
                        code="ZIP_NOT_PASSWORD_PROTECTED",
                        message="Source zip must be password-protected",
                        file_paths=[z.path],
                    )
                )
        except Exception as e:
            violations.append(
                Violation(
                    category=Category.SOURCE,
                    code="ZIP_CHECK_ERROR",
                    message=str(e),
                    file_paths=[z.path],
                )
            )

    return ValidationResult(
        category=Category.SOURCE,
        passed=len(violations) == 0,
        violations=violations,
    )
