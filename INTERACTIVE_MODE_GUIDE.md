# Interactive Mode Implementation Guide

## Overview

The system has been refactored to use **interactive dialog mode** instead of immediate validation errors. When a user provides incomplete input, the system asks for missing information rather than stopping the workflow.

## Architecture

### 1. Request-More-Info Flow (LangGraph)

```
User Input
    ↓
parse_input_llm()
    ↓
check_if_spec_complete() [CONDITIONAL]
    ├→ "request_more_info" → request_more_info_node() → RETURN RequestMoreInfoResponse
    ├→ "continue_processing" → traverse_sharepoint() → ... → PQAReport
    └→ "handle_error" → aggregate_result() → ERROR Response
```

### 2. Data Models

**RequestMoreInfoResponse** (`src/agent/validation/common.py`)
```python
class RequestMoreInfoResponse(BaseModel):
    status: str = "REQUEST_MORE_INFO"
    missing_fields: List[str]
    prompt: str  # Vietnamese prompt for user
    partial_spec: Optional[ProjectSpec]  # What was parsed so far
```

**WorkflowState** extended with:
- `more_info_request: Optional[dict]` - Holds RequestMoreInfoResponse
- `needs_user_input: bool` - Flag to route conditional edge

### 3. Mock Generation from Spec

When user provides complete input, mock SharePoint generates files matching their project structure:

**_generate_mock_tree_from_spec()** (`src/agent/sharepoint/mock_client.py`)
```python
# If user says: Deliverables = ["Detail Design", "Source code", "IT Report"]
# Mock will create:
# - {project}/Release_1/
#   - {project}_DetailDesign_v1.0.xlsx
#   - {project}_SourceCode_v1.0.zip (password protected)
#   - {project}_IT_Report_v1.0.xlsx
```

**Key Features:**
- Detects deliverable types from user input (DD, Source, IT Report, ST Report, Test Evidence, User Guide, Release Note)
- Creates folders for each release in spec
- Generates appropriate files per release
- Fallback to hash-based variation if no spec provided

### 4. Workflow Integration

**traverse_sharepoint()** now:
1. Converts ProjectSpec to dict
2. Passes spec to `list_deliverables_for_path_mock()`
3. Mock generates files based on actual user deliverables
4. Result: PQA validation tests actual files user claimed to upload

## User Experience Flow

### Scenario: Incomplete Input

```
User: "Dự án: PROJ1"

Bot: [REQUEST_MORE_INFO]
status: "REQUEST_MORE_INFO"
prompt: "Vui lòng cung cấp thêm thông tin:
- Khoảng thời gian (từ - đến)
- Các mốc Release (Release_1, Release_2, ...)
- Các Deliverables cho mỗi mốc"
partial_spec: {project_name: "PROJ1", releases: []}

User: "Thời gian: 01/01/2026 - 30/06/2026
Release 1:
- Ngày: 02/03/2026
- Deliverables: Detail Design, Source code
Release 2:
- Ngày: 30/06/2026
- Deliverables: IT Report, Test Evidence"

Bot: [PQA_REPORT]
- ✅ All deliverables found in mock SharePoint
- ✅ Release notes complete
- ✅ Test evidence includes all test cases
- Overall: PASS
```

### Scenario: Complete Input

```
User: "Dự án: PROJ2
Thời gian: 01/02/2026 - 31/12/2026
Release 1 (20/04/2026): Detail Design, DB Design, API Design
Release 2 (31/12/2026): Source code, IT Report, ST Report, Test Evidence, User Guide, Release Note"

Bot: [PQA_REPORT]  ← Immediate processing
- ✅ All 10 required fields found
- ✅ 7 deliverables in Release 1 
- ✅ Release Notes complete
- Overall: PASS
```

## Implementation Details

### 1. Modified Files

#### [src/agent/validation/common.py](src/agent/validation/common.py)
- Renamed `InputValidationError` → `RequestMoreInfoResponse`
- Added `partial_spec` field to retain parsed info
- `validate_project_spec()` returns RequestMoreInfoResponse with missing_fields list

#### [src/agent/graph/workflow.py](src/agent/graph/workflow.py)
- `parse_input_llm()`: Sets `needs_user_input=True` instead of error
- `check_if_spec_complete()`: NEW conditional node
- `request_more_info_node()`: NEW node to format response
- `build_graph()`: Uses `add_conditional_edges()` instead of linear flow
- `traverse_sharepoint()`: Passes spec dict to mock generation

#### [src/agent/sharepoint/mock_client.py](src/agent/sharepoint/mock_client.py)
- `_generate_mock_tree_from_spec()`: NEW - creates tree from ProjectSpec
  - Iterates user's releases
  - Matches deliverables to file types
  - Creates Release_1, Release_2, ... folders
- `_get_mock_tree()`: Now accepts optional spec parameter
- `list_deliverables_for_path_mock()`: Now accepts optional spec parameter

#### [src/agent/api/server.py](src/agent/api/server.py)
- `POST /check-release` endpoint
- Checks response type (dict with status="REQUEST_MORE_INFO" vs PQAReport)
- Returns appropriate JSON response

### 2. Conditional Routing Logic

```python
def check_if_spec_complete(state: WorkflowState) -> str:
    """Route: request_more_info | continue_processing | handle_error"""
    if state.get("needs_user_input"):
        return "request_more_info"
    if state.get("error"):
        return "handle_error"
    return "continue_processing"
```

## Testing the Flow

### Test 1: Incomplete Input → Request More Info
```bash
curl -X POST http://localhost:8000/check-release \
  -H "Content-Type: application/json" \
  -d '{
    "project_name": "TESTPROJ",
    "user_input": "Dự án: TESTPROJ"
  }'

# Response:
# {
#   "status": "REQUEST_MORE_INFO",
#   "missing_fields": ["releases"],
#   "prompt": "Vui lòng cung cấp...",
#   "partial_spec": {"project_name": "TESTPROJ", "releases": []}
# }
```

### Test 2: Complete Input → PQA Report
```bash
curl -X POST http://localhost:8000/check-release \
  -H "Content-Type: application/json" \
  -d '{
    "project_name": "PROJ1",
    "user_input": "Dự án: PROJ1\nThời gian: 01/01-30/06/2026\nRelease 1 (02/03): DD, Source code"
  }'

# Response:
# {
#   "overall_result": "PASS",
#   "timestamp": "...",
#   "deliverables": [...],
#   "release_notes": {...}
# }
```

## Fallback Behavior

If `spec` is not provided (e.g., for backward compatibility):
- `_generate_mock_tree_from_spec(project_name, None)` 
- Falls back to `_generate_mock_tree(project_name)`
- Uses hash-based variation per project name
- Cached for performance

## Chat UI Integration

For the web UI chat interface:

1. **On REQUEST_MORE_INFO response:**
   ```javascript
   if (response.status === "REQUEST_MORE_INFO") {
     displayPrompt(response.prompt);
     setChatState({
       partialSpec: response.partial_spec,
       missingFields: response.missing_fields
     });
   }
   ```

2. **User provides more info:**
   ```javascript
   sendMessage({
     project_name: state.partialSpec.project_name,
     user_input: userMessage  // Additional info
   });
   ```

3. **Receive PQA Report:**
   ```javascript
   if (response.overall_result) {
     displayPQAReport(response);
   }
   ```

## Key Benefits

1. **Better UX**: Interactive prompts guide users to complete info
2. **Realistic Mock**: Files generated match user's actual deliverables
3. **Flexible**: Works with partial input across multiple turns
4. **LangGraph Native**: Uses conditional edges (proper state machine design)
5. **State Preservation**: `partial_spec` retains user input across iterations

## Migration from Old Model

Old model (still available as fallback):
```
Input → Validate → VALIDATION_ERROR → User re-inputs
                └→ Valid → Process → Report
```

New model:
```
Input → Parse LLM → Check Complete
                      ├→ No → REQUEST_MORE_INFO → User adds info
                      └→ Yes → Process → Report
```

## Next Steps

1. Update Chat UI to handle REQUEST_MORE_INFO response
2. Test multi-turn interaction (incomplete → request → complete)
3. Verify mock files match user deliverables
4. Document in CHAT_UI_INTEGRATION.md
