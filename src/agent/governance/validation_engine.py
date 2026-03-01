"""
Validation engine - orchestrates PQA validation with audit logging.
Delegates to workflow, persists logs automatically.
"""
import logging
from typing import Any, Dict, Optional, Union

from agent.graph.workflow import run_pqa_check
from agent.governance.audit_log import save_validation_log

logger = logging.getLogger(__name__)


def run_validation(
    input_text: str,
    lang: str = "vi",
    executed_by: str = "system",
) -> Union[Dict[str, Any], Any]:
    """
    Run PQA validation and persist audit log.
    Returns same as run_pqa_check (report or REQUEST_MORE_INFO).
    """
    result = run_pqa_check(input_text, lang=lang)
    if isinstance(result, dict) and result.get("status") == "REQUEST_MORE_INFO":
        return result
    report_dict = None
    if hasattr(result, "to_api_dict"):
        report_dict = result.to_api_dict(lang=lang)
    elif isinstance(result, dict):
        report_dict = result
    if report_dict and report_dict.get("overall_status"):
        save_validation_log(report_dict, user=executed_by)
    return result
