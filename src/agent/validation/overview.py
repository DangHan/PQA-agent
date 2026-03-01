"""
Overview check: products must be committed at least 1 day before release date.
"""
from agent.sharepoint.models import FileMetadata
from agent.validation.common import Category, ReleaseSpec, ValidationResult, Violation


def validate_commit_time(
    release_spec: ReleaseSpec,
    files: list[FileMetadata],
) -> ValidationResult:
    """
    Check that every file has last_modified_datetime >= release_date - 1 day.
    Nếu release có sản phẩm bàn giao nhưng không có file nào -> FAIL (thiếu deliverables).
    """
    violations: list[Violation] = []
    release_date = release_spec.release_date

    # Release có deliverables nhưng không có file -> không đạt
    if (release_spec.deliverables or []) and not files:
        violations.append(
            Violation(
                category=Category.OVERVIEW,
                code="NO_DELIVERABLES",
                message="No deliverables found for release",
                file_paths=[],
                details="Release has expected deliverables but no files in folder",
            )
        )
        return ValidationResult(category=Category.OVERVIEW, passed=False, violations=violations)

    for f in files:
        if f.last_modified_datetime is None:
            violations.append(
                Violation(
                    category=Category.OVERVIEW,
                    code="COMMIT_LATE",
                    message=f"Unknown last modified time for file",
                    file_paths=[f.path],
                    details="lastModifiedDateTime not available",
                )
            )
            continue
        # Compare as date only: file must be modified before release day (i.e. at least 1 day earlier)
        file_dt = f.last_modified_datetime
        if file_dt.tzinfo:
            import datetime as dt
            file_dt = file_dt.replace(tzinfo=None)  # naive for date comparison
        if file_dt.date() >= release_date:
            violations.append(
                Violation(
                    category=Category.OVERVIEW,
                    code="COMMIT_LATE",
                    message=f"File committed on or after release date {release_date}",
                    file_paths=[f.path],
                    details=f"lastModified: {f.last_modified_datetime}, release: {release_date}",
                )
            )

    return ValidationResult(
        category=Category.OVERVIEW,
        passed=len(violations) == 0,
        violations=violations,
    )
