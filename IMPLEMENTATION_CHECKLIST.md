# Implementation Checklist: Interactive Mode with Spec-Based Mock

## ✅ Completed Tasks

### 1. Data Models & Validation
- [x] Renamed `InputValidationError` → `RequestMoreInfoResponse` in common.py
- [x] Added `partial_spec: Optional[ProjectSpec]` field to RequestMoreInfoResponse
- [x] Updated `validate_project_spec()` to return RequestMoreInfoResponse with missing_fields
- [x] No error raised on incomplete input (keeps workflow alive)

### 2. LangGraph Workflow State Machine
- [x] Updated `parse_input_llm()` to set `needs_user_input=True` instead of error
- [x] Added `check_if_spec_complete()` conditional node for routing
- [x] Added `request_more_info_node()` to format REQUEST_MORE_INFO response
- [x] Modified `build_graph()` to use `add_conditional_edges()` for conditional routing
- [x] Updated `run_pqa_check()` to return Union[dict, PQAReport]
- [x] Check for `more_info_request` in state before processing

### 3. Mock SharePoint with Spec-Based Generation
- [x] Created `_generate_mock_tree_from_spec(project_name, spec)` function
  - [x] Iterates through user's releases
  - [x] Creates Release_1, Release_2, ... folders based on spec
  - [x] Detects deliverable types (DD, DB Design, API Design, Source, IT Report, ST Report, Test Evidence, User Guide, Release Note)
  - [x] Creates corresponding files per deliverable mentioned
  - [x] Returns proper mock tree structure
  - [x] Falls back to hash-based variation if no spec provided
- [x] Updated `_get_mock_tree()` to accept optional spec parameter
  - [x] Generates fresh tree if spec provided (respects user input)
  - [x] Uses cache if no spec (hash-based variation)
- [x] Updated `list_deliverables_for_path_mock()` to accept optional spec parameter

### 4. Workflow Integration
- [x] Updated `traverse_sharepoint()` to pass spec dict to mock functions
- [x] Convert ProjectSpec to dict before passing
- [x] Mock now generates files matching user's actual deliverables

### 5. API Endpoint
- [x] Updated `POST /check-release` in server.py
- [x] Changed import from InputValidationError → RequestMoreInfoResponse
- [x] Handle REQUEST_MORE_INFO response type (dict with status="REQUEST_MORE_INFO")
- [x] Returns complete PQAReport when input is complete

### 6. Documentation
- [x] Created INTERACTIVE_MODE_GUIDE.md with:
  - [x] Architecture overview
  - [x] Request-More-Info flow diagram
  - [x] Data models documentation
  - [x] Mock generation logic
  - [x] User experience scenarios
  - [x] Modified files summary
  - [x] Testing examples (curl)
  - [x] Chat UI integration guide
  - [x] Fallback behavior explanation
  - [x] Migration guide from old model

## 🔍 Verification Steps

### Code Compilation
```bash
# Should have no syntax errors
python -m py_compile \
  src/agent/validation/common.py \
  src/agent/graph/workflow.py \
  src/agent/sharepoint/mock_client.py \
  src/agent/api/server.py
```

### Import Verification
- [x] Optional, Dict imported in mock_client.py
- [x] ProjectSpec imported in workflow.py
- [x] RequestMoreInfoResponse imported in server.py

### Type Checking
- [x] `_generate_mock_tree_from_spec()` returns Dict[str, List[dict]]
- [x] `_get_mock_tree()` returns Dict[str, List[dict]]
- [x] `list_deliverables_for_path_mock()` returns List[FileMetadata]
- [x] `run_pqa_check()` returns Union[dict, PQAReport]

## 📋 Files Modified

1. **src/agent/validation/common.py**
   - Renamed class: InputValidationError → RequestMoreInfoResponse
   - Added field: partial_spec: Optional[ProjectSpec]

2. **src/agent/graph/workflow.py**
   - Modified: parse_input_llm() - non-error incomplete handling
   - Added: check_if_spec_complete() - conditional routing node
   - Added: request_more_info_node() - response formatting
   - Modified: build_graph() - conditional edges
   - Modified: traverse_sharepoint() - pass spec to mock
   - Modified: run_pqa_check() - return Union type

3. **src/agent/sharepoint/mock_client.py**
   - Added: _generate_mock_tree_from_spec() - spec-based generation
   - Modified: _get_mock_tree() - accept spec parameter
   - Modified: list_deliverables_for_path_mock() - accept spec parameter

4. **src/agent/api/server.py**
   - Changed imports: InputValidationError → RequestMoreInfoResponse
   - Modified: /check-release endpoint - handle REQUEST_MORE_INFO

5. **INTERACTIVE_MODE_GUIDE.md** (NEW)
   - Complete guide for interactive mode implementation

## 🧪 Test Scenarios

### Scenario 1: Incomplete Input
```
Input: "Dự án: PROJ1"
Expected: RequestMoreInfoResponse with missing_fields=['releases']
```

### Scenario 2: Partial Input
```
Input: "Dự án: PROJ1
Thời gian: 01/01 - 30/06/2026
Release 1 (02/03): [deliverables not specified]"
Expected: RequestMoreInfoResponse asking for deliverables per release
```

### Scenario 3: Complete Input
```
Input: "Dự án: PROJ1
Thời gian: 01/01 - 30/06/2026
Release 1 (02/03/2026): DD, Source code
Release 2 (30/06/2026): IT Report, Test Evidence"
Expected: Full PQAReport with mock files matching specified deliverables
```

### Scenario 4: Mock File Generation
```
ProjectSpec:
  - project_name: "PROJ1"
  - releases[0]:
    - name: "Release 1"
    - date: "02/03/2026"
    - deliverables: ["Detail Design", "Source code"]

Expected Mock Tree:
  Deliverables/
    PROJ1/
      Release_1/
        - PROJ1_DetailDesign_v1.0.xlsx
        - PROJ1_SourceCode_v1.0.zip (password_protected)
```

## 🚀 Next Steps (Optional)

1. **Chat UI Update** - Handle REQUEST_MORE_INFO in frontend
2. **Multi-turn Testing** - Test incomplete → request → complete flow
3. **Mock Verification** - Verify files in mock match user's actual input
4. **Performance Testing** - Check mock generation speed
5. **Error Handling** - Test with various invalid inputs
6. **Documentation** - Update CHAT_UI_INTEGRATION.md if needed

## 🎯 Key Improvements Over Previous Approach

| Aspect | Old Model | New Model |
|--------|-----------|-----------|
| Incomplete Input | VALIDATION_ERROR (stop) | REQUEST_MORE_INFO (ask) |
| Workflow | Linear | LangGraph conditional edges |
| Mock Data | Hash-based variation | User input based |
| User Input | Lost on error | Preserved in partial_spec |
| State Machine | Simple | Proper conditional routing |
| UX | Single attempt | Multi-turn interactive |

---

**Status**: ✅ **COMPLETE**  
**Date**: Today  
**Implementation Type**: Interactive Dialog with Spec-Based Mock Generation
