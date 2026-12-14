# Phím — YouTube → MIDI / JSON cho KuroCat

Dán link YouTube, chọn một đoạn hoặc cả video YouTube dưới 5 phút, rồi nhận bản MIDI và JSON tương thích KuroCat. Giao diện được host trên GitHub Pages; bộ tải và nhận diện âm thanh chạy trên máy Mac của bạn.

**Giao diện:** https://hoanganhuynh.github.io/youtube-to-kurocat/

## Dùng trên máy anh

Máy hiện tại đã được cài sẵn. Mở **`Mở Phím.command`** trong thư mục dự án. Cửa sổ Terminal cần để mở trong lúc sử dụng. Script mở GitHub Pages. Trang tự ghép nối với server local, không cần nhập hay sao chép mã.

1. Dán link video YouTube hoặc chọn tệp âm thanh có sẵn.
2. Chọn mốc bắt đầu và độ dài. Nên thử 30–60 giây trước khi chuyển một video.
3. Chọn **Giữ nhiều nốt** cho piano/nhạc không lời, hoặc **Giai điệu gọn** để giảm nốt chồng.
4. Bấm **Chuyển thành bản nhạc**. Tiến độ hiển thị theo từng bước tải, nhận diện, xuất tệp.
5. Nghe thử, tải `.mid` / `.json`, hoặc bấm **Gửi sang KuroCat & phát** nếu KuroCat đang mở.

Trong KuroCat cũng có thể chọn **AI → Local File** để nhập MIDI hoặc JSON. Lịch sử được lưu trên máy, mở lại trang vẫn dùng được các bản đã chuyển.

Chỉ hỗ trợ **video YouTube có tổng thời lượng dưới 5 phút**. Video đúng 5 phút hoặc dài hơn, livestream và video chưa rõ thời lượng đều bị từ chối **trước khi tải media**, kể cả khi chọn một đoạn ngắn. Một link `/watch?v=...&list=...` chỉ chuyển video đang chọn. Không hỗ trợ playlist chỉ có `list=`.

## Kết nối GitHub Pages với máy Mac

- Trang web chỉ chạy giao diện, không tải nhạc hoặc suy luận AI trên GitHub.
- Server chỉ lắng nghe `127.0.0.1:8765`, nên cần mở trang bằng trình duyệt **trên cùng máy đang chạy server**.
- Nếu trình duyệt hỏi quyền truy cập mạng cục bộ, cho phép trang kết nối máy bạn.
- Nếu mở Pages riêng: trang tự tìm server ở `http://127.0.0.1:8765`. Khi chưa kết nối, bấm trạng thái góc phải để xem hướng dẫn và tìm lại server.
- Có thể dùng giao diện local qua `python run.py` nếu trình duyệt chặn kết nối HTTPS Pages → HTTP localhost. Giao diện local cũng tự ghép nối.
- Server và Pages không cần IP public, mở cổng router hay tunnel.
- Để dừng server, bấm `Ctrl+C` trong Terminal. Không cần dừng KuroCat.

## Cài trên máy mới

Yêu cầu macOS/Linux, Python 3.10, [uv](https://docs.astral.sh/uv/), FFmpeg và Node.js. Các script `.command` dành cho macOS; chưa kiểm thử Windows.

```bash
# Nếu đã có Homebrew
brew install uv ffmpeg node

git clone https://github.com/hoanganhuynh/youtube-to-kurocat.git
cd youtube-to-kurocat
bash setup.sh
./"Mở Phím.command"
```

`setup.sh` dùng Python 3.10 và cài dependencies đã chốt phiên bản trong `requirements.lock.txt` vào `.venv`. uv có thể tải Python nếu máy chưa có. Basic Pitch được cài không kèm dependencies mặc định; ONNX và các dependency cần thiết đã liệt kê riêng, tránh kéo thêm TensorFlow/CoreML. Mô hình Basic Pitch đi cùng package, không cần khóa API.

Chạy không tự mở trình duyệt:

```bash
.venv/bin/python run.py --no-browser
```

## Đầu ra và giới hạn nhận diện

- **MIDI:** Standard MIDI Type 1, piano program 0, giữ thời điểm, độ dài và lực từng nốt được nhận diện. Không giữ giọng hát hoặc nhạc cụ gốc.
- **JSON:** `kurocat-piano-v1` với `steps`, `r`, `l`, `t`, `d`, `v`. KuroCat hỗ trợ v1 và v2; v1 phù hợp ghi trực tiếp các nốt đã đo. Không đoán nốt từ tên bài hay để AI tự bịa bản nhạc.
- JSON còn chứa `notes` với thời gian gốc theo giây để nghe thử, `source` và thông tin bộ nhận diện. KuroCat bỏ qua các trường bổ sung này.
- KuroCat JSON giới hạn mỗi bước 0.125–6 beats, thời lượng nốt tối đa 8 beats, và 8.000 bước. JSON làm tròn theo lưới 62,5 ms ở 120 BPM và bỏ khoảng lặng đầu. Khoảng nghỉ trên 3 giây bị rút ngắn. MIDI giữ chính xác hơn. Nếu quá 8.000 bước, giao diện chỉ cho tải MIDI và đề nghị chia đoạn.
- Bộ nhận diện là **Spotify Basic Pitch / ONNX**. Kết quả tốt hơn với một nhạc cụ rõ. Nhạc live có giọng hát, trống, tiếng khán giả và nhiều nhạc cụ có thể ra nốt nhiễu hoặc sai quãng. **Giai điệu gọn** là lọc bớt nốt sau nhận diện, không phải tách giọng hát.
- Nghe thử dùng bộ tổng hợp đơn giản trong trình duyệt, âm sắc có thể khác KuroCat.
- YouTube có thể chặn tải một số video hoặc IP. Công cụ không tự đọc cookie trình duyệt, không vượt CAPTCHA; khi bị chặn, giao diện báo lỗi và có lựa chọn tải tệp âm thanh lên.
- Video YouTube phải dưới 5 phút. Tệp tải lên tối đa 200 MB, mỗi lượt xử lý tối đa 300 giây. Xử lý nối tiếp, tối đa 8 lượt trong hàng chờ. Nhận diện chia cửa sổ 20 giây với phần chồng để hạn chế bộ nhớ.

## Dữ liệu và bảo vệ server

Người dùng không cần nhập mã. Endpoint `/api/pair` tự ghép nối với đúng origin GitHub Pages của chủ repo hoặc giao diện cùng origin trên localhost. API dùng token ngẫu nhiên nội bộ, lưu ở `data/connection-key` (quyền `0600`), tự chuyển cho giao diện và chỉ giữ trong bộ nhớ tab. Giao diện gửi token bằng header `X-Phim-Token`; server cũng hỗ trợ Bearer token cho CLI. Mọi API tạo/chỉnh job, lịch sử, tải tệp và gửi KuroCat đều xác thực token. Token không có trong mã nguồn, commit, URL hoặc localStorage. Origin được phép gồm localhost và `https://hoanganhuynh.github.io`; các origin khác bị CORS và endpoint ghép nối chặn. Server kiểm tra Host để chống DNS rebinding. Không expose server này lên Internet.

`data/jobs/` chứa lịch sử, MIDI/JSON, log và bản WAV của đoạn đã chọn để nghe lại. Tệp tải gốc và chunk tạm được xóa sau khi chuyển thành công; job thất bại có thể còn tệp tạm. Dự án không tự xóa lịch sử. Toàn bộ `data/`, `.venv/`, `.runtime/` và các mã kết nối được gitignore, không được triển khai lên Pages. Dùng nguồn âm thanh mà bạn được phép truy cập và chuyển đổi.

## Kiểm tra

```bash
uv pip install --python .venv/bin/python -r requirements-dev.txt
.venv/bin/python -m unittest discover -s tests -v
node --check web/app.js
```

Tests chạy trong thư mục tạm, không thay đổi lịch sử của người dùng. Chúng kiểm tra URL/SSRF, xác thực và CORS, dữ liệu không hợp lệ, tải file khi job chưa hoàn tất, xuất MIDI giữ timing/polyphony và schema JSON. Việc suy luận AI cần kiểm tra thực tế riêng.

Đã chạy thực tế trên máy phát triển: YouTube → MIDI/JSON thành công và thang âm C4–C5 tổng hợp 8 nốt → nhận đúng 8 cao độ. Sau khi bổ sung giới hạn dưới 5 phút, video dài bị báo lỗi trước khi tải.

## Triển khai GitHub Pages

Repository dùng GitHub Actions (`.github/workflows/pages.yml`) để triển khai **chỉ giao diện trong `web/`**. Bước build tạo tên JS/CSS theo hash nội dung để tránh cache trộn giao diện mới với script cũ. Trong Settings → Pages, chọn source **GitHub Actions**. Push vào `main` khi thay đổi `web/` sẽ cập nhật trang.

Nếu fork repo, đổi địa chỉ Pages trong `run.py`, `Mở Phím.command`, `web/index.html`, `web/app.js`, và origin được phép trong `server.py` (hoặc đặt biến `PHIM_ALLOWED_ORIGINS`).

## Ghi nhận

- [Spotify Basic Pitch](https://github.com/spotify/basic-pitch) — mô hình nhận diện audio → MIDI, Apache-2.0.
- [yt-dlp](https://github.com/yt-dlp/yt-dlp) — tải đoạn âm thanh YouTube, Unlicense.
- [KuroCat](https://github.com/qianyiai/KuroCat) — schema `kurocat-piano-v1`, MIDI import và local MCP.
- FFmpeg, librosa, pretty_midi, ONNX Runtime, FastAPI và các thư viện được giữ giấy phép riêng.

Phím là công cụ độc lập, không phải bản phát hành chính thức của KuroCat.
