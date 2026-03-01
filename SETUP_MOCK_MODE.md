# ✅ Complete Mock Mode Testing Setup

## 🎯 Giải Quyết Vấn Đề

**Vấn đề**: Khi nhập `Dự án: PROJ1`, hệ thống không hỏi thêm thông tin (REQUEST_MORE_INFO), mà trả lại PQA Report.

**Giải pháp hoàn toàn**: 
1. ✅ `.env` cập nhật để enable mock mode
2. ✅ Test scripts tự động
3. ✅ Diagnostic tools
4. ✅ Documentation chi tiết

---

## 📦 Những Gì Đã Chuẩn Bị

### 1. Configuration
- ✅ `.env` - Updated with `USE_MOCK_GRAPH=true`

### 2. Test Scripts
- **test_mock_requests.bat** - Windows (Double-click để chạy)
- **test_mock_requests.sh** - Mac/Linux (chmod +x, then ./test_mock_requests.sh)
- **test_mock_flow.py** - Python diagnostic (python test_mock_flow.py)

### 3. Postman
- **Mock_Mode_Testing.postman_collection.json** - Import vào Postman

### 4. Documentation
- **QUICK_START_MOCK.md** - 5 phút quick start
- **MOCK_TESTING_GUIDE.md** - Chi tiết scenarios
- **MOCK_MODE_COMPLETE_GUIDE.md** - Full troubleshooting

---

## 🚀 Để Bắt Đầu (3 Bước)

### Bước 1: Cập Nhật .env
```env
USE_MOCK_GRAPH=true
OPENAI_API_KEY=sk-proj-...  (thay bằng key thực)
```

### Bước 2: Chạy Server
```bash
python src/agent/api/server.py
```
Hoặc: `uvicorn src.agent.api.server:app --port 8000`

### Bước 3: Test
**Windows**: Double-click `test_mock_requests.bat`  
**Mac/Linux**: Run `./test_mock_requests.sh`  
**Or**: `python test_mock_flow.py`

---

## 📊 Expected Results

### Test 1: Incomplete Input
```bash
curl -X POST http://localhost:8000/check-release \
  -H "Content-Type: application/json" \
  -d '{"input_text": "Dự án: PROJ1"}'
```

**Response** (REQUEST_MORE_INFO):
```json
{
  "status": "REQUEST_MORE_INFO",
  "missing_fields": ["Danh sách Release", "Ngày release", "Sản phẩm bàn giao"],
  "prompt": "ℹ️ Thông tin chưa đủ. Vui lòng cung cấp...",
  "partial_spec": {"project_name": "PROJ1", "releases": []}
}
```

### Test 2: Complete Input
```bash
curl -X POST http://localhost:8000/check-release \
  -H "Content-Type: application/json" \
  -d '{"input_text": "Dự án: PROJ1\nThời gian: 01/01-30/06/2026\nRelease 1 (02/03): DD, Source code"}'
```

**Response** (PQA Report):
```json
{
  "overall_status": "PASS",
  "category_results": [{"category": "DD", "passed": true}],
  "deliverables": [
    {
      "category": "Detail Design",
      "files": [{"name": "PROJ1_DetailDesign_v1.0.xlsx"}]
    }
  ]
}
```

---

## 🔧 Testing Options

### Option 1: Windows Batch (Dễ Nhất!)
```bash
test_mock_requests.bat
```
✓ Auto-runs 4 test scenarios  
✓ Pretty formatted output  
✓ Shows what to expect

### Option 2: Python Diagnostic
```bash
python test_mock_flow.py
```
✓ Tests 5 components  
✓ Shows exact errors  
✓ Best for debugging

### Option 3: Postman GUI
```
Import: Mock_Mode_Testing.postman_collection.json
```
✓ 7 pre-configured requests  
✓ Easy to modify  
✓ Interactive flow testing

### Option 4: Manual curl
```bash
# Incomplete (should get REQUEST_MORE_INFO)
curl -X POST http://localhost:8000/check-release \
  -H "Content-Type: application/json" \
  -d '{"input_text": "Dự án: PROJ1"}'

# Complete (should get PQA Report)
curl -X POST http://localhost:8000/check-release \
  -H "Content-Type: application/json" \
  -d '{"input_text": "Dự án: PROJ1\nThời gian: 01/01-30/06/2026\nRelease 1 (02/03): DD, Source"}'
```

---

## 📋 Verification Checklist

- [ ] `.env` updated with `USE_MOCK_GRAPH=true`
- [ ] `.env` has `OPENAI_API_KEY` (valid)
- [ ] Server running on `http://localhost:8000`
- [ ] `test_mock_requests.bat` runs successfully
- [ ] Test 1 & 2 show expected responses ✓
- [ ] Mock files appear in PQA Report ✓
- [ ] Multi-turn interaction works ✓

---

## 🎯 If Tests Still Fail

### Check 1: Configuration
```bash
python -c "
from src.agent.config import get_settings
s = get_settings()
print('USE_MOCK_GRAPH:', s.use_mock_graph)
print('OPENAI_API_KEY:', 'SET' if s.openai_api_key else 'MISSING')
"
```

### Check 2: Parsing
```bash
python -c "
from src.agent.llm.parsers import parse_input_to_spec
spec = parse_input_to_spec('Dự án: PROJ1')
print('Parsed:', spec.project_name)
print('Releases:', len(spec.releases))
"
```

### Check 3: Validation
```bash
python -c "
from src.agent.llm.parsers import parse_input_to_spec
from src.agent.validation.common import validate_project_spec
spec = parse_input_to_spec('Dự án: PROJ1')
result = validate_project_spec(spec)
print('Valid:', result is None)
if result:
    print('Missing:', result.missing_fields)
"
```

### Check 4: Mock Generation
```bash
python -c "
from src.agent.sharepoint.mock_client import _generate_mock_tree_from_spec
spec = {'project_name': 'P1', 'releases': [{'name': 'R1', 'deliverables': ['DD']}]}
tree = _generate_mock_tree_from_spec('P1', spec)
print('Tree keys:', list(tree.keys())[:3])
"
```

---

## 📞 Support Files

| File | Purpose | When to Use |
|------|---------|------------|
| QUICK_START_MOCK.md | 5-min setup | Start here |
| MOCK_TESTING_GUIDE.md | Detailed scenarios | Need details |
| MOCK_MODE_COMPLETE_GUIDE.md | Full troubleshooting | Having issues |
| test_mock_requests.bat | Auto Windows tests | Windows user |
| test_mock_flow.py | Python diagnostics | Need debugging |
| Mock_Mode_Testing.postman_collection.json | GUI testing | Prefer Postman |

---

## 🚀 What Happens When Everything Works

```
You: "Dự án: PROJ1"
Bot: [REQUEST_MORE_INFO] "Vui lòng cung cấp Release info..."

You: "Release 1 (02/03): Detail Design, Source code\nRelease 2 (30/06): IT Report"
Bot: [PQA_REPORT] "✓ PASS - Mock files found and validated"
    - PROJ1_DetailDesign_v1.0.xlsx: ✓
    - PROJ1_SourceCode_v1.0.zip: ✓
    - PROJ1_IT_Report_v1.0.xlsx: ✓
```

---

## 💡 Key Points

1. **USE_MOCK_GRAPH=true** - REQUIRED for mock mode
2. **OPENAI_API_KEY** - REQUIRED for LLM parsing
3. **Mock generates files based on your input** - Not random/hash-based
4. **REQUEST_MORE_INFO flow** - Only for incomplete input
5. **Multi-turn support** - Can provide info incrementally

---

## 📝 Configuration Template (.env)

Copy this into your `.env`:

```env
# ===== MOCK MODE =====
USE_MOCK_GRAPH=true

# ===== LLM (OPENAI) =====
OPENAI_API_KEY=sk-proj-...YOUR_KEY_HERE...

# ===== SHAREPOINT (LEAVE EMPTY FOR MOCK) =====
SHAREPOINT_SITE_ID=
SHAREPOINT_DRIVE_ID=
AZURE_CLIENT_ID=
AZURE_CLIENT_SECRET=

# ===== SERVER =====
API_HOST=0.0.0.0
API_PORT=8000

# ===== LLM MODEL =====
LLM_MODEL=gpt-4o-mini
```

---

## ✨ Summary

**You have everything needed to test mock mode:**

1. ✅ Configuration guide (updated .env)
2. ✅ 3 automated test scripts
3. ✅ Postman collection
4. ✅ Complete documentation
5. ✅ Diagnostic tools
6. ✅ Troubleshooting guide

**Next step**: Run `test_mock_requests.bat` or `python test_mock_flow.py`

---

**Last Updated**: February 24, 2026  
**Status**: Complete and Ready  
**Environment**: Local Mock Mode Testing
