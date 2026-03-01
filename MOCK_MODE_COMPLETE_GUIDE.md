# 📊 Mock Mode Testing - Complete Guide

## 🎯 Tóm Tắt

Để test interactive mode với mock SharePoint, bạn cần:

1. **Enable mock mode** → Cập nhật `.env`
2. **Chạy server** → Python, uvicorn, hoặc uv
3. **Test API** → Dùng test script hoặc Postman
4. **Verify flow** → Check REQUEST_MORE_INFO vs PQA Report

---

## 📋 Environment Variables Cần Cập Nhật

### `.env` File (Project Root)

```env
# ✅ BẮTBUỘC
USE_MOCK_GRAPH=true

# ✅ LLM Setup (BẮTBUỘC)
OPENAI_API_KEY=sk-proj-...  # Thay bằng key hợp lệ

# ✅ NÊN ĐỂ TRỐNG (khi dùng mock)
SHAREPOINT_SITE_ID=
SHAREPOINT_DRIVE_ID=
AZURE_CLIENT_ID=
AZURE_CLIENT_SECRET=

# ✅ OPTIONAL (mặc định ok)
LLM_MODEL=gpt-4o-mini
API_HOST=0.0.0.0
API_PORT=8000
```

### Giải Thích

| Biến | Giá Trị | Lý Do |
|------|---------|-------|
| `USE_MOCK_GRAPH` | `true` | Enable mock SharePoint |
| `OPENAI_API_KEY` | Valid key | LLM parse input |
| `SHAREPOINT_DRIVE_ID` | Empty | Bỏ qua real SharePoint |
| `AZURE_CLIENT_ID` | Empty | Bỏ qua real Azure auth |

---

## 🚀 Chạy Server

### Cách 1: Python Direct (Đơn Giản Nhất)
```bash
python src/agent/api/server.py
```

### Cách 2: Uvicorn
```bash
uvicorn src.agent.api.server:app --host 0.0.0.0 --port 8000 --reload
```

### Cách 3: UV (nếu project dùng uv)
```bash
uv run uvicorn src.agent.api.server:app --port 8000 --reload
```

**Verify**: Mở `http://localhost:8000/docs` → Should see Swagger UI

---

## 🧪 Testing Tools

### Option 1: Batch Script (Windows - Dễ Nhất!)
```bash
# Double-click or run
test_mock_requests.bat
```
✓ Auto test 4 scenarios  
✓ Pretty output  
✓ Clear instructions

### Option 2: Python Diagnostic
```bash
python test_mock_flow.py
```
✓ Test từng component  
✓ Show detailed output  
✓ Help identify issues

### Option 3: Postman Collection
```bash
# Import vào Postman
Mock_Mode_Testing.postman_collection.json
```
✓ 7 test cases  
✓ Interactive flow  
✓ GUI friendly

### Option 4: Manual curl

**Test incomplete:**
```bash
curl -X POST http://localhost:8000/check-release \
  -H "Content-Type: application/json" \
  -d '{"input_text": "Dự án: PROJ1"}'
```

**Test complete:**
```bash
curl -X POST http://localhost:8000/check-release \
  -H "Content-Type: application/json" \
  -d '{"input_text": "Dự án: PROJ1\nThời gian: 01/01 - 30/06/2026\nRelease 1 (02/03): Detail Design, Source code"}'
```

---

## ✅ Expected Test Results

### Test 1: Incomplete Input
**Input**: `Dự án: PROJ1`  
**Expected Response**: `REQUEST_MORE_INFO`  
**Missing Fields**: `["Danh sách Release", "Ngày release", "Sản phẩm bàn giao"]`

```json
{
  "status": "REQUEST_MORE_INFO",
  "missing_fields": [...],
  "prompt": "ℹ️ Thông tin chưa đủ...",
  "partial_spec": {
    "project_name": "PROJ1",
    "releases": []
  }
}
```

### Test 2: Complete Input
**Input**: Full project spec with releases + deliverables  
**Expected Response**: `PQA Report`  
**Status**: `PASS` (if validation successful)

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
    }
  ]
}
```

---

## 🔍 Troubleshooting

### Problem: "Server not running on localhost:8000"

**Solution**:
```bash
# Check if server is running
# If not, run one of:
python src/agent/api/server.py
# or
uvicorn src.agent.api.server:app --port 8000
```

---

### Problem: "REQUEST_MORE_INFO not returned (still getting PQA Report)"

**Diagnostic**:
```bash
python test_mock_flow.py
```

**Check**:
1. Test 2 output (validation) → should show "missing_fields"
2. `.env` → should have `USE_MOCK_GRAPH=true`
3. Server logs → look for errors

**Solutions**:
- Ensure `USE_MOCK_GRAPH=true` in `.env`
- Restart server after updating `.env`
- Check if LLM parsing is working (Test 1 in test_mock_flow.py)

---

### Problem: "Mock files not generated / Parse fails"

**Diagnostic**:
```bash
python test_mock_flow.py
```

**Check**:
- Test 1: Parse working? (should show releases)
- Test 3: Mock generation working?
- Test 4: Config enabled?

**Solutions**:
- Check `OPENAI_API_KEY` in `.env` (must be valid)
- Check server logs for parsing errors
- Try simpler input: "Dự án: TEST\nRelease 1 (01/01): Test"

---

### Problem: "OPENAI_API_KEY missing / invalid"

**Solution**:
1. Get key from OpenAI: https://platform.openai.com/account/api-keys
2. Update `.env`:
   ```env
   OPENAI_API_KEY=sk-proj-...
   ```
3. Restart server

---

## 📊 Test Flow Diagram

```
┌─────────────────────────────────────┐
│  User Input (Vietnamese text)       │
└──────────────┬──────────────────────┘
               │
               ↓
        ┌──────────────────────────────────┐
        │  LLM Parse to ProjectSpec        │
        │  (extract: project_name, releases)
        └──────────────┬───────────────────┘
                       │
                       ↓
        ┌──────────────────────────────────┐
        │  Validate ProjectSpec            │
        │  (check required fields)         │
        └──────────────┬───────────────────┘
                       │
         ┌─────────────┴──────────────┐
         │                            │
         ↓                            ↓
   ✗ Missing info          ✓ Complete
   (needs_user_input=T)    (needs_user_input=F)
         │                            │
         ↓                            ↓
   REQUEST_MORE_INFO         Continue Processing
   (ask user)                      │
         │                        │
         │                        ↓
         │            ┌──────────────────────────┐
         │            │ Traverse Mock SharePoint │
         │            │ (generate mock files)    │
         │            └──────────┬───────────────┘
         │                       │
         │                       ↓
         │            ┌──────────────────────────┐
         │            │ Run Validation Checks    │
         │            │ (DD, Source, Reports...)│
         │            └──────────┬───────────────┘
         │                       │
         └──────────┬────────────┘
                    │
                    ↓
        ┌──────────────────────────┐
        │  Return Response         │
        │  (REQUEST_MORE_INFO      │
        │   or PQA Report)         │
        └──────────────────────────┘
```

---

## 📁 Files Created for Testing

1. **test_mock_requests.bat** - Windows batch script (auto 4 tests)
2. **test_mock_requests.sh** - Shell script for Mac/Linux
3. **test_mock_flow.py** - Python diagnostic (5 detailed tests)
4. **Mock_Mode_Testing.postman_collection.json** - Postman collection
5. **QUICK_START_MOCK.md** - Quick start guide
6. **MOCK_TESTING_GUIDE.md** - Detailed testing guide

---

## 🎯 Quick Checklist

- [ ] `.env` has `USE_MOCK_GRAPH=true`
- [ ] `.env` has valid `OPENAI_API_KEY`
- [ ] Server running on `:8000`
- [ ] Test 1 incomplete input → REQUEST_MORE_INFO ✓
- [ ] Test 2 complete input → PQA Report ✓
- [ ] Mock files listed in response ✓
- [ ] Multi-turn dialog working ✓

---

## 💡 Tips

1. **Use Postman** for easier request management
2. **Check server logs** while testing (see parse/validation output)
3. **Run diagnostic** if anything fails: `python test_mock_flow.py`
4. **Restart server** after any `.env` changes
5. **Test incrementally** - add one field at a time

---

## 🚀 Next Steps After Verification

Once tests pass:

1. **Update SharePoint Web Part** - Show REQUEST_MORE_INFO prompts in UI
2. **Add logging** - Track conversations
3. **Database integration** - Store conversation history
4. **Analytics** - Track missing field patterns
5. **Error recovery** - Handle edge cases

---

## 📞 Support

If tests fail:
1. Run: `python test_mock_flow.py` (shows which component fails)
2. Check: Server logs (parse/validation output)
3. Review: `.env` configuration
4. Verify: OPENAI_API_KEY validity

---

**Status**: Ready to Test  
**Environment**: Local Mock Mode  
**Expected**: REQUEST_MORE_INFO on incomplete, PQA Report on complete  

Run: `test_mock_requests.bat` (Windows) or `python test_mock_flow.py`
