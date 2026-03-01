# PQA Agent – Sample SharePoint UI

Sample UI để gọi backend PQA Agent từ SharePoint (hoặc chạy độc lập). **Giao diện chính là Chat** – user nhập input chuẩn trong ô chat và gửi, agent trả lời bằng báo cáo PASS/FAIL.

---

## Giao diện Chat + Icon trong SharePoint (khuyến nghị)

### Chat được phục vụ từ backend

- Backend (FastAPI) phục vụ trang chat tại **GET /chat** (cùng origin với API).
- Khi deploy (vd. Azure Web App), URL chat sẽ là: `https://your-api.azurewebsites.net/chat`.
- Nếu mở chat từ domain khác (vd. nhúng trong SharePoint), dùng query: `https://your-api.azurewebsites.net/chat?api=https://your-api.azurewebsites.net` để truyền API base vào trang chat.

### Thêm icon/link mở Chat khi user mở thư mục SharePoint

1. **Quick Links / Link trên site**
   - Vào trang chính của site SharePoint (hoặc trang thư viện tài liệu).
   - Thêm **Quick Links** web part hoặc **Link** (Text + URL).
   - Đặt text: **PQA Agent** hoặc **Kiểm tra release**.
   - URL: `https://your-api.azurewebsites.net/chat` (hoặc `.../chat?api=...` nếu cần).
   - User click vào link → mở tab mới với giao diện chat → nhập input chuẩn và gửi.

2. **Embed chat trong một trang SharePoint**
   - Tạo **Site page** mới.
   - Thêm web part **Embed** (Embed code).
   - Nhúng iframe:
     ```html
     <iframe src="https://your-api.azurewebsites.net/chat" title="PQA Agent Chat" width="100%" height="600"></iframe>
     ```
   - Lưu và publish. Khi user mở trang này sẽ thấy khung chat ngay trong SharePoint.

3. **Custom action trên thư viện tài liệu (Power Automate / PnP)**
   - Có thể tạo custom button trên ribbon hoặc menu ngữ cảnh thư viện, khi click mở URL chat (vd. trong tab mới). Cấu hình tùy theo tenant (Power Automate flow hoặc PnP template).

### File chat

- **chat.html** – Trang chat (header, danh sách tin nhắn, ô nhập + nút Gửi). Được phục vụ bởi backend tại `/chat` hoặc mở trực tiếp file nếu host tĩnh.

---

## Cách 1: Trang HTML độc lập (form)

1. Mở file `index.html` trong trình duyệt (hoặc host trên IIS / Azure Static Web App).
2. Trong ô **API Base URL** nhập địa chỉ backend (vd. `http://localhost:8000` hoặc `https://your-api.azurewebsites.net`).
3. Dán nội dung **input chuẩn** (theo mục 4 PRD) vào textarea.
4. Bấm **Run PQA Check**.
5. Kết quả hiển thị: Overall PASS/FAIL, trạng thái từng hạng mục, danh sách lỗi.

**Lưu ý:** Nếu backend chạy khác domain, backend phải bật CORS (đã cấu hình trong FastAPI).

## Cách 2: SharePoint – Script Editor / Embed

1. Tạo trang SharePoint (Site page hoặc Wiki).
2. Thêm **Embed** web part hoặc **Script Editor** (nếu có).
3. Nếu dùng Embed: host `index.html` trên một URL có HTTPS, nhúng iframe trỏ tới URL đó. Trong iframe, cấu hình API Base URL trỏ tới backend (HTTPS).
4. Nếu dùng Script Editor: copy nội dung từ `embed-snippet.html` (hoặc toàn bộ logic trong `index.html` dạng inline script) vào Script Editor, sửa biến `API_BASE_URL` cho đúng backend.

## Cách 3: SPFx Web Part (nâng cao)

Để tích hợp sâu hơn vào SharePoint:

1. Tạo project SPFx: `yo @microsoft/sharepoint`.
2. Trong web part, thêm state: `inputText`, `apiBaseUrl`, `report`, `loading`, `error`.
3. Gọi API: `fetch(\`${apiBaseUrl}/check-release\`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ input_text: inputText }) })`.
4. Hiển thị kết quả tương tự `index.html`: Overall status, bảng category, list violations.

Tham khảo cấu trúc gọi API trong `index.html` và `embed-snippet.html`.

## API Backend

- **GET** `{baseUrl}/chat` – Trang giao diện chat (HTML).
- **POST** `{baseUrl}/check-release`
- **Body:** `{ "input_text": "Tên dự án: ...\nNgày release: ...\n..." }`
- **Response:** JSON với `overall_status`, `DD`, `Source`, `IT/ST`, `User_Guide`, `Release_Note`, `Overview`, `violations`, `category_results`.

## Bảo mật

- Không hardcode API key trong frontend.
- Backend nên chạy trên HTTPS và giới hạn CORS theo domain SharePoint của bạn khi lên production.
