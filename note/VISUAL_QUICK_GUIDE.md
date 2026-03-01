# 🎯 Mock Mode Testing - Visual Quick Guide

## Problem → Solution

```
❌ HIỆN TẠI (Problem)
Input: "Dự án: PROJ1"
Response: [PQA Report] - System processes without asking for more

✅ KỲ VỌng (Expected)
Input: "Dự án: PROJ1"
Response: [REQUEST_MORE_INFO] - System asks for releases/deliverables
```

---

## 3-Step Setup

```
┌─────────────────────────────────────────────┐
│ STEP 1: Update .env                         │
│                                             │
│ USE_MOCK_GRAPH=true                        │
│ OPENAI_API_KEY=sk-proj-...                 │
│                                             │
│ ⏱️  30 seconds                              │
└─────────────────────────────────────────────┘
                  ↓
┌─────────────────────────────────────────────┐
│ STEP 2: Run Server                          │
│                                             │
│ python src/agent/api/server.py             │
│                                             │
│ ⏱️  Instant                                 │
└─────────────────────────────────────────────┘
                  ↓
┌─────────────────────────────────────────────┐
│ STEP 3: Run Tests                           │
│                                             │
│ Windows: test_mock_requests.bat            │
│ Python: python test_mock_flow.py           │
│                                             │
│ ⏱️  1-2 minutes                             │
└─────────────────────────────────────────────┘
```

---

## Test Flow Diagram

### Path 1: Incomplete Input
```
Input: "Dự án: PROJ1"
   ↓
Parse: project_name=PROJ1, releases=[] (empty!)
   ↓
Validate: ❌ Missing releases
   ↓
Response: REQUEST_MORE_INFO
   {
     "status": "REQUEST_MORE_INFO",
     "missing_fields": ["Releases", "Release dates", "Deliverables"],
     "prompt": "Vui lòng cung cấp..."
   }
```

### Path 2: Complete Input
```
Input: "Dự án: PROJ1\nRelease 1 (02/03): DD, Source code"
   ↓
Parse: project_name=PROJ1, releases=[Release_1]
   ↓
Validate: ✅ All fields present
   ↓
Generate Mock: PROJ1_DetailDesign.xlsx, PROJ1_SourceCode.zip
   ↓
Response: PQA Report
   {
     "overall_status": "PASS",
     "deliverables": [...]
   }
```

---

## Test Matrix

| Test | Input | Response | Status |
|------|-------|----------|--------|
| 1 | "Dự án: P1" | REQUEST_MORE_INFO | Should Ask |
| 2 | "Dự án: P2\nTime: ..." | REQUEST_MORE_INFO | Should Ask |
| 3 | Full with 1 release | PQA Report | Should Process |
| 4 | Full with 3 releases | PQA Report | Should Process |

---

## .env Checklist

```
✅ USE_MOCK_GRAPH
   ↓
   true  ← SET THIS
   
✅ OPENAI_API_KEY
   ↓
   sk-proj-...  ← SET THIS (valid key)
   
✅ SHAREPOINT_DRIVE_ID
   ↓
   [EMPTY]  ← LEAVE EMPTY
   
✅ AZURE_CLIENT_ID
   ↓
   [EMPTY]  ← LEAVE EMPTY
```

---

## Test Tools Comparison

```
┌─────────────────────┬──────────┬─────────┬──────────┐
│ Tool                │ Windows  │ Mac/Lin │ Difficulty
├─────────────────────┼──────────┼─────────┼──────────┤
│ test_mock_requests  │    ✓     │    ✓    │  Easy
│ batch (bat)         │    ✓     │    ✗    │  Very Easy
│ test_mock_flow.py   │    ✓     │    ✓    │  Easy
│ Postman             │    ✓     │    ✓    │  Medium
│ curl                │    ✓     │    ✓    │  Hard
└─────────────────────┴──────────┴─────────┴──────────┘

👉 RECOMMENDED: test_mock_requests.bat (Windows)
```

---

## Flow Decision Tree

```
                    Start Testing
                         │
                         ↓
              Is it Windows? 
                  /         \
                YES         NO
               /              \
              ↓                ↓
         test_mock_         test_mock_
         requests.bat     requests.sh
              │                │
              ↓                ↓
         [Auto 4 tests]   [Auto 4 tests]
              │                │
              └────────┬────────┘
                       ↓
                 Got Results?
                  /         \
                YES         NO
               /              \
              ↓                ↓
         ✓ Success        Run diagnostic
         (Tests Pass)     python test_mock_
                          flow.py
```

---

## Response Examples

### REQUEST_MORE_INFO (What You Want for Incomplete Input)
```json
{
  "status": "REQUEST_MORE_INFO",
  "missing_fields": [
    "Danh sách Release (MỐC RELEASE)",
    "Ngày release cho Release 1",
    "Sản phẩm bàn giao cho Release 1"
  ],
  "prompt": "ℹ️ Thông tin chưa đủ. Bạn vui lòng cung cấp thêm:\n\n  • Danh sách Release (MỐC RELEASE)\n  • Ngày release cho Release 1\n  • Sản phẩm bàn giao cho Release 1",
  "partial_spec": {
    "project_name": "PROJ1",
    "releases": [],
    "time_range": null,
    "scope": null
  }
}
```

### PQA Report (What You Want for Complete Input)
```json
{
  "overall_status": "PASS",
  "category_results": [
    {
      "category": "DD",
      "passed": true,
      "violations": []
    }
  ],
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
    },
    {
      "category": "Source",
      "files": [
        {
          "name": "PROJ1_SourceCode_v1.0.zip",
          "exists": true,
          "validation_status": "PASS"
        }
      ]
    }
  ],
  "timestamp": "2026-02-24T10:30:00Z"
}
```

---

## Common Issues & Quick Fixes

```
Problem: "Server not running"
├─ Check: Is port 8000 available?
└─ Fix: python src/agent/api/server.py

Problem: "Still getting PQA instead of REQUEST_MORE_INFO"
├─ Check: .env has USE_MOCK_GRAPH=true?
├─ Check: Did you restart server?
└─ Fix: Run python test_mock_flow.py (Test 2 - Validation)

Problem: "OPENAI_API_KEY error"
├─ Check: Key in .env?
├─ Check: Key format: sk-proj-...?
└─ Fix: Add valid key to .env and restart

Problem: "Mock files not showing"
├─ Check: Input complete?
├─ Check: USE_MOCK_GRAPH=true?
└─ Fix: Run python test_mock_flow.py (Test 3 - Mock Gen)
```

---

## Success Criteria ✅

- [ ] `.env` configured (USE_MOCK_GRAPH + OPENAI_API_KEY)
- [ ] Server running (http://localhost:8000/docs accessible)
- [ ] Test 1: Incomplete input → REQUEST_MORE_INFO
- [ ] Test 2: Incomplete with releases still asks (not processing yet)
- [ ] Test 3: Complete input → PQA Report
- [ ] Test 4: Multiple releases → All mock files generated
- [ ] Mock files match user's deliverables specification

---

## Files You Have

```
📁 Project Root
├── .env (✏️ UPDATE THIS)
│
├── 🧪 Test Files
│   ├── test_mock_requests.bat (Run this on Windows)
│   ├── test_mock_requests.sh (Run this on Mac/Linux)
│   ├── test_mock_flow.py (Run this for diagnostics)
│   └── Mock_Mode_Testing.postman_collection.json (Import to Postman)
│
├── 📚 Documentation
│   ├── QUICK_START_MOCK.md (5-min guide)
│   ├── MOCK_TESTING_GUIDE.md (Detailed)
│   ├── MOCK_MODE_COMPLETE_GUIDE.md (Full)
│   ├── SETUP_MOCK_MODE.md (This)
│   └── [This file] (Visual guide)
│
└── 📦 Code
    └── src/agent/ (Modified for interactive mode)
```

---

## Next Actions

**RIGHT NOW:**
1. Update `.env` (30 sec)
2. Run server (instant)
3. Run test (1-2 min)

**IF TESTS PASS:**
→ Interactive mode working! ✅

**IF TESTS FAIL:**
→ Run `python test_mock_flow.py` to see what's broken

---

## One-Liner Commands

```bash
# Windows: Run all tests automatically
test_mock_requests.bat

# Mac/Linux: Run all tests automatically
./test_mock_requests.sh

# Python: Run diagnostic on each component
python test_mock_flow.py

# Check config
python -c "from src.agent.config import get_settings; s=get_settings(); print('Mock:', s.use_mock_graph)"

# Check parsing
python -c "from src.agent.llm.parsers import parse_input_to_spec; print(parse_input_to_spec('Dự án: P1'))"
```

---

## Timeline

```
⏱️  00:00 - Update .env (30 sec)
⏱️  00:30 - Start server (instant)
⏱️  00:35 - Run test script (1-2 min)
⏱️  02:00 - Review results
        ├─ ✅ Tests pass → Ready!
        └─ ❌ Tests fail → Run diagnostic
```

---

## Final Checklist Before Testing

- [ ] .env updated
- [ ] Server running
- [ ] OPENAI_API_KEY valid
- [ ] Port 8000 available
- [ ] Python 3.10+
- [ ] Dependencies installed (pip install -r requirements.txt)

---

**Status**: Ready to Test  
**Next Step**: Update .env and run test script  
**Support**: Read MOCK_MODE_COMPLETE_GUIDE.md if tests fail
