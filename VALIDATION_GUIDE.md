# Input Validation & Dynamic Mock SharePoint - Implementation Guide

## Overview

This update implements two key features to improve the user experience:

1. **Input Validation**: Detects missing required fields and prompts users to provide complete information
2. **Dynamic Mock SharePoint**: Returns variation based on project name instead of static DEMOPROJ data

## Changes Made

### 1. Input Validation Layer

#### New Model: `InputValidationError` ([common.py](src/agent/validation/common.py))

```python
class InputValidationError(BaseModel):
    status: str = "VALIDATION_ERROR"
    missing_fields: List[str]  # e.g. ["project_name", "releases[0].release_date"]
    prompt: str  # Friendly Vietnamese message asking for info
```

#### Validation Function: `validate_project_spec()` ([common.py](src/agent/validation/common.py))

Checks that ProjectSpec has:
- `project_name` (not empty, not "Unknown")
- At least one `release` with:
  - `name` (not empty)
  - `release_date` (parsed to valid date)
  - `deliverables` (list of expected deliverables)

Returns `None` if valid, or `InputValidationError` if any field is missing.

#### Workflow Integration ([workflow.py](src/agent/graph/workflow.py#L72))

Updated `parse_input_llm()` node:
- After parsing with LLM/fallback, validates the spec
- If invalid, stores `validation_error` in state
- Stops workflow with user-friendly prompt message

#### API Response ([server.py](src/agent/api/server.py#L62))

When `/check-release` receives incomplete input:
```json
{
  "status": "VALIDATION_ERROR",
  "missing_fields": ["project_name", "releases[0].release_date"],
  "prompt": "❌ Input chưa đủ thông tin. Vui lòng cung cấp:\n  • project_name (Tên dự án)\n  • releases[0].release_date (Ngày release cho Release 1)\n..."
}
```

### 2. Dynamic Mock SharePoint

#### Hash-Based Variation ([mock_client.py](src/agent/sharepoint/mock_client.py#L22))

```python
def _hash_string(s: str, max_val: int = 100) -> int:
    """Hash string to deterministic int for variation without randomness."""
    return int(hashlib.md5(s.encode()).hexdigest(), 16) % max_val
```

**Purpose**: Same project name always produces same variation, but different projects get different configurations.

#### Dynamic Tree Generation ([mock_client.py](src/agent/sharepoint/mock_client.py#L32))

`_generate_mock_tree(project_name)` creates variations per project:

| Variation | Percentage | Impact |
|-----------|-----------|--------|
| `has_dd_in_r1` | ~90% | Some projects missing DD in Release_1 |
| `has_db_design` | ~90% | Some projects missing DB Design |
| `has_api_design` | ~90% | Some projects missing API Design |
| `zip_is_protected` | ~90% | Some projects have unprotected zip (fail validation) |
| `has_all_tests_pass` | ~80% | Some projects have test failures |
| `rn_is_complete` | ~87% | Some projects have incomplete Release Note |

Each project gets consistent version numbers based on hash.

#### Updated Mock Functions

- `list_deliverables_for_path_mock(folder_path, project_name)`: Pass project name
- `list_mock_children(path, project_name)`: Pass project name to get right tree
- `get_mock_download_path(meta)`: Reads metadata from `meta.raw` to decide file content

#### Mock File Generation ([mock_client.py](src/agent/sharepoint/mock_client.py#L290))

Added helper functions:
- `_make_unprotected_zip()`: For variation testing
- `_make_release_note_txt(is_complete)`: Can be incomplete
- Enhanced `_make_minimal_xlsx()`: Uses metadata flags

### 3. API Updates

#### Project Name Parameter ([server.py](src/agent/api/server.py#L48))

Mock UI endpoints now accept `project_name`:
```
GET /api/mock/children?path=Deliverables&project_name=PROJ001
```

#### Workflow State Updates ([workflow.py](src/agent/graph/workflow.py#L102))

`traverse_sharepoint()` passes `project_name` to mock functions:
```python
files = list_deliverables_for_path_mock(release_name, project_name=spec.project_name)
```

## Usage Examples

### Example 1: Complete Input (PASS)

**User Input:**
```
Tên dự án: PROJECT_A
Thời gian thực hiện: 01/01/2026 – 12/06/2026
Scope: DD, Coding, UT, IT, ST
MỐC RELEASE
🔹 Release 1 – DD
Ngày release: 02/03/2026
Sản phẩm bàn giao: Detail Design (DD)
```

**Response:**
```json
{
  "overall_status": "PASS or FAIL",
  "category_results": [...],
  "violations": [...]
}
```

Mock returns PROJECT_A-specific file variations (e.g., 90% chance DD is present, 80% tests are all pass).

### Example 2: Incomplete Input (VALIDATION_ERROR)

**User Input:**
```
Tên dự án: PROJECT_B
Thời gian thực hiện: 01/01/2026 – 12/06/2026
```

**Response:**
```json
{
  "status": "VALIDATION_ERROR",
  "missing_fields": [
    "releases (Danh sách Release)"
  ],
  "prompt": "❌ Input chưa đủ thông tin. Vui lòng cung cấp:\n  • releases (Danh sách Release)\n\n📝 Định dạng chuẩn:\n..."
}
```

User updates input with release info and retries.

### Example 3: Different Projects = Different Mock Data

**First Call: PROJECT_A**
- Mock tree hash % 10 = 3 → no API Design file

**Second Call: PROJECT_B**
- Mock tree hash % 10 = 7 → has API Design file

Same mock code, different results!

## Cache Behavior

- **Mock Tree**: Cached in `_mock_tree_cache` per project name → deterministic results
- **Downloaded Files**: Cached in `_mock_file_cache` per file ID → reused in same session

## Testing

Run test to verify:
```bash
uv run python tests/test_demo.py
```

Or manually:
```bash
uv run pqa-agent
# Open http://localhost:8000/chat
# Try incomplete input → see VALIDATION_ERROR
# Try complete input with PROJECT_ABC → see PROJECT_ABC mock variation
```

## UI Integration

Chat UI should handle:
1. **VALIDATION_ERROR response**: Display `prompt` to user, clear input box with helpful message
2. **Normal PASS/FAIL response**: Display report as before
3. **Project name variation**: Different project names produce different results

Example chat flow:
```
User: "Tên dự án: PROJ1..."
Bot: "❌ Input chưa đủ thông tin..." [VALIDATION_ERROR with prompt]
User: [adds missing fields]
Bot: "✅ Kiểm tra hoàn tất! Status: PASS" [or report]
```

## Configuration

No new `.env` variables needed. Uses existing settings:
- `USE_MOCK_GRAPH`: Controls mock vs real
- `DELIVERABLES_ROOT_FOLDER`: Root folder name
- Project name comes from parsed input

## Performance Notes

- **Hashing**: O(1) per project name, happens once per check
- **Cache**: Reduces tree generation on repeated projects
- **File Generation**: Only when validators need to download (lazy)

## Future Enhancements

1. Add more sophisticated variations (dates, file formats, error patterns)
2. Allow seeding for reproducible tests: `project_name=DEMO:seed=12345`
3. Add "strict mode" for all-fail scenarios
4. UI "Retry with valid input" button for better UX
