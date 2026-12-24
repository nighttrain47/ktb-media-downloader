[English](README.md) · [Tiếng Việt](README.vi.md)

# KTB Media Downloader v3.0

Ứng dụng tải video/âm thanh/ảnh bìa **chạy hoàn toàn cục bộ (`127.0.0.1`)** với giao diện Web UI hiện đại, nền `yt-dlp` và `FFmpeg`.  
Không cài thêm framework backend hay frontend — backend chỉ dùng thư viện chuẩn của Python (`ThreadingHTTPServer` + SSE), frontend dùng HTML/CSS/JS thuần với các thành phần từ **Lucian UX/UI Prompt**.

## Tính năng chính

- **Tải Video, Âm thanh, Phụ đề (SRT) & Ảnh bìa** từ YouTube, playlist, X (Twitter), TikTok, Instagram và 1000+ trang web được `yt-dlp` hỗ trợ.
- **Nhập hàng loạt (Batch) & Chọn bài từ Playlist**: dán nhiều link cùng lúc hoặc chọn lọc từng video trong playlist.
- **Cookies nâng cao (Video hội viên / Giới hạn tuổi)**:
  - `Không` (ẩn danh)
  - `Trình duyệt + Hồ sơ` (tự động phát hiện profile trên Windows cho Firefox, Chrome, Edge, Brave)
  - Kéo thả / tải lên file `cookies.txt` (kiểm tra chuẩn Netscape, tối đa 5 MB, lưu cục bộ trong `cookies/`)
- **Song ngữ Anh / Việt (EN / VI)** + **Giao diện Sáng / Tối**: chọn **English** hoặc **Tiếng Việt** ngay lần đầu mở và đổi bất cứ lúc nào bằng nút `EN / VI` trên header, có hiệu ứng chuyển cảnh lan tròn, tương thích di động (375px), điều hướng bàn phím và hỗ trợ `prefers-reduced-motion`.
- **Hàng đợi & Nhật ký trực tiếp**: tải song song (`MAX_CONCURRENT = 2`), tiến độ SSE thời gian thực, **Dừng tất cả** (hủy toàn bộ mục đang tải và đang chờ chỉ với 1 lần bấm), hủy / thử lại / dọn mục đã xong và nút kiểm tra sức khỏe môi trường (`yt-dlp`, `yt-dlp-ejs`, `FFmpeg`, JS runtime).
- **Hỗ trợ thư mục `bin/` cục bộ**: có thể đặt sẵn `ffmpeg.exe` và `deno.exe`/`node.exe` trong thư mục `bin/` nếu không muốn chỉnh `PATH`.
- **Sẵn sàng giải YouTube EJS**: tự động bật `deno`, `node`, `bun`, `quickjs`.

## Bắt đầu nhanh (Windows)

1. Cài **Python 3.10+** tại [python.org](https://www.python.org/downloads/) (nhớ tích *"Add Python to PATH"*).
2. Bấm đúp **`setup.bat`** 1 lần để tự tạo `.venv`, cài `yt-dlp[default]` và kiểm tra `FFmpeg` / JS runtime.
   - Nếu thiếu công cụ ngoài, cài nhanh bằng PowerShell/CMD:
     ```powershell
     winget install Gyan.FFmpeg
     winget install DenoLand.Deno
     ```
3. Bấm đúp **`run.bat`** — trình duyệt mặc định sẽ tự mở tại `http://127.0.0.1:8765`.

### Chạy thủ công / macOS & Linux

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install --upgrade -r requirements.txt
python server.py
```

Tham số tùy chọn: `python server.py --port 8765 --no-browser`

## Tải video Hội viên (Members-only) / Giới hạn tuổi

1. Ở khung **Cookies** bên phải:
2. Chọn **Trình duyệt** → chọn **`Firefox`** *(khuyên dùng trên Windows)* cùng đúng profile đang đăng nhập tài khoản có membership, **hoặc** chọn **`cookies.txt`** rồi kéo thả file cookie xuất theo chuẩn Netscape.
   - *Lưu ý*: Chrome, Edge, Brave trên Windows thường khóa DB cookie khi đang mở và dùng App-Bound Encryption nên `yt-dlp` dễ không đọc được. Hãy dùng **Firefox** hoặc xuất `cookies.txt` nếu gặp lỗi.

## Cập nhật `yt-dlp`

YouTube thay đổi player thường xuyên. Khi gặp lỗi như *"The page needs to be reloaded."*, chỉ cần bấm chạy **`update.bat`** (hoặc `pip install -U "yt-dlp[default]"`).

## Chạy kiểm thử

```bash
python -m unittest discover -s tests -v
```

Bao gồm unit test offline (`tests/test_downloader.py`) và test tích hợp API/SSE/bảo mật (`tests/test_server.py`).

## Bảo mật & Quyền riêng tư

- Server **chỉ lắng nghe trên `127.0.0.1`** — không mở ra mạng LAN hay Internet.
- Cookie và cấu hình chỉ được lưu cục bộ trên máy của bạn.
- Không triển khai công khai lên VPS/server dùng chung.

## Bản quyền & Ghi nhận

- **Giấy phép**: [MIT](LICENSE)
- **Thành phần giao diện**: port từ [Lucian UX/UI Prompt](https://lucianlabs.dev/uxui-prompt/) (MIT License © 2026 Seokwoooo) — các phần tử `#219`, `#416`, `#025`, `#031`, `#432`, `#004`, `#083`, `#070`, `#072`, `#440`, `#436`, `#238`.
- **Engine**: [yt-dlp](https://github.com/yt-dlp/yt-dlp) và [FFmpeg](https://ffmpeg.org/).
