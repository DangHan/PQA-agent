# Kiểm tra .env – PQA Agent

## .env của bạn hiện tại

| Biến | Trạng thái | Ghi chú |
|------|------------|--------|
| **AZURE_TENANT_ID** | Để trống | Chỉ cần khi kết nối SharePoint/Graph thật. Để trống = chạy **demo** (không duyệt SharePoint, báo FAIL do thiếu file). |
| **AZURE_CLIENT_ID** | Để trống | Cùng trên. |
| **AZURE_CLIENT_SECRET** | Để trống | Cùng trên. |
| **SHAREPOINT_DRIVE_ID** | Để trống | Chỉ cần khi kiểm tra file thật trên SharePoint. |
| **DELIVERABLES_ROOT_FOLDER** | Có (= Deliverables) | OK. |
| **OPENAI_API_KEY** | Để trống | Không bắt buộc. Để trống thì agent dùng **fallback parse** (regex) để hiểu input. Nếu muốn parse chính xác hơn với mọi format, điền key OpenAI. |
| **LLM_MODEL** | Có (= gpt-4o-mini) | Chỉ dùng khi có OPENAI_API_KEY. |
| **PM_EMAIL, EMAIL_FROM, EMAIL_SEND_AS_USER_ID** | Để trống | Chỉ cần khi muốn **gửi email cảnh báo**. Để trống = không gửi email. |
| **API_HOST, API_PORT** | Có | OK. |

## Kết luận

- **Bạn không thiếu thông tin bắt buộc** để chạy ở chế độ demo (local, không SharePoint, không email).
- Lỗi **"No report produced"** đã được xử lý trong code: workflow luôn trả về một báo cáo (kể cả khi lỗi). Nếu vẫn thấy lỗi, hãy chạy lại sau khi cập nhật code (pull/merge mới nhất) và gửi lại input.

## Khi nào cần điền .env?

- **Chỉ dùng demo (test luồng, xem PASS/FAIL mẫu):** Giữ nguyên như hiện tại, không cần điền thêm.
- **Kết nối SharePoint thật (duyệt file trong thư mục công ty):** Cần điền **AZURE_TENANT_ID**, **AZURE_CLIENT_ID**, **AZURE_CLIENT_SECRET**, **SHAREPOINT_DRIVE_ID** (và tùy chọn OPENAI_API_KEY). Cách lấy xem README / HUONG_DAN_CHAY_VA_GIAO_DIEN.
- **Bật gửi email cảnh báo:** Cần **PM_EMAIL**, **EMAIL_SEND_AS_USER_ID** (và app đã cấp quyền Mail.Send).
