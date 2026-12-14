# Phím — YouTube → MIDI / JSON cho KuroCat

Dán link YouTube dưới 10 phút, rồi nhận MIDI và JSON tương thích KuroCat. Giao diện nằm trên GitHub Pages; máy Mac của chủ trang tải và nhận diện âm thanh. Người nhận link không cần cài bộ chuyển đổi.

**Giao diện:** https://hoanganhuynh.github.io/youtube-to-kurocat/

## Bật / tắt chia sẻ cho người khác

Máy chủ hiện tại đã có ngrok và cấu hình đăng nhập. Mở **`Bật chia sẻ.command`** để bật server và đường HTTPS công khai. Giữ cửa sổ Terminal này mở. Gửi cùng link Pages ở trên cho mọi người.

- **Bật:** mở `Bật chia sẻ.command`, hoặc chạy `.venv/bin/python share.py`.
- **Tắt:** bấm `Ctrl+C` trong đúng Terminal đó, hoặc mở `Dừng chia sẻ.command`.
- **Kiểm tra:** `.venv/bin/python share.py --status`.
- Đầu trang có trạng thái **Server: Live / Offline**, tự kiểm tra mỗi 10 giây, kèm giờ kiểm tra gần nhất. Khi offline, nút chuyển nhạc tạm khóa.
- Mac cần bật, không ngủ và có mạng. Khi server tắt, Pages vẫn mở nhưng báo server đang tắt; người nhận không phải cài gì hoặc nhập mã.
- Không cài tự chạy nền hoặc tự mở sau khi khởi động. Chủ máy chủ động bật/tắt bằng Terminal.

Server chia sẻ là một tiến trình riêng ở `127.0.0.1:8766`, dùng ngrok dev domain ổn định. Chỉ cổng này được đưa ra Internet. Cổng riêng `8765` và KuroCat `27420` không được tunnel. `web/runtime.json` chứa địa chỉ HTTPS công khai, không chứa khóa. Sau lần cấu hình đầu tiên, địa chỉ này được push và triển khai cùng Pages. Nếu đổi tài khoản/domain ngrok, cập nhật và push lại `web/runtime.json`; bật/tắt bình thường vẫn dùng cùng domain.

Mỗi trình duyệt tự nhận một phiên riêng, không cần mã hoặc tài khoản. Phiên và quyền lấy kết quả có hạn 24 giờ; lịch sử chỉ trả về bài của chính phiên đó. Mỗi phiên tối đa 2 job đang chờ, 6 job/giờ, tổng server tối đa 8 job trong hàng chờ và 30 job/giờ. Nhận diện chạy lần lượt để tránh quá tải máy Mac.

Trang chia sẻ chỉ nhận link YouTube dưới 10 phút. Người nhận tải MIDI và mở **KuroCat trên máy của họ → AI → Local File**. KuroCat hiện từ chối Origin từ website bên ngoài, nên không tự đẩy lệnh MCP từ Pages vào KuroCat của người nhận. API chia sẻ cũng chặn hoàn toàn mọi lệnh gửi tới KuroCat của chủ máy. Không thay đổi cấu hình bảo vệ của KuroCat.

Dữ liệu khách nằm riêng trong `data/shared/`; không thể truy cập thư mục lịch sử riêng `data/jobs/`. Job hết 24 giờ không còn hiện hoặc tải được; file hết hạn được dọn khi server chia sẻ khởi động lại. Tắt server chia sẻ không tắt KuroCat hoặc server riêng trên máy.

## Chế độ riêng trên máy anh

Máy hiện tại đã được cài sẵn. Mở **`Mở Phím.command`** để dùng giao diện riêng tại `http://127.0.0.1:8765`, với lịch sử riêng và nút gửi trực tiếp sang KuroCat. Trang tự ghép nối, không cần nhập hay sao chép mã.

1. Dán link video YouTube hoặc chọn tệp âm thanh có sẵn.
2. Chọn mốc bắt đầu và độ dài. Nên thử 30–60 giây trước khi chuyển một video.
3. Chọn **Giữ nhiều nốt** cho piano/nhạc không lời, hoặc **Giai điệu gọn** để giảm nốt chồng.
4. Bấm **Chuyển thành bản nhạc**. Tiến độ hiển thị theo từng bước tải, nhận diện, xuất tệp.
5. Nghe thử, tải `.mid` / `.json`, hoặc bấm **Gửi sang KuroCat & phát** nếu KuroCat đang mở.

Trong KuroCat cũng có thể chọn **AI → Local File** để nhập MIDI hoặc JSON. Lịch sử được lưu trên máy, mở lại trang vẫn dùng được các bản đã chuyển.

Chỉ hỗ trợ **video YouTube có tổng thời lượng dưới 10 phút**. Video đúng 10 phút hoặc dài hơn, livestream và video chưa rõ thời lượng đều bị từ chối **trước khi tải media**, kể cả khi chọn một đoạn ngắn. Một link `/watch?v=...&list=...` chỉ chuyển video đang chọn. Không hỗ trợ playlist chỉ có `list=`.

## Giao diện riêng trên máy Mac

- GitHub Pages chỉ chạy giao diện, không tải nhạc hoặc suy luận AI trên GitHub. Bản Pages đang trỏ vào server chia sẻ trong `web/runtime.json`.
- Server chỉ lắng nghe `127.0.0.1:8765`, nên cần mở trang bằng trình duyệt **trên cùng máy đang chạy server**.
- Nếu trình duyệt hỏi quyền truy cập mạng cục bộ, cho phép trang kết nối máy bạn.
- Giao diện riêng ở `http://127.0.0.1:8765` tự tìm server trên chính máy đó. Chế độ riêng giữ tính năng tải file lên và gửi MCP vào KuroCat của chủ máy.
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
- Video YouTube phải dưới 10 phút. Tệp tải lên tối đa 200 MB, mỗi lượt xử lý tối đa 600 giây. Xử lý nối tiếp, tối đa 8 lượt trong hàng chờ. Nhận diện chia cửa sổ 20 giây với phần chồng để hạn chế bộ nhớ.

## Dữ liệu và bảo vệ server

Chế độ riêng tự ghép nối từ origin được cho phép. API dùng token ngẫu nhiên ở `data/connection-key` (quyền `0600`), chỉ giữ trong bộ nhớ tab và gửi bằng `X-Phim-Token`. Không expose server riêng này lên Internet. Chế độ chia sẻ dùng token khách khác nhau cho từng trình duyệt: client lưu token phiên để dùng lại lịch sử; server chỉ lưu hash của token, không trả khóa chủ máy ra ngoài. Mọi API lấy job, tải file hoặc hủy job đều kiểm tra phiên sở hữu. CORS/Host chỉ cho phép origin Pages đã cấu hình, localhost và đúng domain ngrok của server.

`data/jobs/` chứa lịch sử, MIDI/JSON, log và bản WAV của đoạn đã chọn để nghe lại. Tệp tải gốc và chunk tạm được xóa sau khi chuyển thành công; job thất bại có thể còn tệp tạm. Dự án không tự xóa lịch sử. Toàn bộ `data/`, `.venv/`, `.runtime/` và các mã kết nối được gitignore, không được triển khai lên Pages. Dùng nguồn âm thanh mà bạn được phép truy cập và chuyển đổi.

## Kiểm tra

```bash
uv pip install --python .venv/bin/python -r requirements-dev.txt
.venv/bin/python -m unittest discover -s tests -v
node --check web/app.js
```

Tests chạy trong thư mục tạm, không thay đổi lịch sử của người dùng. Chúng kiểm tra URL/SSRF, xác thực và CORS, dữ liệu không hợp lệ, tải file khi job chưa hoàn tất, MIDI timing/polyphony, schema JSON, tách biệt các phiên khách, giới hạn hàng chờ, hết hạn 24 giờ và chặn điều khiển KuroCat từ Internet. Việc suy luận AI và đường HTTPS công khai cần kiểm tra thực tế riêng.

Đã chạy thực tế trên máy phát triển: YouTube → MIDI/JSON thành công và thang âm C4–C5 tổng hợp 8 nốt → nhận đúng 8 cao độ. Sau khi bổ sung giới hạn dưới 10 phút, video dài bị báo lỗi trước khi tải.

## Triển khai GitHub Pages

Repository dùng GitHub Actions (`.github/workflows/pages.yml`) để triển khai **chỉ giao diện trong `web/`**. Bước build tạo tên JS/CSS theo hash nội dung để tránh cache trộn giao diện mới với script cũ. Trong Settings → Pages, chọn source **GitHub Actions**. Push vào `main` khi thay đổi `web/` sẽ cập nhật trang.

Nếu fork repo, đổi địa chỉ Pages trong `run.py`, `Mở Phím.command`, `web/index.html`, `web/app.js`, và origin được phép trong `server.py` (hoặc đặt biến `PHIM_ALLOWED_ORIGINS`).

## Ghi nhận

- [Spotify Basic Pitch](https://github.com/spotify/basic-pitch) — mô hình nhận diện audio → MIDI, Apache-2.0.
- [yt-dlp](https://github.com/yt-dlp/yt-dlp) — tải đoạn âm thanh YouTube, Unlicense.
- [KuroCat](https://github.com/qianyiai/KuroCat) — schema `kurocat-piano-v1`, MIDI import và local MCP.
- FFmpeg, librosa, pretty_midi, ONNX Runtime, FastAPI và các thư viện được giữ giấy phép riêng.

Phím là công cụ độc lập, không phải bản phát hành chính thức của KuroCat.
