# Quick Reference: Interactive Mode Implementation

## 🔄 What Changed

### Before
```
User Input → parse_input_llm() → validate → VALIDATION_ERROR ❌ STOP
                                         → VALID → continue ✅
Mock Data: Fixed files per project name (hash-based)
```

### After
```
User Input → parse_input_llm() → check_if_spec_complete() → REQUEST_MORE_INFO (ask) ↔ User provides more info
                                                          → continue ✅
Mock Data: Generated from user's actual input (spec-based)
```

---

## 📋 Files Modified (5)

### 1. src/agent/validation/common.py
**Change**: Class rename + new field
```python
# OLD
class InputValidationError(BaseModel):
    status: str = "VALIDATION_ERROR"
    missing_fields: List[str]
    prompt: str

# NEW
class RequestMoreInfoResponse(BaseModel):
    status: str = "REQUEST_MORE_INFO"
    missing_fields: List[str]
    prompt: str
    partial_spec: Optional[ProjectSpec]  # NEW: preserve user input
```

### 2. src/agent/graph/workflow.py
**Changes**: Updated 6 functions

```python
# parse_input_llm() - now non-error on incomplete
state["needs_user_input"] = not is_complete  # Instead of raising error

# NEW: check_if_spec_complete() - conditional routing
def check_if_spec_complete(state: WorkflowState) -> str:
    if state.get("needs_user_input"):
        return "request_more_info"
    if state.get("error"):
        return "handle_error"
    return "continue_processing"

# NEW: request_more_info_node() - format response
def request_more_info_node(state: WorkflowState) -> dict:
    return {"more_info_request": state["more_info_request"]}

# build_graph() - uses conditional edges
builder.add_conditional_edges(
    "check_if_spec_complete",
    check_if_spec_complete,
    {
        "request_more_info": "request_more_info_node",
        "continue_processing": "traverse_sharepoint",
        "handle_error": "aggregate_result"
    }
)

# traverse_sharepoint() - passes spec to mock
spec_dict = spec.model_dump() if hasattr(spec, 'model_dump') else spec.dict()
files = list_deliverables_for_path_mock(
    release_name, 
    project_name=spec.project_name,
    spec=spec_dict  # NEW: pass spec for responsive mock
)

# run_pqa_check() - returns Union type
def run_pqa_check(input_text: str) -> Union[dict, PQAReport]:
    if state.get("more_info_request"):
        return state["more_info_request"]  # RequestMoreInfoResponse
    return report  # PQAReport
```

### 3. src/agent/sharepoint/mock_client.py
**Changes**: Added 1 function, updated 2 functions

```python
# NEW: _generate_mock_tree_from_spec()
def _generate_mock_tree_from_spec(project_name: str, spec: Optional[Dict] = None):
    """Generate mock files from user's actual ProjectSpec input."""
    if spec and spec.get("releases"):
        # Create Release_1, Release_2, ... from spec
        # For each release, create files matching user's deliverables
        for i, release in enumerate(spec.get("releases", [])):
            release_path = f"Deliverables/{project_name}/Release_{i+1}"
            deliverables = release.get("deliverables", [])
            
            # Match deliverables to files
            if "Detail Design" in deliverables:
                tree[release_path].append({"DD xlsx"})
            if "Source code" in deliverables:
                tree[release_path].append({"Source zip"})
            # ... etc for other deliverables
        
        return tree
    
    # Fallback: use hash-based variation
    return _generate_mock_tree(project_name)

# UPDATED: _get_mock_tree()
def _get_mock_tree(project_name: str, spec: Optional[Dict] = None):
    if spec:
        return _generate_mock_tree_from_spec(project_name, spec)
    if project_name not in _mock_tree_cache:
        _mock_tree_cache[project_name] = _generate_mock_tree_from_spec(project_name, None)
    return _mock_tree_cache[project_name]

# UPDATED: list_deliverables_for_path_mock()
def list_deliverables_for_path_mock(
    folder_relative_path: str, 
    project_name: str = "DEMOPROJ",
    spec: Optional[Dict] = None  # NEW parameter
):
    tree = _get_mock_tree(project_name, spec)
    # ... rest of function
```

### 4. src/agent/api/server.py
**Changes**: Import + endpoint handling

```python
# Import change
from agent.validation.common import RequestMoreInfoResponse  # was InputValidationError

# /check-release endpoint
@app.post("/check-release")
async def check_release(request: CheckReleaseRequest):
    result = run_pqa_check(request.user_input)
    
    # Handle REQUEST_MORE_INFO
    if isinstance(result, dict) and result.get("status") == "REQUEST_MORE_INFO":
        return {
            "status": "REQUEST_MORE_INFO",
            "missing_fields": result.get("missing_fields"),
            "prompt": result.get("prompt"),
            "partial_spec": result.get("partial_spec")
        }
    
    # Handle PQA Report (unchanged)
    return result.dict() if hasattr(result, 'dict') else result
```

### 5. Documentation (NEW)
- [INTERACTIVE_MODE_GUIDE.md](INTERACTIVE_MODE_GUIDE.md) - Full architecture
- [CHAT_UI_INTEGRATION_EXAMPLES.md](CHAT_UI_INTEGRATION_EXAMPLES.md) - Frontend code
- [IMPLEMENTATION_CHECKLIST.md](IMPLEMENTATION_CHECKLIST.md) - Verification
- [IMPLEMENTATION_SUMMARY.md](IMPLEMENTATION_SUMMARY.md) - Overview (updated)

---

## 🧪 Testing

### Test 1: Incomplete Input
```bash
curl -X POST http://localhost:8000/check-release \
  -H "Content-Type: application/json" \
  -d '{"project_name": "P1", "user_input": "Dự án: P1"}'

# Returns: {"status": "REQUEST_MORE_INFO", "missing_fields": [...], "prompt": "..."}
```

### Test 2: Complete Input
```bash
curl -X POST http://localhost:8000/check-release \
  -H "Content-Type: application/json" \
  -d '{"project_name": "P2", "user_input": "Dự án: P2\nThời gian: 01/01-30/06/2026\nRelease 1 (02/03): DD, Source code"}'

# Returns: {"overall_result": "PASS", "timestamp": "...", "deliverables": [...]}
```

---

## 🎯 Response Types

### REQUEST_MORE_INFO (Incomplete Input)
```json
{
  "status": "REQUEST_MORE_INFO",
  "missing_fields": ["releases"],
  "prompt": "Vui lòng cung cấp:\n- Thời gian thực hiện\n- Các mốc Release\n- Deliverables...",
  "partial_spec": {
    "project_name": "PROJ1",
    "releases": [],
    "time_range": null,
    "scope": null
  }
}
```

### PQA_REPORT (Complete Input)
```json
{
  "overall_result": "PASS",
  "timestamp": "2025-01-15T10:30:00Z",
  "summary": {
    "total_checks": 10,
    "passed_checks": 10,
    "failed_checks": 0
  },
  "deliverables": [
    {
      "category": "Detail Design",
      "files": [
        {
          "name": "PROJ1_DetailDesign_v1.0.xlsx",
          "exists": true,
          "validation_status": "PASS"
        }
      ]
    }
  ]
}
```

---

## 🔑 Key Concepts

### RequestMoreInfoResponse
- **purpose**: Ask user for missing info, not error
- **partial_spec**: Preserves what was parsed (user input retained)
- **missing_fields**: List of what's needed
- **prompt**: Vietnamese guidance text

### Conditional Routing (LangGraph)
```
state["needs_user_input"]
├→ True → request_more_info_node → return RequestMoreInfoResponse
└→ False → traverse_sharepoint → process normally
```

### Spec-Based Mock Generation
- **Input**: User's ProjectSpec with releases and deliverables
- **Output**: Mock files matching user's actual input
- **Fallback**: Hash-based variation if no spec (backward compatible)

---

## 📈 Benefits

| Aspect | Benefit |
|--------|---------|
| UX | Interactive prompts guide users |
| Mock Data | Responsive to user input |
| State Machine | Proper LangGraph conditional edges |
| Context | partial_spec preserves user info |
| Flexibility | Multi-turn dialog supported |
| Compatibility | Backward compatible with hash-based |

---

## 🚀 Frontend Integration

### Detect Response Type
```javascript
if (response.status === "REQUEST_MORE_INFO") {
  // Show prompt, highlight missing fields
  displayPrompt(response.prompt);
  showMissingFields(response.missing_fields);
} else if (response.overall_result) {
  // Show PQA report
  displayPQAReport(response);
}
```

### Store State
```javascript
setInputState({
  projectName: response.partial_spec?.project_name,
  missingFields: response.missing_fields,
  previousInput: ...
});
```

### Send Next Message
```javascript
fetch("/check-release", {
  body: JSON.stringify({
    project_name: inputState.projectName,
    user_input: userMessage,
    partial_spec: inputState.partialSpec
  })
});
```

---

## ✅ Verification Checklist

- [x] `RequestMoreInfoResponse` model created
- [x] `parse_input_llm()` sets needs_user_input flag
- [x] `check_if_spec_complete()` conditional node added
- [x] `request_more_info_node()` formatting node added
- [x] `build_graph()` uses conditional edges
- [x] `_generate_mock_tree_from_spec()` created
- [x] `traverse_sharepoint()` passes spec to mock
- [x] `/check-release` endpoint handles REQUEST_MORE_INFO
- [x] Documentation created (4 files)
- [x] No syntax errors in modified files

---

## 📚 Documentation Files

1. **INTERACTIVE_MODE_GUIDE.md** (90+ lines)
   - Architecture overview
   - State machine flow
   - Data models
   - User scenarios

2. **CHAT_UI_INTEGRATION_EXAMPLES.md** (300+ lines)
   - JavaScript/React code
   - HTML/CSS styling
   - State management

3. **IMPLEMENTATION_CHECKLIST.md** (150+ lines)
   - Verification steps
   - Test scenarios
   - Next steps

4. **IMPLEMENTATION_SUMMARY.md** (Updated)
   - Overall summary
   - Comparison table
   - Architecture details

---

**Status**: ✅ Complete  
**Approach**: LangGraph Conditional State Machine + Spec-Based Mock  
**Environment**: Local Development (Mock SharePoint)
