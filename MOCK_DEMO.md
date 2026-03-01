# Mock SharePoint & Mock Microsoft Graph – Demo không cần Azure

Khi bạn **chưa có** Azure Tenant ID, Client ID, Microsoft Graph (chưa đăng ký app thật), agent vẫn chạy đầy đủ nhờ **Mock Microsoft Graph** và **giao diện mock giống SharePoint**.

## Cách hoạt động

- **Tự bật mock:** Nếu trong `.env` bạn **không** điền `AZURE_CLIENT_ID` hoặc `SHAREPOINT_DRIVE_ID`, workflow tự dùng **Mock SharePoint** (không gọi API Microsoft thật).
- **Bật mock thủ công:** Trong `.env` thêm `USE_MOCK_GRAPH=true` để luôn dùng mock dù có điền Azure (dùng khi test).

Mock cung cấp:

1. **Cấu trúc thư mục mẫu:** Deliverables > DEMOPROJ > Release_1, Release_2, Release_3.
2. **File mẫu:** Mỗi release có file Excel (DD, DB Design, API Design, IT/ST report, Test evidence, User guide), zip có mật khẩu (source), Release Note (.txt). File tạm được tạo khi validator cần đọc (Record of Change, A1, test status).
3. **Mock “download”:** Khi validator cần mở file, mock trả về đường dẫn tới file tạm (Excel/Zip/Txt) đã tạo sẵn nội dung đúng chuẩn (Record of Change, A1, Pass).

## Giao diện mock giống SharePoint

1. Chạy server: `uv run pqa-agent`.
2. Mở trình duyệt: **http://localhost:8000/mock-sharepoint**.
3. Bạn sẽ thấy:
   - **Thanh trên:** Giống SharePoint (màu xanh, logo, tiêu đề “PQA Demo – Mock SharePoint”, badge “Mock môi trường”).
   - **Cột trái:** “Tất cả tài liệu”, “Deliverables”.
   - **Vùng chính:** Breadcrumb (Deliverables > DEMOPROJ > …) và bảng danh sách thư mục/file (Tên, Sửa đổi lúc, Loại).
4. Click vào thư mục để “đi sâu” (Deliverables → DEMOPROJ → Release_1, Release_2, Release_3).
5. Nút **PQA Agent – Kiểm tra release**: Mở trang chat (/chat) trong tab mới. Trong chat bạn nhập input chuẩn (Tên dự án: DEMOPROJ, ngày release, sản phẩm bàn giao) và gửi → agent chạy kiểm tra trên **dữ liệu mock** và trả báo cáo PASS/FAIL.

## Input chuẩn gợi ý cho demo (mock)

Dán vào chat (http://localhost:8000/chat):

```
Tên dự án: DEMOPROJECT
Thời gian thực hiện: 01/01/2026 – 12/06/2026
Scope: DD, Coding, UT, IT, ST
MỐC RELEASE
🔹 Release 1 – DD
Ngày release: 02/03/2026
Sản phẩm bàn giao: Detail Design (DD)
🔹 Release 2 – Trước UAT
Ngày release: 12/05/2026
Sản phẩm bàn giao: Source code, IT report, ST report, Test evidence, Tài liệu hướng dẫn sử dụng
🔹 Release 3 – Sau khi fix UAT
Ngày release: 12/06/2026
Sản phẩm bàn giao: Source code, IT report, ST report, Test evidence, User guide, DD
```

Nếu mock dùng đúng cấu trúc DEMOPROJ/Release_1, Release_2, Release_3 và file mẫu đạt chuẩn, báo cáo có thể **PASS** (hoặc một vài FAIL tùy mock zip có mật khẩu hay không).

## API mock (cho tích hợp)

- **GET /api/mock/children?path=...**  
  Trả về danh sách con (folder + file) của `path` trong mock.  
  Ví dụ: `path=Deliverables/DEMOPROJ` → Release_1, Release_2, Release_3.  
  Dùng cho UI mock SharePoint hoặc client tùy chỉnh.

- **GET /mock-sharepoint**  
  Trả về trang HTML giao diện mock SharePoint (breadcrumb, bảng file, nút PQA Agent).

## Tắt mock (dùng SharePoint thật)

- Điền đủ `.env`: `AZURE_TENANT_ID`, `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET`, `SHAREPOINT_DRIVE_ID`.
- **Không** set `USE_MOCK_GRAPH=true` (hoặc set `USE_MOCK_GRAPH=false`).
- Workflow sẽ gọi Microsoft Graph thật và duyệt thư mục SharePoint thật.
