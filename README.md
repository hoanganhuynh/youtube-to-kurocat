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

Mỗi trình duyệt tự nhận một phiên riêng, không cần mã hoặc tài khoản. Phiên không tự hết hạn; danh sách chỉ trả về bài đang chuyển hoặc chờ nhận của chính phiên đó. Không giới hạn số bài chuyển theo giờ. Nhận diện chạy lần lượt, tối đa 8 job trong hàng chờ.

Trang chia sẻ chỉ nhận link YouTube dưới 10 phút. Nút **Gửi sang KuroCat & phát** lấy MIDI đã chuyển và gửi qua bộ kết nối **trên chính máy người bấm**. Nếu máy đang có server riêng Phím, chức năng hoạt động ngay. Nếu máy chỉ có KuroCat: tải bộ kết nối trong hộp hướng dẫn, giải nén và mở `Connect KuroCat` (cần Python 3, không cần thư viện thêm). Giữ bộ kết nối chạy; web tự dò kết nối mỗi 10 giây. Nút **Cài kết nối KuroCat** xuất hiện khi chưa tìm thấy. Tùy chọn **Tự gửi vào KuroCat khi chuyển xong** bật mặc định cho bài mới; có thể tắt để nghe/tải trước. Máy Mac dùng `.command`, Windows dùng `.cmd`.

KuroCat hiện chặn toàn bộ lệnh từ trình duyệt, kể cả localhost khác cổng. Bộ kết nối là client local gọi đúng `learn_piano_song`, không sửa hoặc tắt bảo vệ của KuroCat. API chia sẻ vẫn chặn mọi lệnh tới KuroCat của chủ máy. Tải MIDI → **AI → Local File** vẫn là lựa chọn dự phòng nếu không muốn mở bộ kết nối.

Dữ liệu khách nằm riêng trong `data/shared/`; không thể truy cập thư mục lịch sử riêng `data/jobs/`. Không tự dọn dữ liệu sau 24 giờ. Bài chưa xong được giữ nguyên ID, nguồn và chủ sở hữu; bật lại server sẽ xếp lại để xử lý. Phần đang nhận diện có thể chạy lại từ đầu. Tắt server chia sẻ không tắt KuroCat hoặc server riêng trên máy.

Trình duyệt chỉ lưu phiên kết nối, thông tin bài chờ và lựa chọn tự gửi trong localStorage; âm thanh/MIDI nằm trên server. Khi KuroCat xác nhận nhận bài hoặc trình duyệt bắt đầu tải MIDI/JSON, bài rời danh sách chờ. Nếu server mất kết nối ngay lúc đó, xác nhận được giữ local để gửi lại sau. Tệp trên server vẫn được giữ làm bản dự phòng; không xóa bài đang chuyển. Website không thể tự cài hoặc chạy chương trình trên máy khách: người dùng cần giải nén và mở bộ kết nối một lần, rồi giữ nó chạy khi dùng.

## Chế độ riêng trên máy anh

Máy hiện tại đã được cài sẵn. Mở **`Mở Phím.command`** để dùng giao diện riêng tại `http://127.0.0.1:8765`, với lịch sử riêng và nút gửi trực tiếp sang KuroCat. Trang tự ghép nối, không cần nhập hay sao chép mã.

1. Dán link video YouTube hoặc chọn tệp âm thanh có sẵn.
2. Chọn mốc bắt đầu và độ dài. Nên thử 30–60 giây trước khi chuyển một video.
3. Chọn **Giữ nhiều nốt** cho piano/nhạc không lời, hoặc **Giai điệu gọn** để giảm nốt chồng.
4. Bấm **Chuyển thành bản nhạc**. Tiến độ hiển thị theo từng bước tải, nhận diện, xuất tệp.
5. Nghe thử, tải `.mid` / `.json`, hoặc bấm **Gửi sang KuroCat & phát** nếu KuroCat đang mở.

Trong KuroCat cũng có thể chọn **AI → Local File** để nhập MIDI hoặc JSON. Bài đang chuyển và bài chưa nhận được giữ trên máy chủ; mở lại trang vẫn tiếp tục được. Bài đã gửi hoặc tải sẽ rời danh sách trên web.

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
- Đã thử Core ML `CPU_AND_GPU` và `ALL` trên M1 Max với đoạn nhạc 30 giây: median hai lượt sau khởi động khoảng 0,222 giây với ONNX CPU, 0,228 giây với Core ML/GPU và 0,231 giây với Core ML tự chọn phần cứng. Không bao gồm tải YouTube/khởi động Python. Bản Core ML cho số nốt khác bản ONNX nên công cụ giữ ONNX CPU làm mặc định; không tuyên bố GPU nhanh hơn khi phép đo chưa chứng minh.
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

Tests chạy trong thư mục tạm, không thay đổi lịch sử của người dùng. Chúng kiểm tra URL/SSRF, xác thực và CORS, dữ liệu không hợp lệ, tải file khi job chưa hoàn tất, MIDI timing/polyphony, schema JSON, tách biệt các phiên khách, giới hạn hàng chờ, giữ bài cũ/khôi phục bài dở, xác nhận nhận bản nhạc và chặn điều khiển KuroCat từ Internet. Việc suy luận AI và đường HTTPS công khai cần kiểm tra thực tế riêng.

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

## Bộ kết nối KuroCat độc lập

`bridge/kurocat_bridge.py` dùng Python standard library, chỉ nghe `127.0.0.1:8767`. Nó tự ghép nối với origin Pages được cho phép, xác thực token ngẫu nhiên trong bộ nhớ, chỉ nhận Standard MIDI tối đa 2 MB và gọi một công cụ cố định ở KuroCat `127.0.0.1:27420/mcp`. Không nhận URL đích, tên công cụ hoặc lệnh shell từ trình duyệt. Mã dùng chung để kiểm tra/import MIDI nằm ở `kurocat_link.py`.

GitHub Actions đóng gói các file này thành ZIP có tên theo hash nội dung trong `_site/downloads/`. ZIP chỉ chứa mã nguồn/bộ khởi chạy, không có token hoặc dữ liệu máy chủ. Chế độ riêng Phím cũng hỗ trợ endpoint nhập MIDI từ web tại `/api/kurocat/import`; chế độ chia sẻ trả 403 cho endpoint này.
