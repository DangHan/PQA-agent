"""
Output models for PQA report (mục 5.1).
Enterprise-structured report format.
Display strings from agent.i18n - no hardcoded UI text.
"""
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from agent.i18n import t

from agent.validation.common import Category, Violation


class CategoryStatus(BaseModel):
    category: str = Field(description="DD, Source, IT/ST, User Guide, Release Note, Overview")
    status: str = Field(description="PASS or FAIL")
    violations: List[Dict[str, Any]] = Field(default_factory=list)


class PQAReport(BaseModel):
    overall_status: str = Field(description="PASS or FAIL")
    category_results: List[CategoryStatus] = Field(default_factory=list)
    violations: List[Dict[str, Any]] = Field(default_factory=list)
    details: Optional[str] = None
    # Enterprise format fields
    project_name: Optional[str] = None
    release_info: Optional[List[Dict[str, Any]]] = None
    scope: Optional[str] = None
    validation_summary: Optional[Dict[str, Any]] = None
    validated_successfully: Optional[List[str]] = None
    ai_assessment: Optional[str] = None
    errors_by_section: Optional[List[Dict[str, Any]]] = None
    impact: Optional[str] = None

    def to_api_dict(self, lang: str = "vi") -> dict:
        base = {
            "overall_status": self.overall_status,
            "DD": next((c.status for c in self.category_results if c.category == "DD"), "N/A"),
            "Source": next((c.status for c in self.category_results if c.category == "Source"), "N/A"),
            "IT/ST": next((c.status for c in self.category_results if c.category == "IT/ST"), "N/A"),
            "User_Guide": next((c.status for c in self.category_results if c.category == "User Guide"), "N/A"),
            "Release_Note": next((c.status for c in self.category_results if c.category == "Release Note"), "N/A"),
            "Overview": next((c.status for c in self.category_results if c.category == "Overview"), "N/A"),
            "violations": self.violations,
            "category_results": [c.model_dump() for c in self.category_results],
        }
        if self.validation_summary:
            base["validation_summary"] = self.validation_summary
        if self.project_name:
            base["project_name"] = self.project_name
        if self.release_info:
            base["release_info"] = self.release_info
        if self.scope:
            base["scope"] = self.scope
        if self.validated_successfully:
            base["validated_successfully"] = self.validated_successfully
        if self.ai_assessment:
            base["ai_assessment"] = self.ai_assessment
        if self.errors_by_section:
            base["errors_by_section"] = self.errors_by_section
        if self.impact:
            base["impact"] = self.impact
        base["enterprise_report"] = self.to_enterprise_text(lang=lang)
        base["lang"] = lang
        # Add grouped violations for UI (human-readable, no raw codes)
        from agent.reporting.formatter import format_grouped_errors
        base["grouped_violations"] = format_grouped_errors(self.violations, lang=lang, humanize=True, include_severity=True)
        return base

    def to_enterprise_text(self, lang: str = "vi") -> str:
        """Generate structured enterprise report using formatter layer."""
        from agent.reporting.formatter import format_grouped_errors_text, format_summary

        vs = self.validation_summary
        if not vs and self.category_results:
            total = len([c for c in self.category_results if c.status != "N/A"])
            passed = len([c for c in self.category_results if c.status == "PASS"])
            vs = {
                "total_checks": total,
                "passed_checks": passed,
                "failed_checks": total - passed,
                "release_readiness_status": self.overall_status,
                "health_score": int((passed / total * 100)) if total else 0,
            }
        result = {
            "overall_status": self.overall_status,
            "validation_summary": vs or {},
            "violations": self.violations or [],
            "errors_by_section": self.errors_by_section,
        }
        summary = format_summary(result, lang)
        lines = [
            "==================================",
            t("report_title", lang),
            "==================================",
            "",
        ]
        if self.project_name:
            lines.append(f"{t('project_name', lang)}: {self.project_name}")
        if self.release_info:
            for r in self.release_info:
                r = r or {}
                lines.append(f"{t('release', lang)}: {r.get('name', '')} | {t('release_date', lang)}: {r.get('release_date', '')}")
        lines.append(f"{t('export_assessment_date', lang)}: {datetime.now().strftime('%d/%m/%Y %H:%M')}")
        if self.scope:
            lines.append(f"{t('scope', lang)}: {self.scope}")
        lines.append("")
        lines.append("--- " + summary["header"] + " ---")
        lines.append("")
        for ln in summary["summary_lines"]:
            lines.append(ln)
        lines.append("")
        lines.append(summary["conclusion"])
        lines.append("")
        if summary["overall"] != "PASS":
            grouped_text = format_grouped_errors_text(self.violations, lang)
            if grouped_text:
                lines.append(grouped_text)
                lines.append("")
        elif self.validated_successfully and lang == "vi":
            lines.append("--- " + t("section_criteria_verified", lang) + " ---")
            for s in self.validated_successfully:
                lines.append(f"  • {s}")
        return "\n".join(lines)
