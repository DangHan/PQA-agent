# 🧪 Hướng Dẫn Test Interactive Mode với Mock SharePoint

## 📋 Vấn Đề Hiện Tại

Khi bạn nhập `Dự án: PROJ1`, hệ thống vẫn trả lại PQA Report thay vì hỏi thêm thông tin (REQUEST_MORE_INFO).

**Nguyên nhân**: Có thể:
1. Mock mode chưa được enable trong `.env`
2. Parse input đang sinh ra đủ thông tin (hệ thống không biết các field missing)
3. Validate chưa được gọi hoặc chưa hoạt động

---

## 🔧 Bước 1: Cập Nhật .env

Thêm hoặc cập nhật các biến sau vào `.env`:

```env
# ===== MOCK MODE (REQUIRED) =====
USE_MOCK_GRAPH=true

# ===== SHAREPOINT CONFIG (để trống khi dùng mock) =====
SHAREPOINT_SITE_ID=
SHAREPOINT_DRIVE_ID=
AZURE_CLIENT_ID=
AZURE_CLIENT_SECRET=

# ===== LLM (OpenAI) =====
OPENAI_API_KEY=sk-...  # Thay bằng key thực
LLM_MODEL=gpt-4o-mini

# ===== SERVER =====
API_HOST=0.0.0.0
API_PORT=8000
```

**📌 Quan trọng:**
- `USE_MOCK_GRAPH=true` bắt buộc để sử dụng mock mode
- Để `.env` các biến SharePoint trống hoặc không đặt (mock sẽ được dùng)
- `OPENAI_API_KEY` cần có để LLM parse input (hoặc dùng Azure OpenAI)

---

## 🚀 Bước 2: Chạy Server

```bash
# Lựa chọn 1: Dùng Python trực tiếp
python src/agent/api/server.py

# Hoặc Lựa chọn 2: Dùng uvicorn
uvicorn src.agent.api.server:app --host 0.0.0.0 --port 8000 --reload

# Hoặc Lựa chọn 3: Dùng uv (nếu project dùng uv)
uv run uvicorn src.agent.api.server:app --port 8000 --reload
```

**Kiểm tra:** Server đang chạy ở `http://localhost:8000`

---

## 🧪 Bước 3: Test Scenarios

### Test 1: Input Không Đủ → REQUEST_MORE_INFO

```bash
curl -X POST http://localhost:8000/check-release \
  -H "Content-Type: application/json" \
  -d '{
    "input_text": "Dự án: PROJ1"
  }'
```

**Kỳ vọng: Phản hồi REQUEST_MORE_INFO**
```json
{
  "status": "REQUEST_MORE_INFO",
  "missing_fields": [
    "Danh sách Release (MỐC RELEASE)",
    "Ngày release cho Release 1",
    "Sản phẩm bàn giao cho Release 1"
  ],
  "prompt": "ℹ️ Thông tin chưa đủ. Bạn vui lòng cung cấp thêm:\n\n  • Danh sách Release (MỐC RELEASE)\n  • ...",
  "partial_spec": {
    "project_name": "PROJ1",
    "releases": [],
    "time_range": null,
    "scope": null
  }
}
```

---

### Test 2: Input Đủ → PQA Report

```bash
curl -X POST http://localhost:8000/check-release \
  -H "Content-Type: application/json" \
  -d '{
    "input_text": "Dự án: PROJ1\nThời gian: 01/01/2026 - 30/06/2026\nRelease 1 - Ngày: 02/03/2026\nSản phẩm: Detail Design, Source code"
  }'
```

**Kỳ vọng: Phản hồi PQA Report với mock files**
```json
{
  "overall_status": "PASS",
  "category_results": [
    {
      "category": "DD",
      "passed": true,
      "violations": []
    },
    ...
  ],
  "timestamp": "2026-02-24T..."
}
```

---

### Test 3: Input Từng Bước (Multi-Turn)

**Lần 1: Chỉ project name**
```bash
curl -X POST http://localhost:8000/check-release \
  -H "Content-Type: application/json" \
  -d '{"input_text": "Dự án: PROJ2"}'
```

Response:
```json
{
  "status": "REQUEST_MORE_INFO",
  "missing_fields": ["Danh sách Release (MỐC RELEASE)", ...],
  "partial_spec": {"project_name": "PROJ2", "releases": []}
}
```

**Lần 2: Thêm Release info**
```bash
curl -X POST http://localhost:8000/check-release \
  -H "Content-Type: application/json" \
  -d '{
    "input_text": "Dự án: PROJ2\nThời gian: 01/01 - 30/06/2026\nRelease 1 - 02/03/2026\nDeliverables: DD, Source code\nRelease 2 - 30/06/2026\nDeliverables: IT Report"
  }'
```

Response:
```json
{
  "overall_status": "PASS",
  "category_results": [...],
  ...
}
```

---

## 🔍 Debugging: Nếu Vẫn Không Hoạt Động

### 1. Kiểm tra parse_input_to_spec()

```bash
# Test LLM parsing (manual test)
python -c "
from src.agent.llm.parsers import parse_input_to_spec
spec = parse_input_to_spec('Dự án: PROJ1')
print('Parsed spec:', spec)
print('Releases:', spec.releases)
"
```

**Nếu releases list trống → Validation sẽ trigger REQUEST_MORE_INFO** ✓

---

### 2. Kiểm tra validate_project_spec()

```bash
python -c "
from src.agent.llm.parsers import parse_input_to_spec
from src.agent.validation.common import validate_project_spec

spec = parse_input_to_spec('Dự án: PROJ1')
result = validate_project_spec(spec)
print('Validation result:', result)
if result:
    print('Missing fields:', result.missing_fields)
"
```

**Expected:** result không None, missing_fields có items ✓

---

### 3. Kiểm tra Mock Mode Enable

```bash
python -c "
from src.agent.config import get_settings
settings = get_settings()
print('USE_MOCK_GRAPH:', settings.use_mock_graph)
print('SHAREPOINT_DRIVE_ID:', settings.sharepoint_drive_id)
"
```

**Expected:**
```
USE_MOCK_GRAPH: True
SHAREPOINT_DRIVE_ID: None or ''
```

---

### 4. Kiểm tra Workflow Build

```bash
python -c "
from src.agent.graph.workflow import get_workflow
w = get_workflow()
print('Workflow nodes:', list(w.nodes.keys()))
print('Workflow edges:', list(w.edges))
"
```

**Expected:** Phải có nodes:
- `receive_input`
- `parse_input_llm`
- `check_if_spec_complete`
- `request_more_info_node`
- `traverse_sharepoint`
- Conditional edges kết nối đúng

---

## 📊 Expected Mock Files

Khi input đủ, mock sẽ generate files match với deliverables bạn chỉ định:

```
Deliverables/
  PROJ1/
    Release_1/
      ├ PROJ1_DetailDesign_v1.0.xlsx (nếu user nói "Detail Design")
      ├ PROJ1_SourceCode_v1.0.zip (nếu user nói "Source code")
      ├ PROJ1_DBDesign_v1.0.xlsx (nếu user nói "DB Design")
      └ ...
    Release_2/
      ├ PROJ1_IT_Report_v1.0.xlsx (nếu user nói "IT Report")
      ├ PROJ1_ST_Report_v1.0.xlsx (nếu user nói "ST Report")
      └ ...
```

---

## 📝 Checklist: .env Configuration

Tạo file `.env` hoặc cập nhật với:

```env
# ✅ MUST SET
USE_MOCK_GRAPH=true
OPENAI_API_KEY=sk-proj-...

# ✅ SHOULD LEAVE EMPTY (mock mode)
SHAREPOINT_SITE_ID=
SHAREPOINT_DRIVE_ID=
AZURE_CLIENT_ID=
AZURE_CLIENT_SECRET=

# ✅ OPTIONAL (defaults ok)
LLM_MODEL=gpt-4o-mini
API_HOST=0.0.0.0
API_PORT=8000
```

---

## 🎯 Test Checklist

- [ ] `.env` có `USE_MOCK_GRAPH=true`
- [ ] `.env` có `OPENAI_API_KEY` hợp lệ
- [ ] Server chạy trên port 8000
- [ ] Test 1: `Dự án: PROJ1` → nhận REQUEST_MORE_INFO
- [ ] Test 2: Full input → nhận PQA Report
- [ ] Test 3: Mock files hiển thị trong report

---

## 🚨 Troubleshooting

### Issue: "VALIDATION_ERROR" thay vì "REQUEST_MORE_INFO"

**Nguyên nhân**: Code cũ vẫn còn  
**Giải pháp**:
```bash
git diff src/agent/validation/common.py  # Kiểm tra có RequestMoreInfoResponse chưa
```

### Issue: Parse không chính xác (releases trống)

**Kiểm tra**: LLM prompt trong parsers.py  
**Test**: 
```bash
python -c "from src.agent.llm.parsers import parse_input_to_spec; print(parse_input_to_spec('Dự án: P1\nNgày: 01/01-30/06/2026\nRelease 1 (02/03): DD'))"
```

### Issue: Mock files không generate

**Kiểm tra**: 
```bash
python -c "
from src.agent.sharepoint.mock_client import _generate_mock_tree_from_spec
spec = {'project_name': 'P1', 'releases': [{'name': 'R1', 'deliverables': ['Detail Design']}]}
tree = _generate_mock_tree_from_spec('P1', spec)
print(tree)
"
```

---

## 💡 Tips

1. **Dùng Postman hoặc VSCode REST Client** cho requests dễ dàng hơn curl
2. **Check server logs** để thấy parsing output
3. **Thêm debug prints** trong parse_input_to_spec() để xem LLM trả gì
4. **Test incremental**: Thêm từng field tại một time để xem khi nào validation pass

---

## 📌 Summary

**Để test mock mode:**

1. ✅ Cập nhật `.env`: `USE_MOCK_GRAPH=true` + `OPENAI_API_KEY`
2. ✅ Chạy server: `python src/agent/api/server.py`
3. ✅ Test incomplete input → nhận REQUEST_MORE_INFO
4. ✅ Test complete input → nhận PQA Report với mock files

**Nếu vẫn không được**: Chạy debug scripts ở phần Troubleshooting để tìm exact point bị lỗi.
