"""
Shared data models for validation: ProjectSpec, Category, Violation, ValidationResult.
Display strings are in agent.i18n - no hardcoded UI text in validation logic.
"""
from datetime import date
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class DeliverableType(str, Enum):
    DD = "DD"
    DB_DESIGN = "DB Design"
    API_DESIGN = "API Design"
    SOURCE_CODE = "Source code"
    IT_REPORT = "IT report"
    ST_REPORT = "ST report"
    TEST_EVIDENCE = "Test evidence"
    USER_GUIDE = "User guide"
    RELEASE_NOTE = "Release Note"
    DETAIL_DESIGN = "Detail Design (DD)"


class Category(str, Enum):
    DD = "DD"
    SOURCE = "Source"
    IT_ST = "IT/ST"
    USER_GUIDE = "User Guide"
    RELEASE_NOTE = "Release Note"
    OVERVIEW = "Overview"


class ReleaseSpec(BaseModel):
    name: str = Field(description="e.g. Release 1 – DD")
    release_date: date = Field(description="Ngày release")
    deliverables: List[str] = Field(
        default_factory=list,
        description="List of deliverable type names expected (e.g. Detail Design (DD), Source code)",
    )


class ProjectSpec(BaseModel):
    project_name: str = Field(description="Tên dự án / project code")
    time_range: Optional[str] = Field(default=None, description="Thời gian thực hiện")
    scope: Optional[str] = Field(default=None)
    releases: List[ReleaseSpec] = Field(default_factory=list)


# Severity classification: Critical / Major / Minor
# Critical → FAIL | Major (no Critical) → WARNING | Minor only → PASS
VIOLATION_SEVERITY: dict[str, str] = {
    "MISSING_FILE": "Critical",
    "MISSING_IT_REPORT": "Critical",
    "MISSING_ST_REPORT": "Critical",
    "MISSING_TEST_EVIDENCE": "Critical",
    "NO_DELIVERABLES": "Critical",
    "COMMIT_LATE": "Critical",
    "ZIP_NOT_PASSWORD_PROTECTED": "Critical",
    "TEST_CASE_FAIL_OR_NOT_TESTED": "Critical",
    "NO_RECORD_OF_CHANGE": "Major",
    "BAD_NAMING": "Major",
    "MISSING_IN_RELEASE_NOTE": "Major",
    "EXCEL_CHECK_ERROR": "Major",
    "ZIP_CHECK_ERROR": "Major",
    "CONTENT_NOT_A1": "Minor",
    "READ_ERROR": "Minor",
    "ERROR": "Minor",
}
VIOLATION_RECOMMENDED_ACTION: dict[str, str] = {
    "MISSING_FILE": "Upload the required file to the Deliverables folder.",
    "MISSING_IT_REPORT": "Upload IT report to the release folder.",
    "MISSING_ST_REPORT": "Upload ST report to the release folder.",
    "MISSING_TEST_EVIDENCE": "Upload Test evidence to the release folder.",
    "NO_DELIVERABLES": "Upload deliverables to the release folder.",
    "COMMIT_LATE": "Ensure files are committed before or on the release date.",
    "ZIP_NOT_PASSWORD_PROTECTED": "Protect the source code zip with a password.",
    "TEST_CASE_FAIL_OR_NOT_TESTED": "Fix failing tests or complete test execution.",
    "NO_RECORD_OF_CHANGE": "Add Record of Change sheet with version history.",
    "CONTENT_NOT_A1": "Ensure content starts at cell A1.",
    "BAD_NAMING": "Rename file to match project naming convention (PROJECT_Feature_Version).",
    "MISSING_IN_RELEASE_NOTE": "Update Release Note to list all deliverables.",
    "EXCEL_CHECK_ERROR": "Verify Excel file format and content.",
    "ZIP_CHECK_ERROR": "Verify zip file is accessible and valid.",
}


class Violation(BaseModel):
    category: Category
    code: str = Field(description="e.g. COMMIT_LATE, MISSING_FILE, BAD_NAMING")
    message: str = ""
    file_paths: List[str] = Field(default_factory=list)
    details: Optional[str] = None

    def to_enterprise_dict(self) -> dict:
        """Convert to enterprise report format with severity and recommended action."""
        d = self.model_dump()
        d["severity"] = VIOLATION_SEVERITY.get(self.code, "Major")
        d["recommended_action"] = VIOLATION_RECOMMENDED_ACTION.get(
            self.code, "Review and correct the issue."
        )
        return d


class ValidationResult(BaseModel):
    category: Category
    passed: bool
    violations: List[Violation] = Field(default_factory=list)

    @property
    def status(self) -> str:
        return "PASS" if self.passed else "FAIL"


class RequestMoreInfoResponse(BaseModel):
    """Response when input is incomplete - ask user for more information."""
    status: str = "REQUEST_MORE_INFO"
    missing_fields: List[str] = Field(
        default_factory=list,
        description="List of missing required fields"
    )
    prompt: str = Field(
        description="Friendly message asking user to provide missing information (Vietnamese)"
    )
    partial_spec: Optional[ProjectSpec] = Field(
        default=None,
        description="Partially parsed spec with available information"
    )


def get_project_scope(spec: "ProjectSpec") -> dict:
    """
    Compute which categories are in scope for the project (across all releases).
    Returns dict: DD, Source, IT/ST, User_Guide, Release_Note, Overview.
    True = in scope (at least one release has it in deliverables), False = N/A.
    """
    scope = {
        "DD": False,
        "Source": False,
        "IT/ST": False,
        "User_Guide": False,
        "Release_Note": False,
        "Overview": True,  # Always in scope (commit time check)
    }
    for rel in spec.releases or []:
        exp = get_expected_deliverables(rel)
        if exp.get("dd") or exp.get("db_design") or exp.get("api_design"):
            scope["DD"] = True
        if exp.get("source"):
            scope["Source"] = True
        if exp.get("it_report") or exp.get("st_report") or exp.get("test_evidence"):
            scope["IT/ST"] = True
        if exp.get("user_guide"):
            scope["User_Guide"] = True
        if exp.get("release_note"):
            scope["Release_Note"] = True
    return scope


def get_expected_deliverables(release_spec: ReleaseSpec) -> dict:
    """
    Parse release deliverables and return which types are expected.
    Used to scope validation: only validate what the user specified.
    """
    d = [str(x).lower().strip() for x in (release_spec.deliverables or [])]
    s = " ".join(d)
    return {
        "dd": "detail design" in s or ("dd" in s and "design" in s) or any("detail design" in x for x in d) or any("dd" in x and len(x) <= 4 for x in d),
        "db_design": "db design" in s or "database design" in s,
        "api_design": "api design" in s,
        "source": "source" in s and ("code" in s or "zip" in s),
        "it_report": "it" in s and "report" in s,
        "st_report": "st" in s and "report" in s,
        "test_evidence": "test" in s and "evidence" in s,
        "user_guide": "user guide" in s or "huong dan" in s or "hướng dẫn" in s or "tài liệu hướng dẫn" in s,
        "release_note": "release note" in s or "release_note" in s,
    }


def validate_project_spec(spec: ProjectSpec, lang: str = "vi") -> Optional[RequestMoreInfoResponse]:
    """
    Validate that ProjectSpec has all required fields.
    Returns RequestMoreInfoResponse if validation fails (asking for more info), None if OK.
    lang: language for display strings (vi|en).
    """
    from agent.i18n import t

    missing: List[str] = []

    if not spec.project_name or spec.project_name.strip().lower() == "unknown":
        missing.append(t("missing_project_name", lang))

    if not spec.releases:
        missing.append(t("missing_time_range", lang))
        missing.append(t("missing_releases", lang))
        missing.append(t("missing_release_date", lang))
        missing.append(t("missing_deliverables", lang))
        missing.append(t("missing_scope", lang))
    else:
        for i, rel in enumerate(spec.releases):
            if not rel.name or rel.name.strip().lower() == "unknown":
                missing.append(t("missing_release_name", lang, n=i + 1))
            if not rel.release_date:
                missing.append(t("missing_release_date_n", lang, n=i + 1))
            if not rel.deliverables:
                missing.append(t("missing_deliverables_n", lang, n=i + 1))

    if missing:
        prompt = _build_additional_info_prompt(missing, spec, lang)
        return RequestMoreInfoResponse(
            missing_fields=missing,
            prompt=prompt,
            partial_spec=spec
        )

    return None


def _build_additional_info_prompt(missing: List[str], spec: ProjectSpec, lang: str = "vi") -> str:
    """Build structured ADDITIONAL INFORMATION REQUIRED prompt using i18n."""
    from agent.i18n import t

    project_placeholder = spec.project_name if spec.project_name and spec.project_name.lower() != "unknown" else "[project code]"
    lines = [
        "==============================",
        t("additional_info_required", lang),
        "==============================",
        "",
        t("missing_fields_intro", lang),
        "",
    ]
    for m in missing:
        lines.append(f"  • {m}")
    lines.extend([
        "",
        "--- " + t("template_for_correction", lang) + " ---",
        t("copy_and_complete", lang),
        "",
        "Tên dự án: " + project_placeholder,
        "Thời gian thực hiện: [DD/MM/YYYY – DD/MM/YYYY]",
        "Scope: [DD, Coding, UT, IT, ST]",
        "MỐC RELEASE",
        "🔹 Release 1 – [tên release]",
        "Ngày release: [DD/MM/YYYY]",
        "Sản phẩm bàn giao: [Detail Design (DD), Source code, IT report, ST report, Test evidence, User guide, Release Note]",
        "🔹 Release 2 – [tên release] (if applicable)",
        "Ngày release: [DD/MM/YYYY]",
        "Sản phẩm bàn giao: [list]",
        "",
        "--- " + t("end_template", lang) + " ---",
    ])
    return "\n".join(lines)
