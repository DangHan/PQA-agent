# 🚀 Quick Start: Mock Mode Testing

## 📌 Tóm Tắt Vấn Đề

**Bạn gặp**: Khi nhập `Dự án: PROJ1`, hệ thống vẫn trả lại PQA Report thay vì hỏi thêm thông tin.

**Nguyên nhân**: Cần enable mock mode và cấu hình `.env` đúng.

---

## ✅ Bước 1: Cập Nhật .env

Mở file `.env` và thêm/cập nhật:

```env
# ✅ BẮTBUỘC
USE_MOCK_GRAPH=true
OPENAI_API_KEY=sk-proj-...  (thay bằng key thực)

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

**Kiểm tra**: Mở file `.env` ở project root, xem có `USE_MOCK_GRAPH=true` chưa.

---

## 🚀 Bước 2: Chạy Server

**Cách 1: Python trực tiếp**
```bash
python src/agent/api/server.py
```

**Cách 2: Uvicorn**
```bash
uvicorn src.agent.api.server:app --host 0.0.0.0 --port 8000 --reload
```

**Cách 3: uv (nếu project dùng uv)**
```bash
uv run uvicorn src.agent.api.server:app --port 8000 --reload
```

📌 **Kết quả**: Server chạy ở `http://localhost:8000`

---

## 🧪 Bước 3: Test

### Option A: Dùng Batch Script (Windows - Dễ nhất!)

Double-click: **`test_mock_requests.bat`**

```bash
REM File này sẽ tự động test 4 scenarios
```

### Option B: Dùng Shell Script (macOS/Linux)

```bash
chmod +x test_mock_requests.sh
./test_mock_requests.sh
```

### Option C: Manual curl

**Test 1: Incomplete input (nên nhận REQUEST_MORE_INFO)**
```bash
curl -X POST http://localhost:8000/check-release \
  -H "Content-Type: application/json" \
  -d '{"input_text": "Dự án: PROJ1"}'
```

**Kỳ vọng**: 
```json
{
  "status": "REQUEST_MORE_INFO",
  "missing_fields": [...],
  "prompt": "..."
}
```

**Test 2: Complete input (nên nhận PQA Report)**
```bash
curl -X POST http://localhost:8000/check-release \
  -H "Content-Type: application/json" \
  -d '{"input_text": "Dự án: PROJ1\nThời gian: 01/01/2026 - 30/06/2026\nRelease 1 (02/03/2026): Detail Design, Source code"}'
```

**Kỳ vọng**:
```json
{
  "overall_status": "PASS",
  "category_results": [...],
  "timestamp": "..."
}
```

---

## 🔍 Debugging: Nếu Vẫn Không Hoạt Động

### Chạy Diagnostic Script

```bash
python test_mock_flow.py
```

Này sẽ test từng component:
1. ✓ Parse input to spec
2. ✓ Validate project spec  
3. ✓ Mock tree generation
4. ✓ Configuration check
5. ✓ Workflow execution

---

## 📊 Dự Kiến Kết Quả

### Test 1: `Dự án: PROJ1` → **REQUEST_MORE_INFO**

```
status: "REQUEST_MORE_INFO"
missing_fields: [
  "Danh sách Release (MỐC RELEASE)",
  "Ngày release cho Release 1",
  "Sản phẩm bàn giao cho Release 1"
]
prompt: "ℹ️ Thông tin chưa đủ. Bạn vui lòng cung cấp thêm..."
```

### Test 2: Complete input → **PQA Report**

```
overall_status: "PASS"
category_results: [
  {
    "category": "DD",
    "passed": true,
    "violations": []
  },
  ...
]
deliverables: [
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
  ...
]
```

---

## 🎯 Checklist

- [ ] `.env` có `USE_MOCK_GRAPH=true`
- [ ] `.env` có `OPENAI_API_KEY` (hợp lệ)
- [ ] Server chạy trên port 8000
- [ ] Test 1: `Dự án: PROJ1` → nhận REQUEST_MORE_INFO ✓
- [ ] Test 2: Full input → nhận PQA Report ✓
- [ ] Mock files hiển thị trong category_results ✓

---

## 📝 Chi Tiết: Cách Hoạt Động

### Flow: Incomplete Input

```
Nhập: "Dự án: PROJ1"
  ↓
LLM parse input
  ↓
Tìm được: project_name="PROJ1", releases=[] (trống!)
  ↓
Validate: "Missing releases list"
  ↓
Trả lại: REQUEST_MORE_INFO (hỏi thêm)
  ↓
User thêm release info
  ↓
Lặp lại cho đến khi đủ
```

### Flow: Complete Input

```
Nhập: Full project spec with releases & deliverables
  ↓
LLM parse input
  ↓
Validate: ✓ All fields present
  ↓
Traverse mock SharePoint
  ↓
Mock generates files matching user's deliverables
  ↓
Run validation checks
  ↓
Trả lại: PQA Report
```

---

## 🔧 Nếu Gặp Lỗi

### "Server not running"
→ Chạy: `python src/agent/api/server.py`

### "OPENAI_API_KEY missing"
→ Cập nhật `.env` với key hợp lệ

### "Mock files not generated"
→ Chạy: `python test_mock_flow.py` để check mock generation

### "Still getting PQA Report instead of REQUEST_MORE_INFO"
→ Chạy: `python test_mock_flow.py` Test 2 (Validation)

---

## 📚 Documentation Files

Nếu cần chi tiết hơn:
- **MOCK_TESTING_GUIDE.md** - Hướng dẫn chi tiết
- **INTERACTIVE_MODE_GUIDE.md** - Architecture
- **IMPLEMENTATION_SUMMARY.md** - Tổng quan thay đổi

---

## 💡 Tips

1. **Dùng Postman**: Import curl commands dễ dàng
2. **Dùng VSCode REST Client**: Extension tiện lợi
3. **Check logs**: Mở terminal chạy server để xem debug output
4. **Test incremental**: Thêm từng field để thấy khi nào validation pass

---

## ✨ Expected Behavior After Fix

```
User: "Dự án: PROJ1"
Bot:  "REQUEST_MORE_INFO - Vui lòng cung cấp Release info..."

User: "Release 1 (02/03/2026): Detail Design, Source code"
Bot:  "REQUEST_MORE_INFO - Vui lòng cung cấp thêm: Ngày release cho Release 2..."

User: "Release 2 (30/06/2026): IT Report"
Bot:  "PQA Report - ✓ PASS"
```

---

**Status**: Ready to test  
**Next Step**: Run test_mock_requests.bat (Windows) or test_mock_requests.sh (Mac/Linux)
