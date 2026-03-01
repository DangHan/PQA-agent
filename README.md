# PQA SharePoint Agent (Phase 1)

AI Agent hỗ trợ PQA tự động kiểm tra sản phẩm release trên SharePoint theo input chuẩn: duyệt Deliverables, kiểm tra commit time, DD/Source/IT-ST/User Guide/Release Note, gửi email cảnh báo khi vi phạm.

## Yêu cầu

- Python 3.10+
- [uv](https://docs.astral.sh/uv/) (khuyến nghị) hoặc pip
- Azure App Registration (Microsoft Graph) với quyền `Sites.Read.All`, `Files.Read.All`, `Mail.Send` khi chạy với SharePoint thật
- OpenAI API key (hoặc bỏ trống để dùng fallback parse không LLM)

## Cài đặt và chạy với uv

```bash
cd c:\Users\USER\Documents\AI-agent
uv sync
```

Copy cấu hình và chạy API:

```bash
copy config.example.env .env
# Chỉnh .env nếu cần (AZURE_*, OPENAI_API_KEY, SHAREPOINT_DRIVE_ID, ...)

uv run pqa-agent
```

Hoặc chạy module trực tiếp:

```bash
uv run python -m agent.main
```

Server chạy tại `http://localhost:8000`.

- **API docs:** http://localhost:8000/docs  
- **Giao diện chat:** http://localhost:8000/chat  
- **Mock SharePoint (demo):** http://localhost:8000/mock-sharepoint  

## Cài đặt với pip (không dùng uv)

```bash
python -m pip install -r requirements.txt
# Chạy: set PYTHONPATH=src  rồi  python -m agent.main
```

## Chạy test nhanh (demo mode)

```bash
uv run python tests/test_demo.py
# Hoặc (không uv): set PYTHONPATH=src  rồi  python tests/test_demo.py
```

## Chế độ demo (Mock SharePoint – không cần Azure/Graph)

Khi **không** set `AZURE_CLIENT_ID` / `SHAREPOINT_DRIVE_ID` (hoặc set `USE_MOCK_GRAPH=true`), agent dùng **Mock Microsoft Graph / SharePoint**:

- **Mock SharePoint:** Trả về cấu trúc thư mục và file mẫu (Deliverables > DEMOPROJ > Release_1, Release_2, Release_3) với file Excel/Zip mẫu. Workflow chạy đầy đủ và trả báo cáo PASS/FAIL dựa trên dữ liệu mock.
- **Giao diện mock giống SharePoint:** Mở **http://localhost:8000/mock-sharepoint** – duyệt thư mục, xem file mẫu, bấm **PQA Agent** để mở chat và chạy kiểm tra.
- **Chat:** Mở http://localhost:8000/chat, nhập input chuẩn với **Tên dự án: DEMOPROJ** (hoặc bất kỳ; mock sẽ dùng DEMOPROJ) và ngày release tương ứng, bấm **Gửi**.

## Kiểm thử trên tenant test

1. **Cấu hình .env**
   - Điền đủ `AZURE_TENANT_ID`, `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET`.
   - Lấy Site/Drive ID của site SharePoint chứa thư mục Deliverables, điền `SHAREPOINT_DRIVE_ID`.
   - `DELIVERABLES_ROOT_FOLDER`: thư mục gốc (vd. `Deliverables`).
   - Để gửi email: tạo user/mailbox trong Azure AD, lấy Object ID và set `EMAIL_SEND_AS_USER_ID`, `PM_EMAIL`.

2. **Cấu trúc thư mục trên SharePoint**
   - Trong drive đã cấu hình, tạo cấu trúc: `Deliverables/{Tên_dự_án}/Release_1`, `Release_2`, ...
   - Ví dụ: `Deliverables/DEMOPROJ/Release_1` chứa file DD, DB Design, API Design (Excel), zip source (có mật khẩu), IT/ST report, Test evidence, User guide, Release Note.

3. **Input chuẩn**
   - Dùng format như mục 4 trong `product_requirement_detail.txt`: Tên dự án, Thời gian thực hiện, Scope, MỐC RELEASE với từng release (tên, ngày release, sản phẩm bàn giao).

4. **Chạy kiểm thử**
   - Khởi chạy API: `uv run pqa-agent`. Mở **http://localhost:8000/chat** (giao diện chat), dán input có Tên dự án = `DEMOPROJ` và gửi.
   - Hoặc mở `sharepoint/sample-webpart/index.html`, nhập API URL và input.
   - Hoặc Postman: POST `http://localhost:8000/check-release`, body JSON `{"input_text": "..."}`.

5. **Kịch bản gợi ý**
   - **PASS**: Đủ file, đúng format, commit trước ngày release ≥ 1 ngày, zip có mật khẩu, test case Pass, Release Note liệt kê đủ.
   - **FAIL – commit trễ**: Sửa lastModifiedDateTime (hoặc upload file mới) trong ngày release.
   - **FAIL – thiếu tài liệu**: Thiếu IT report hoặc Release Note.
   - **FAIL – Release Note thiếu sản phẩm**: Nội dung Release Note không nhắc tới một trong các hạng mục bàn giao.

## Tích hợp SharePoint UI (giao diện chat)

- **Chat (khuyến nghị):** Backend phục vụ sẵn trang chat tại **GET /chat**. Khi deploy (vd. Azure Web App), người dùng mở `https://your-api.azurewebsites.net/chat` – hoặc trong SharePoint thêm **link/icon** trỏ tới URL này (xem `sharepoint/sample-webpart/README.md`).
- **Icon trong SharePoint:** Trên thư viện tài liệu / trang site, thêm một **Link** hoặc **Button** (qua Quick Links, custom action, hoặc Embed) với URL = `https://your-api/chat`. User click vào → mở giao diện chat (tab mới hoặc iframe), nhập input chuẩn và gửi để chạy kiểm tra.
- Chi tiết: `sharepoint/sample-webpart/README.md` (embed snippet, SPFx mẫu `src/webpart.tsx`).

## Cấu trúc code

- `src/agent/config.py`: Cấu hình từ env.
- `src/agent/api/server.py`: FastAPI, POST `/check-release`, GET `/health`, GET `/chat` (trang chat).
- `src/agent/graph/workflow.py`: LangGraph workflow; `run_pqa_check(input_text)`.
- `src/agent/llm/parsers.py`: Parse input chuẩn → ProjectSpec (LLM hoặc fallback).
- `src/agent/sharepoint/client.py`: Graph auth, list files, download, send mail.
- `src/agent/validation/*`: Overview, DD, Source, IT/ST, User Guide, Release Note.
- `src/agent/parsing/excel_reader.py`, `zip_checker.py`: Excel và zip.
- `src/agent/reporting/models.py`, `email.py`: Báo cáo và gửi email cảnh báo.
