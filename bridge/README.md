# Kết nối Phím với KuroCat trên máy bạn

KuroCat chặn lệnh trực tiếp từ website. Bộ kết nối nhỏ này chuyển MIDI từ trang Phím sang KuroCat trên chính máy bạn, để không cần nhập file từng lần.

1. Máy cần Python 3. Nếu chưa có: https://www.python.org/downloads/
2. Mở KuroCat.
3. macOS: mở `Connect KuroCat.command`. Windows: mở `Connect KuroCat.cmd`.
4. Giữ cửa sổ đó mở. Trở lại trang Phím và bấm **Gửi sang KuroCat & phát**.

Nếu trình duyệt hỏi quyền truy cập mạng local, bạn cho phép một lần. Các lần sau chỉ mở bộ kết nối và dùng nút gửi. Ctrl+C trong cửa sổ kết nối để tắt.

Bộ kết nối chỉ lắng nghe `127.0.0.1:8767`, chỉ nhận MIDI từ trang `https://hoanganhuynh.github.io`, chỉ gọi công cụ `learn_piano_song` của KuroCat tại `127.0.0.1:27420`. Không nhận lệnh tùy ý, không mở cổng Internet, không chuyển nhạc bằng AI và không có thư viện cần cài thêm.
