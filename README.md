# me-dashboard-rss

Kho này tự động lấy tiêu đề tin từ các nguồn RSS và ghi vào `tin.json`.
Dashboard đọc `tin.json` qua `raw.githubusercontent.com` để hiện khối "Tin tức".

## Cấu trúc

- `scripts/fetch_rss.py` — tải và đọc RSS/Atom, ghi `tin.json`.
- `config/rss.json` — lịch cập nhật, số tin và danh sách nguồn (ghi bởi Dashboard).
- `.github/workflows/rss.yml` — GitHub Actions chạy mỗi 5 phút; script tự bỏ qua cho tới khi đủ `interval_minutes`.
- `tests/test_fetch_rss.py` — kiểm thử đơn vị: `python3 tests/test_fetch_rss.py`.

## Hướng dẫn thiết lập chi tiết

### Bước 1. Tạo repo trên GitHub
1. Đăng nhập GitHub, bấm dấu **+** góc trên phải → **New repository**.
2. Repository name: `me-dashboard-rss` (hoặc tên khác tùy ý).
3. Chọn **Public** (bắt buộc để đường dẫn `raw.githubusercontent.com` mở được không cần đăng nhập).
4. Không tích "Add a README" → bấm **Create repository**.

### Bước 2. Đưa các file lên repo
Cách dễ nhất (không cần cài gì): trên trang repo vừa tạo bấm **uploading an existing file**, kéo cả thư mục nội dung của bộ `rss_repo` vào (gồm `scripts/`, `config/`, `tests/`, `README.md` và thư mục ẩn `.github/`).
- Lưu ý: trình duyệt có thể bỏ qua thư mục ẩn `.github`. Nếu vậy, bấm **Add file → Create new file**, gõ tên `.github/workflows/rss.yml` (dấu `/` tự tạo thư mục), rồi dán nội dung file `rss.yml` vào và bấm **Commit changes**.

### Bước 3. Bật GitHub Actions
1. Vào tab **Actions** của repo. Nếu có nút xác nhận, bấm **I understand… enable workflows**.
2. Chọn workflow **Cập nhật tin RSS** để kiểm tra nó xuất hiện.

### Bước 4. Tạo token truy cập (fine-grained PAT)
1. Avatar → **Settings** → cuối menu trái **Developer settings** → **Personal access tokens** → **Fine-grained tokens** → **Generate new token**.
2. Token name: `me-dashboard`. Expiration: chọn thời hạn bạn muốn (ví dụ 90 ngày).
3. Repository access: chọn **Only select repositories** → chọn `me-dashboard-rss`.
4. Repository permissions:
   - **Contents**: Read and write
   - **Actions**: Read and write
5. Bấm **Generate token** và sao chép ngay (chỉ hiện một lần).
6. Không dán token vào bất kỳ file nào trong repo và không gửi cho người khác. Token chỉ lưu trong trình duyệt của bạn.

### Bước 5. Nhập cấu hình vào Dashboard
1. Mở Dashboard → **Cấu hình** → khối **Nguồn tin RSS**.
2. Điền **Chủ repo** (tên tài khoản GitHub), **Repo** (`me-dashboard-rss`), **Nhánh** (`main`), **Token**.
3. Bấm **Lưu cấu hình**. Thông báo "Đã lưu cấu hình" nghĩa là `config/rss.json` đã được cập nhật trên GitHub.
4. Bấm **Chạy cập nhật ngay** để workflow lấy tin ngay, không chờ lịch.

### Bước 6. Kiểm tra kết quả
1. Mở `https://raw.githubusercontent.com/<chủ-repo>/me-dashboard-rss/main/tin.json` — phải thấy JSON có danh sách `sources`.
2. Quay lại Dashboard, mở trang chủ: khối **Tin tức** hiện tab Trong nước và Quốc tế.
3. Nếu một nguồn báo lỗi, khối vẫn hiện tin cũ và ghi chú lỗi. Xem chi tiết ở tab **Actions** → lần chạy gần nhất → bước "Tải tin RSS".

## Lưu ý vận hành
- Lịch GitHub Actions chạy theo `*/5 * * * *` nhưng có thể trễ vài phút. Script chỉ ghi lại khi đã qua `interval_minutes` kể từ lần trước.
- Đường dẫn raw được CDN lưu đệm khoảng 5 phút.
- Trên repo public, GitHub tạm dừng lịch chạy nếu repo không có hoạt động trong 60 ngày. Khi đó bấm **Chạy cập nhật ngay** một lần để bật lại.
- Yahoo Finance là nguồn không chính thức, mặc định tắt. Bật trong Dashboard nếu muốn.
