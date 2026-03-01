# Copilot Instructions for PQA SharePoint Agent

## Project Overview

**PQA SharePoint Agent** is an AI-powered automation tool that validates software deliverables on Microsoft SharePoint before release. It parses standardized Vietnamese project input, traverses the Deliverables folder hierarchy, classifies files, and validates them against PQA (Product Quality Assurance) criteria. The agent generates detailed reports and sends warning emails for violations.

### Key Architecture Layers

- **Input Parsing** (`src/agent/llm/parsers.py`): LLM converts free-text Vietnamese input → `ProjectSpec` (project name, time range, releases with dates & deliverables)
- **SharePoint Traversal** (`src/agent/graph/workflow.py`): LangGraph state machine that orchestrates the entire check flow; auto-detects mock vs. real Graph
- **File Classification** (`src/agent/graph/classifier.py`): ML-based pattern matching to categorize Excel/Zip/Text files into validation categories (DD, Source, IT/ST, User Guide, Release Note)
- **Validation** (`src/agent/validation/`): Modular validators per category (Overview, DD, Source, IT/ST, User Guide, Release Note)
- **SharePoint Integration** (`src/agent/sharepoint/client.py`): MSAL-based Microsoft Graph auth; `mock_client.py` provides demo fallback
- **Reporting** (`src/agent/reporting/`): Email alerts and structured `PQAReport` output

### Run Locally

```bash
# Install & configure
uv sync
copy config.example.env .env
# Edit .env: for mock demo, leave AZURE_CLIENT_ID blank; for real SharePoint, fill Azure credentials

# Run API server
uv run pqa-agent
# Open http://localhost:8000/chat (chat UI) or http://localhost:8000/mock-sharepoint (mock UI)
```

## Essential Developer Knowledge

### Standard Input Format (Vietnamese)

Users provide structured input with project details and release milestones. Example in [MOCK_DEMO.md](../MOCK_DEMO.md#input-chuẩn-gợi-ý-cho-demo-mock):

```
Tên dự án: DEMOPROJ
Thời gian thực hiện: 01/01/2026 – 12/06/2026
Scope: DD, Coding, UT, IT, ST
MỐC RELEASE
🔹 Release 1 – DD
Ngày release: 02/03/2026
Sản phẩm bàn giao: Detail Design (DD)
```

**Key validation point**: The parser **must extract release date (YYYY-MM-DD) and deliverable types** for downstream validators. Missing info causes parse failure; currently no "ask for more info" flow.

### SharePoint Folder Structure

```
Deliverables/
  {PROJECT_NAME}/
    Release_1/
      DEMOPROJ_DetailDesign_DD_v1.0.xlsx    (DD files)
      DEMOPROJ_DBDesign_v1.0.xlsx
      DEMOPROJ_APIDesign_v1.0.xlsx
    Release_2/
      DEMOPROJ_SourceCode_v1.0.zip          (Source, IT/ST, User Guide, Release Note)
      DEMOPROJ_IT_Report_v1.0.xlsx
      DEMOPROJ_ST_Report_v1.0.xlsx
      ...
```

**Naming convention**: `{PROJECT}_{Feature}_{Version}.{ext}` (e.g., `DEMOPROJ_DetailDesign_DD_v1.0.xlsx`).

### Validation Categories & Rules

Located in [src/agent/validation/](src/agent/validation/):

1. **Overview** (`overview.py`): Check commit time ≥ 1 day before release date. Violation → warning email.
2. **DD** (`dd.py`): Verify DD, DB Design, API Design files exist; contain Record of Change sheet; content starts at A1.
3. **Source** (`source.py`): Zip file must be password-protected.
4. **IT/ST** (`it_st.py`): IT report, ST report, Test evidence must exist; all test cases = Pass (no Fail/Not Tested).
5. **User Guide** (`user_guide.py`): File exists, Record of Change present, A1 rule.
6. **Release Note** (`release_note.py`): Text file lists all expected deliverables from input.

### Mock vs. Real SharePoint

**Automatic detection** in [workflow.py](src/agent/graph/workflow.py#L92):
- If `AZURE_CLIENT_ID` or `SHAREPOINT_DRIVE_ID` empty → use **mock** (hardcoded DEMOPROJ structure in [mock_client.py](src/agent/sharepoint/mock_client.py#L18))
- If `USE_MOCK_GRAPH=true` → force mock regardless

**Mock limitation**: Returns **same canned data every time** (Release_1, Release_2, Release_3 with template files). Currently **no random variation or input validation** to ask for missing fields.

### LangGraph Workflow State Machine

[workflow.py](src/agent/graph/workflow.py) defines `WorkflowState` (TypedDict) and nodes:

- `receive_input()` → `parse_input_llm()` → `traverse_sharepoint()` → `classify_files()` → `validate_*()` → `aggregate_violations()` → `notify_email()` → `generate_report()`

Each node reads state, processes, returns updated state. Error field short-circuits downstream.

### Configuration & Environment

[config.py](src/agent/config.py) uses Pydantic `BaseSettings` to load from `.env`:

- **Azure**: `AZURE_TENANT_ID`, `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET`
- **SharePoint**: `SHAREPOINT_DRIVE_ID`, `DELIVERABLES_ROOT_FOLDER` (default: "Deliverables")
- **LLM**: `OPENAI_API_KEY`, `LLM_MODEL` (default: gpt-4o-mini)
- **Email**: `PM_EMAIL`, `EMAIL_FROM`, `EMAIL_SEND_AS_USER_ID`
- **Mock**: `USE_MOCK_GRAPH` (bool, default: False)

### File Parsing

- **Excel** (`src/agent/parsing/excel_reader.py`): `openpyxl` to read sheets, verify Record of Change, extract test statuses.
- **Zip** (`src/agent/parsing/zip_checker.py`): `pyzipper` to detect password protection.
- **Text** (Release Note): Basic substring search for deliverable names.

### API Endpoints

[server.py](src/agent/api/server.py):

- `POST /check-release` → run full workflow, return `PQAReport`
- `GET /chat` → serve chat HTML UI
- `GET /mock-sharepoint` → serve mock SharePoint UI
- `GET /api/mock/children?path=...` → list mock folder contents

## Project-Specific Patterns & Conventions

### Error Handling

Validation never "fails hard" — each category collects violations into `ValidationResult.violations` list. Workflow aggregates all and surfaces in final report.

### Testing

[tests/test_demo.py](tests/test_demo.py) demonstrates end-to-end flow with mock data. Run: `uv run python tests/test_demo.py`.

### Email Integration

Sends via Microsoft Graph **as a specific mailbox** (not on-behalf-of user). Requires Azure AD mailbox object ID in `EMAIL_SEND_AS_USER_ID`.

### Vietnamese Language

Input parsing, error messages, and validation checks are **bilingual** (English prompts, Vietnamese user input). Fallback parser handles LLM failures.

## Known Limitations & Next Steps

- **Mock data static**: Always returns DEMOPROJ with Release_1/2/3. No variation per input.
- **No input validation loop**: If user provides incomplete input (e.g., missing release date), parse may fail or produce invalid results. No "ask for more info" prompt yet.
- **Manual template updates**: Validators check for hardcoded sheet names (e.g., "Record of Change"). Schema changes require code updates.
- **Email-only notifications**: Warnings sent to PM email; no UI-based notification or approval flow.

---

**For questions on architecture or patterns, refer to [README.md](../README.md) and [product_requirement_detail.txt](../product_requirement_detail.txt).**
