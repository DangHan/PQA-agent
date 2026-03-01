# 🎯 Implementation Reference Card

## What Was Implemented

### ✅ Feature 1: Input Validation
- Validates ProjectSpec has all required fields
- Returns `VALIDATION_ERROR` with missing fields list
- User-friendly Vietnamese prompt guides users to provide complete info
- Stops processing immediately without wasting resources

**Entry Point**: [src/agent/validation/common.py](src/agent/validation/common.py) → `validate_project_spec()`

### ✅ Feature 2: Dynamic Mock SharePoint  
- Hash-based variation per project name (deterministic, not random)
- Different projects = different mock file structures
- Same project name = consistent results across calls
- Simulates realistic delivery scenarios (some projects missing files, failing tests, etc.)

**Entry Point**: [src/agent/sharepoint/mock_client.py](src/agent/sharepoint/mock_client.py) → `_generate_mock_tree()`

---

## API Examples

### Incomplete Input
```bash
curl -X POST http://localhost:8000/check-release \
  -H "Content-Type: application/json" \
  -d '{"input_text":"Tên dự án: TEST"}'

# Response:
{
  "status": "VALIDATION_ERROR",
  "missing_fields": ["releases (Danh sách Release)"],
  "prompt": "❌ Input chưa đủ thông tin..."
}
```

### Complete Input (Different Projects)
```bash
# Project A
curl -X POST http://localhost:8000/check-release \
  -d '{"input_text":"Tên dự án: PROJ_A\n...Release 1...Date: 02/03/2026\nSản phẩm: Detail Design"}'

# Project B (SAME input format, DIFFERENT project name)
curl -X POST http://localhost:8000/check-release \
  -d '{"input_text":"Tên dự án: PROJ_B\n...Release 1...Date: 02/03/2026\nSản phẩm: Detail Design"}'

# Responses: Different! (Mock variations based on project name)
```

---

## Code Change Checklist

| Component | What Changed | Impact |
|-----------|--------------|--------|
| **Validation** | Added `InputValidationError` model, `validate_project_spec()` | Required fields now enforced |
| **Mock Client** | Refactored to generate per-project trees | Mock no longer static |
| **Workflow** | Validation check after parsing | Blocks invalid input |
| **API** | Returns validation errors properly | UI can distinguish error types |

---

## Files & Line Numbers

### New Classes/Functions
- `InputValidationError` (common.py)
- `validate_project_spec()` (common.py) 
- `_generate_mock_tree(project_name)` (mock_client.py)
- `_hash_string(s, max_val)` (mock_client.py)
- `_make_unprotected_zip()` (mock_client.py)
- `_make_release_note_txt(is_complete)` (mock_client.py)

### Modified Functions
- `parse_input_llm()` (workflow.py) - Added validation
- `traverse_sharepoint()` (workflow.py) - Pass project_name to mock
- `run_pqa_check()` (workflow.py) - Return Union[dict, PQAReport]
- `check_release()` (server.py) - Handle validation errors

---

## Configuration & Environment

**No new .env variables needed.** Uses existing:
- `USE_MOCK_GRAPH` - Controls mock vs real SharePoint
- `AZURE_CLIENT_ID`, `SHAREPOINT_DRIVE_ID` - Real SharePoint credentials (optional)

**Project name** comes from parsed input, not environment.

---

## Testing Scenarios

### Scenario 1: Validation (Missing Release Date)
```
Input: Tên dự án: TEST
       [no release info]
Output: VALIDATION_ERROR
```

### Scenario 2: Validation (Missing Deliverables)
```
Input: Tên dự án: TEST
       MỐC RELEASE
       🔹 Release 1
       Ngày release: 02/03/2026
       [no deliverables]
Output: VALIDATION_ERROR
```

### Scenario 3: Valid Input, Different Projects
```
Input A: PROJECT_ALPHA + complete release info
Input B: PROJECT_BETA + complete release info (same structure)

Output: Different mock results (file variations)
```

### Scenario 4: Same Project, Multiple Calls
```
Call 1: PROJECT_X + release info → Result A
Call 2: PROJECT_X + release info → Result A (identical)
```

---

## UI Implementation Checklist

- [ ] Parse response to detect `status === "VALIDATION_ERROR"`
- [ ] Display `prompt` field to user (preserve formatting)
- [ ] Keep user input in textbox for editing (don't clear)
- [ ] Show missing fields list (optional details)
- [ ] For normal reports, show existing report display
- [ ] Test with incomplete input
- [ ] Test with different project names
- [ ] Mobile responsive

See [CHAT_UI_INTEGRATION.md](CHAT_UI_INTEGRATION.md) for code examples.

---

## Performance Notes

- ✅ **O(1)** hashing per project name
- ✅ **Cached** mock trees (per project, per session)
- ✅ **Lazy** file generation (only when needed)
- ✅ **No randomness** (deterministic by project name hash)

---

## Backward Compatibility

✅ **Fully backward compatible**

Existing code that handles only `overall_status` will still work:
- New validation responses have `status: "VALIDATION_ERROR"` 
- Normal reports still have `overall_status: "PASS"/"FAIL"`
- Check `status` field first before assuming `overall_status`

---

## Quick Start

```bash
# Compile check
uv run python -m py_compile src/agent/validation/common.py \
  src/agent/sharepoint/mock_client.py \
  src/agent/graph/workflow.py \
  src/agent/api/server.py

# Run server
uv run pqa-agent

# Open chat
# http://localhost:8000/chat
```

---

## Documentation Files

| File | Purpose |
|------|---------|
| [IMPLEMENTATION_SUMMARY.md](IMPLEMENTATION_SUMMARY.md) | Overview of changes |
| [VALIDATION_GUIDE.md](VALIDATION_GUIDE.md) | Technical details |
| [CHAT_UI_INTEGRATION.md](CHAT_UI_INTEGRATION.md) | UI integration guide |
| [IMPLEMENTATION_COMPLETE.md](IMPLEMENTATION_COMPLETE.md) | Completion summary |
| [.github/copilot-instructions.md](.github/copilot-instructions.md) | AI agent instructions |

---

**Status: ✅ Complete and Ready for Integration**
