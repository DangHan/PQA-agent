"""
LLM-based parser: free-text input (mục 4) -> ProjectSpec for workflow.
"""
import json
import logging
import re
from datetime import date
from typing import Optional

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from agent.config import get_settings
from agent.validation.common import ProjectSpec, ReleaseSpec

logger = logging.getLogger(__name__)

INPUT_EXAMPLE = """
Tên dự án: XXXXXXXX
Thời gian thực hiện: 01/01/2026 – 12/06/2026
Scope: DD, Coding, UT, IT, ST
MỐC RELEASE
🔹 Release 1 – DD
Ngày release: 02/03/2026
Sản phẩm bàn giao: Detail Design (DD)
🔹 Release 2 – Trước UAT
Ngày release: 12/05/2026
Sản phẩm bàn giao:
Source code
IT report
ST report
Test evidence
Tài liệu hướng dẫn sử dụng sản phẩm DD (có cập nhật thay đổi)
🔹 Release 3 – Sau khi fix UAT
Ngày release: 12/06/2026
Sản phẩm bàn giao:
Source code (đã cập nhật thay đổi)
IT report (đã cập nhật thay đổi)
ST report (đã cập nhật thay đổi)
Test evidence (đã cập nhật thay đổi)
Tài liệu hướng dẫn sử dụng sản phẩm (đã cập nhật thay đổi)
DD (đã cập nhật thay đổi)
"""

PROMPT_TEMPLATE = """You are a parser for PQA release input. Extract the project name and all releases with their release date and list of deliverables.

Input text (Vietnamese/English):
---
{input_text}
---

Output a JSON object with this exact structure (use only the keys below):
{{
  "project_name": "string (e.g. XXXXXXXX or project code)",
  "time_range": "string or null (e.g. 01/01/2026 – 12/06/2026)",
  "scope": "string or null",
  "releases": [
    {{
      "name": "string (e.g. Release 1 – DD)",
      "release_date": "YYYY-MM-DD",
      "deliverables": ["string", "..." ]
    }}
  ]
}}

Rules:
- release_date must be YYYY-MM-DD.
- deliverables: list of deliverable names as mentioned (e.g. "Detail Design (DD)", "Source code", "IT report", "ST report", "Test evidence", "Tài liệu hướng dẫn sử dụng", "DD").
- Normalize dates from DD/MM/YYYY to YYYY-MM-DD.
- Output only valid JSON, no markdown code block.
"""


def _parse_date(s: str) -> Optional[date]:
    s = (s or "").strip()
    # YYYY-MM-DD
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            pass
    # DD/MM/YYYY
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m:
        try:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            pass
    return None


def parse_input_to_spec(input_text: str) -> ProjectSpec:
    """
    Parse free-text input into ProjectSpec using LLM. On LLM failure, raises with a clear message.
    """
    input_text = (input_text or "").strip()
    if not input_text:
        raise ValueError("Input text is empty")

    settings = get_settings()
    has_key = bool(settings.llm_api_key and settings.llm_api_key.strip())
    logger.info(
        "[PARSER] LLM config: api_key=%s, model=%s, base_url=%s",
        "SET" if has_key else "EMPTY",
        settings.llm_chat_model,
        settings.llm_base_url or "(default)",
    )
    if not has_key:
        logger.info("[PARSER] Using FALLBACK (no LLM_API_KEY)")
        return _fallback_parse(input_text)

    try:
        # ChatOpenAI: OpenAI-compatible API (gateway, proxy, etc.)
        base_url = (settings.llm_base_url or "").strip().rstrip("/")
        if base_url and not base_url.endswith("/v1") and "/v1" not in base_url:
            base_url = base_url + "/v1"
        logger.info("[PARSER] Using ChatOpenAI: model=%s, base_url=%s", settings.llm_chat_model, base_url or "(default)")
        llm = ChatOpenAI(
            model=settings.llm_chat_model,
            api_key=settings.llm_api_key,
            base_url=base_url or None,
            temperature=0,
        )
        prompt = ChatPromptTemplate.from_messages([
            ("system", "You output only valid JSON. No explanation, no markdown."),
            ("human", PROMPT_TEMPLATE),
        ])
        chain = prompt | llm
        response = chain.invoke({"input_text": input_text})
        content = (response.content or "").strip()
        logger.info("[PARSER] LLM response (first 500 chars): %s", content[:500] if content else "(empty)")
        # Remove markdown code block if present
        if content.startswith("```"):
            content = re.sub(r"^```(?:json)?\s*", "", content)
            content = re.sub(r"\s*```$", "", content)
        data = json.loads(content)
        logger.info("[PARSER] LLM SUCCESS: parsed project_name=%s, releases_count=%d", data.get("project_name"), len(data.get("releases") or []))
    except Exception as e:
        logger.warning("[PARSER] LLM FAILED (using fallback): %s", e, exc_info=True)
        return _fallback_parse(input_text)

    project_name = data.get("project_name") or "Unknown"
    time_range = data.get("time_range")
    scope = data.get("scope")
    releases: list[ReleaseSpec] = []
    for r in data.get("releases", []):
        name = r.get("name") or ""
        rd = r.get("release_date")
        if isinstance(rd, str):
            d = _parse_date(rd)
        else:
            d = None
        if d is None:
            continue
        deliverables = list(r.get("deliverables") or [])
        releases.append(ReleaseSpec(name=name, release_date=d, deliverables=deliverables))

    spec = ProjectSpec(
        project_name=project_name,
        time_range=time_range,
        scope=scope,
        releases=releases,
    )
    logger.info("[PARSER] Final spec: project_name=%s, releases=%d", spec.project_name, len(spec.releases))
    return spec


def _fallback_parse(input_text: str) -> ProjectSpec:
    """Simple regex/heuristic parse when LLM is not available."""
    project_name = "Unknown"
    m = re.search(r"(?:Tên dự án|Dự án|Project|Tên project)\s*:\s*(\S+)", input_text, re.IGNORECASE)
    if m:
        project_name = m.group(1).strip()

    time_range = None
    m = re.search(r"Thời gian thực hiện:\s*([^\n]+)", input_text)
    if m:
        time_range = m.group(1).strip()

    scope = None
    m = re.search(r"Scope:\s*([^\n]+)", input_text, re.IGNORECASE)
    if m:
        scope = m.group(1).strip()

    releases: list[ReleaseSpec] = []
    # Find blocks: 🔹 Release 1 – DD ... hoặc Release 1 – DD ... (không bắt buộc 🔹)
    # Supports: date on same line as release name, or on next line
    # Pattern 1: với 🔹; Pattern 2: không 🔹 (MỐC RELEASE, Release 1, v.v.)
    block_pattern = re.compile(
        r"(?:🔹\s*)?(?:Release\s+(\d+)|Mốc\s+release\s+(\d+))[^\n]*(?:\n(.*?))?(?=🔹|Release\s+\d+|Mốc\s+release|MỐC\s+RELEASE|$)",
        re.DOTALL | re.IGNORECASE,
    )
    # Alternative: simpler pattern for "Release X" or "Release_X" blocks
    alt_pattern = re.compile(
        r"(?:🔹\s*)?(Release[\s_]?\d+[^\n]*)\s*\n?(.*?)(?=🔹|Release[\s_]?\d+|$)",
        re.DOTALL | re.IGNORECASE,
    )
    for block in alt_pattern.finditer(input_text):
        full_block = block.group(0)
        name_raw = block.group(1).strip()
        # Strip "Ngày release: DD/MM/YYYY" from name if on same line
        name = re.sub(r"\s*Ngày release:\s*\d{1,2}/\d{1,2}/\d{4}.*$", "", name_raw, flags=re.IGNORECASE).strip()
        if not name:
            name = name_raw
        # Search date in full block (may be on same line as release name)
        date_m = re.search(r"Ngày release:\s*(\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2})", full_block, re.IGNORECASE)
        release_date = None
        if date_m:
            release_date = _parse_date(date_m.group(1).strip())

        deliverables: list[str] = []
        search_text = full_block
        if "Sản phẩm bàn giao" in search_text or "san pham ban giao" in search_text.lower():
            after = search_text.split("Sản phẩm bàn giao")[-1].split("san pham ban giao")[-1].strip()
            after = re.sub(r"^[:\s]+", "", after)
            for line in after.split("\n"):
                line = line.strip().strip(r"\-•")
                if not line or re.match(r"^🔹", line):
                    break
                if len(line) > 2:
                    # Split comma-separated items (e.g. "Source code, IT report, ST report")
                    for part in re.split(r"\s*,\s*", line):
                        p = part.strip()
                        if len(p) > 2:
                            deliverables.append(p)

        if release_date:
            releases.append(ReleaseSpec(name=name, release_date=release_date, deliverables=deliverables))

    spec = ProjectSpec(
        project_name=project_name,
        time_range=time_range,
        scope=scope,
        releases=releases,
    )
    logger.info("[PARSER] Fallback result: project_name=%s, releases=%d", spec.project_name, len(spec.releases))
    return spec
