# Cách đơn giản nhất để dùng PQA Agent với SharePoint của công ty

Bạn muốn **không deploy server phức tạp** mà vẫn dùng agent khi làm việc với thư mục SharePoint (tài khoản Microsoft công ty). Dưới đây là hai cách **đơn giản nhất**.

---

## Cách 1: Chạy agent trên máy bạn + Link trong SharePoint (khuyến nghị)

**Ý tưởng:** Agent chạy ngay trên máy bạn (laptop/PC). Trong SharePoint bạn chỉ cần **thêm một Link** (hoặc mục trong Quick Links) trỏ tới giao diện chat. Khi bạn mở thư mục SharePoint và muốn kiểm tra release, bạn click link → mở chat → dán input và gửi.

### Bước 1: Chạy agent trên máy bạn

- Mở terminal tại thư mục project:
  ```bash
  uv run pqa-agent
  ```
- Server chạy tại `http://localhost:8000`. Giữ terminal mở.

### Bước 2: Cho SharePoint “thấy” máy bạn qua tunnel (chỉ khi cần mở chat từ máy khác)

- **Nếu bạn chỉ dùng trên cùng một máy:** Mở trình duyệt, vào **http://localhost:8000/chat** là đủ. Bạn có thể **không cần** thêm link trong SharePoint: chỉ cần mở tab chat và dán input (tên dự án, ngày release, … trùng với thư mục SharePoint bạn đang xem).
- **Nếu muốn có link trong SharePoint để mở chat:** Máy bạn cần “lộ” ra internet tạm thời bằng **tunnel** (vd. ngrok, Cloudflare Tunnel). Ví dụ với ngrok:
  ```bash
  ngrok http 8000
  ```
  Bạn sẽ có URL dạng `https://xxxx.ngrok.io`. Trong SharePoint thêm **Link** (Quick Links hoặc Link web part) với URL: `https://xxxx.ngrok.io/chat`. Ai có link đó (trong công ty) mở được chat. **Lưu ý:** Khi tắt máy hoặc tắt `uv run pqa-agent` / ngrok thì link không dùng được.

### Bước 3: Thêm link trong SharePoint (tùy chọn)

- Vào **trang chính site SharePoint** (hoặc trang thư viện tài liệu).
- **Thêm web part** → chọn **Quick Links** (hoặc **Link**).
- Thêm link mới:
  - **Tiêu đề:** PQA Agent hoặc Kiểm tra release
  - **URL:**  
    - Dùng trên cùng máy: `http://localhost:8000/chat` (chỉ máy bạn mở được).  
    - Hoặc URL tunnel: `https://xxxx.ngrok.io/chat` (máy khác trong mạng cũng mở được khi tunnel đang chạy).

Khi bạn (hoặc đồng nghiệp) mở thư mục SharePoint, click link → mở giao diện chat → nhập input chuẩn (Tên dự án = tên thư mục, ngày release, sản phẩm bàn giao) → Gửi. Agent chạy trên máy bạn (hoặc server nội bộ nếu bạn đặt agent ở đó) và trả báo cáo.

**Kết nối SharePoint thật:** Để agent **tự động duyệt file** trong thư mục SharePoint (không chỉ nhận input tay), bạn cần điền **.env** với Azure App Registration và **SHAREPOINT_DRIVE_ID** (xem README). Khi đó agent sẽ đọc file trong drive SharePoint theo tên dự án/release bạn nhập trong chat.

---

## Cách 2: Chạy agent trên máy bạn, không cần link trong SharePoint

- Chạy `uv run pqa-agent` trên máy bạn.
- Mở trình duyệt: **http://localhost:8000/chat**.
- Mở SharePoint trong tab khác, xem thư mục Deliverables (tên dự án, release).
- Trong chat: dán input chuẩn (Tên dự án trùng tên thư mục, ngày release, sản phẩm bàn giao) → Gửi.

Nếu bạn **chưa** cấu hình Azure/SharePoint trong .env, agent chạy ở chế độ demo (không đọc file thật, báo FAIL do thiếu file). Khi bạn **đã** điền Azure + SHAREPOINT_DRIVE_ID, agent sẽ duyệt đúng thư mục SharePoint theo tên dự án bạn nhập.

---

## Tóm tắt

| Cách | Phức tạp | Cần deploy server? | Dùng được với thư mục SharePoint công ty? |
|------|----------|--------------------|-------------------------------------------|
| Chạy agent trên máy + mở http://localhost:8000/chat | Rất đơn giản | Không | Có (bạn nhập tên dự án/release trùng với SharePoint; cần .env Azure + Drive ID để agent đọc file thật). |
| Chạy agent + tunnel (ngrok) + link trong SharePoint | Đơn giản | Không | Có (link trong SharePoint mở chat; agent vẫn chạy trên máy bạn hoặc server nội bộ). |
| Deploy lên Azure/AWS… | Phức tạp hơn | Có | Có (dùng khi cần nhiều người dùng, không phụ thuộc máy cá nhân). |

**Gợi ý:** Bắt đầu bằng **Cách 2** (chỉ local + chat). Khi quen, cấu hình .env với tài khoản Azure/SharePoint của công ty để agent duyệt đúng thư mục. Nếu muốn đồng nghiệp cũng mở chat từ SharePoint thì dùng **Cách 1** với tunnel (ngrok) và link trong SharePoint.
