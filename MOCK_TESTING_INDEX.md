# 📚 Mock Mode Testing - Resources Index

## 🎯 Start Here

### Quick Links (By Time Available)

| Time | Resource | Link |
|------|----------|------|
| **2 min** | Visual guide | [VISUAL_QUICK_GUIDE.md](VISUAL_QUICK_GUIDE.md) |
| **5 min** | Quick start | [QUICK_START_MOCK.md](QUICK_START_MOCK.md) |
| **15 min** | Complete guide | [MOCK_MODE_COMPLETE_GUIDE.md](MOCK_MODE_COMPLETE_GUIDE.md) |
| **Detailed** | Full testing | [MOCK_TESTING_GUIDE.md](MOCK_TESTING_GUIDE.md) |

---

## 🧪 Testing Tools (Choose One)

### For Windows Users (Easiest!)
```bash
# Just double-click this file
test_mock_requests.bat
```
- ✅ Runs 4 automatic tests
- ✅ Shows expected responses
- ✅ No manual curl needed

### For Mac/Linux Users
```bash
# Run this command
./test_mock_requests.sh
```
- ✅ Runs 4 automatic tests
- ✅ Pretty formatted output
- ✅ Shell script version

### For Detailed Diagnostics
```bash
# Run this Python script
python test_mock_flow.py
```
- ✅ Tests 5 components
- ✅ Shows exact errors
- ✅ Best for debugging

### For Postman Users
```
Import file: Mock_Mode_Testing.postman_collection.json
```
- ✅ 7 pre-configured requests
- ✅ Interactive flow testing
- ✅ GUI-based testing

### For Manual Testing
```bash
# Incomplete input
curl -X POST http://localhost:8000/check-release \
  -H "Content-Type: application/json" \
  -d '{"input_text": "Dự án: PROJ1"}'

# Complete input
curl -X POST http://localhost:8000/check-release \
  -H "Content-Type: application/json" \
  -d '{"input_text": "Dự án: PROJ1\nThời gian: 01/01-30/06/2026\nRelease 1 (02/03): DD, Source"}'
```

---

## 🚀 Setup Steps

### Step 1: Configure (.env)
```env
USE_MOCK_GRAPH=true
OPENAI_API_KEY=sk-proj-...
SHAREPOINT_DRIVE_ID=
AZURE_CLIENT_ID=
```

### Step 2: Start Server
```bash
python src/agent/api/server.py
# or
uvicorn src.agent.api.server:app --port 8000
```

### Step 3: Run Tests
- **Windows**: `test_mock_requests.bat`
- **Mac/Linux**: `./test_mock_requests.sh`
- **Python**: `python test_mock_flow.py`

---

## 📊 Documentation Files

### Overview & Setup
| File | Purpose | Best For |
|------|---------|----------|
| [SETUP_MOCK_MODE.md](SETUP_MOCK_MODE.md) | Complete setup overview | Getting started |
| [VISUAL_QUICK_GUIDE.md](VISUAL_QUICK_GUIDE.md) | Visual diagrams & flows | Visual learners |
| [QUICK_START_MOCK.md](QUICK_START_MOCK.md) | 5-minute quick start | Impatient people :) |

### Testing & Debugging
| File | Purpose | Best For |
|------|---------|----------|
| [MOCK_TESTING_GUIDE.md](MOCK_TESTING_GUIDE.md) | Detailed test scenarios | Comprehensive testing |
| [MOCK_MODE_COMPLETE_GUIDE.md](MOCK_MODE_COMPLETE_GUIDE.md) | Full with troubleshooting | When tests fail |

### Reference & Architecture
| File | Purpose | Best For |
|------|---------|----------|
| [INTERACTIVE_MODE_GUIDE.md](INTERACTIVE_MODE_GUIDE.md) | Architecture details | Understanding internals |
| [IMPLEMENTATION_SUMMARY.md](IMPLEMENTATION_SUMMARY.md) | What was changed | Code review |

---

## 🧪 Test Files

### Automated Testing
```
test_mock_requests.bat       Windows batch script (auto 4 tests)
test_mock_requests.sh        Shell script (auto 4 tests)
```

### Python Diagnostic
```
test_mock_flow.py            Detailed component testing
```

### Postman Collection
```
Mock_Mode_Testing.postman_collection.json
```

---

## ✅ Expected Test Results

### Test 1: Incomplete (Only Project Name)
```json
{
  "status": "REQUEST_MORE_INFO",
  "missing_fields": ["Danh sách Release", "Ngày release", "Sản phẩm bàn giao"],
  "prompt": "ℹ️ Thông tin chưa đủ..."
}
```

### Test 2: Complete (With Releases & Deliverables)
```json
{
  "overall_status": "PASS",
  "category_results": [...],
  "deliverables": [
    {
      "category": "Detail Design",
      "files": [{"name": "PROJ1_DetailDesign_v1.0.xlsx"}]
    }
  ]
}
```

---

## 🎯 Success Criteria

- ✅ Test 1, 2: Show REQUEST_MORE_INFO (incomplete input)
- ✅ Test 3, 4: Show PQA Report (complete input)
- ✅ Mock files generated match user deliverables
- ✅ Multi-turn interaction works
- ✅ No errors in server logs

---

## 🔍 Troubleshooting Flow

```
Tests Failed?
    ↓
Read: MOCK_MODE_COMPLETE_GUIDE.md (Troubleshooting section)
    ↓
Run: python test_mock_flow.py
    ↓
    ├─ Component X failed?
    │  └─ Check in MOCK_TESTING_GUIDE.md (Debug section for X)
    │
    └─ All pass? 
       └─ Server configuration issue
          └─ Check .env and restart server
```

---

## 📋 Configuration Checklist

```
.env File Checklist:
  ☐ USE_MOCK_GRAPH=true
  ☐ OPENAI_API_KEY=sk-proj-... (valid key)
  ☐ SHAREPOINT_DRIVE_ID= (empty)
  ☐ AZURE_CLIENT_ID= (empty)
  ☐ LLM_MODEL=gpt-4o-mini
  ☐ API_PORT=8000

Server Setup:
  ☐ Server running on :8000
  ☐ http://localhost:8000/docs accessible
  ☐ No errors in server logs

Test Setup:
  ☐ test_mock_requests.bat/sh executable
  ☐ test_mock_flow.py exists
  ☐ Postman collection ready
```

---

## 🚨 Common Issues Quick Fix

| Issue | Fix | Details |
|-------|-----|---------|
| "Server not running" | `python src/agent/api/server.py` | [Setup section](SETUP_MOCK_MODE.md#-setup-steps) |
| "Still getting PQA" | Check USE_MOCK_GRAPH=true | [Config section](SETUP_MOCK_MODE.md#-configuration-checklist) |
| "OPENAI_API_KEY error" | Add valid key to .env | [.env section](SETUP_MOCK_MODE.md#configuration) |
| "Mock files missing" | Run diagnostic | `python test_mock_flow.py` |
| "Parse fails" | Check OPENAI_API_KEY | [Troubleshooting](MOCK_MODE_COMPLETE_GUIDE.md#-troubleshooting) |

---

## 🎓 Learning Path

**For Quick Testing:**
1. Read: [VISUAL_QUICK_GUIDE.md](VISUAL_QUICK_GUIDE.md) (2 min)
2. Run: `test_mock_requests.bat` (Windows)
3. Done! ✅

**For Thorough Testing:**
1. Read: [MOCK_MODE_COMPLETE_GUIDE.md](MOCK_MODE_COMPLETE_GUIDE.md)
2. Run: `python test_mock_flow.py`
3. Import: Postman collection
4. Test each scenario manually
5. Verify mock generation

**For Understanding:**
1. Read: [INTERACTIVE_MODE_GUIDE.md](INTERACTIVE_MODE_GUIDE.md)
2. Read: [IMPLEMENTATION_SUMMARY.md](IMPLEMENTATION_SUMMARY.md)
3. Review: Modified code files
4. Run diagnostic to see it in action

---

## 📞 Support Resources

### If Stuck
1. Check: [MOCK_MODE_COMPLETE_GUIDE.md](MOCK_MODE_COMPLETE_GUIDE.md#-troubleshooting)
2. Run: `python test_mock_flow.py`
3. Review: Server logs (terminal where server runs)

### If Have Questions
- Architecture? → [INTERACTIVE_MODE_GUIDE.md](INTERACTIVE_MODE_GUIDE.md)
- Changes made? → [IMPLEMENTATION_SUMMARY.md](IMPLEMENTATION_SUMMARY.md)
- Testing details? → [MOCK_TESTING_GUIDE.md](MOCK_TESTING_GUIDE.md)

---

## 📈 Next Steps After Testing

**After tests pass:**
1. ✅ Verify mock generation matches user input
2. ✅ Test multi-turn interaction
3. ✅ Check mock files in responses
4. ✅ Review server logs for no errors

**Then:**
1. Update UI to handle REQUEST_MORE_INFO
2. Add logging for conversation tracking
3. Test in real chat interface
4. Deploy to production

---

## 🎯 TL;DR (Too Long; Didn't Read)

```
1. Update .env: USE_MOCK_GRAPH=true + OPENAI_API_KEY
2. Run: python src/agent/api/server.py
3. Test: test_mock_requests.bat (Windows)
4. Expect:
   - Incomplete input → REQUEST_MORE_INFO
   - Complete input → PQA Report
5. Done! ✅
```

---

## 📚 Full Documentation Tree

```
Documentation/
├── Quick References
│   ├── VISUAL_QUICK_GUIDE.md (visual flows, 2 min)
│   ├── QUICK_START_MOCK.md (5 min setup)
│   └── SETUP_MOCK_MODE.md (complete overview)
│
├── Testing Guides
│   ├── MOCK_TESTING_GUIDE.md (detailed scenarios)
│   └── MOCK_MODE_COMPLETE_GUIDE.md (with troubleshooting)
│
├── Architecture & Implementation
│   ├── INTERACTIVE_MODE_GUIDE.md (technical details)
│   ├── IMPLEMENTATION_SUMMARY.md (what changed)
│   └── IMPLEMENTATION_CHECKLIST.md (verification)
│
└── This File
    └── MOCK_TESTING_INDEX.md (you are here)
```

---

## 🚀 Ready? Start With

### Option A (5 minutes)
→ Read [QUICK_START_MOCK.md](QUICK_START_MOCK.md)  
→ Run `test_mock_requests.bat`

### Option B (15 minutes)
→ Read [MOCK_MODE_COMPLETE_GUIDE.md](MOCK_MODE_COMPLETE_GUIDE.md)  
→ Run `python test_mock_flow.py`

### Option C (Visual Learner)
→ Read [VISUAL_QUICK_GUIDE.md](VISUAL_QUICK_GUIDE.md)  
→ Import Postman collection  
→ Test interactively

---

**Status**: All Resources Ready ✅  
**Choose Your Path**: Quick / Complete / Visual  
**Time to Test**: 5-15 minutes
