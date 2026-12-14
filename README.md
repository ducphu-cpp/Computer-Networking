# LAN Chat & File Sharing (Peer-to-Peer)

Ứng dụng nhắn tin và truyền file trực tiếp trong mạng LAN theo kiến trúc **Peer-to-Peer (P2P)**, sử dụng đồng thời **UDP Broadcast** (khám phá peer & trạng thái) và **TCP Socket** (nhắn tin hai chiều, truyền file đa luồng).

## 1. Thông tin nhóm
| STT | Họ và tên | MSSV | Vai trò |
| :-: | --- | --- | --- |
| 1 | Huỳnh Đức Phú | 25120415 | ... |
| 2 | ... | ... | ... |
| 3 | ... | ... | ... |

## 2. Tính năng chính
- **Khám phá peer & trạng thái (UDP):** Gửi gói `HELLO` broadcast mỗi 3 giây trên cổng `9999`, cập nhật danh sách online (`online` / `away`) và tự động xóa peer sau 10 giây không phản hồi (timeout).
- **Nhắn tin hai chiều (TCP):** Kết nối trực tiếp tới nhiều peer cùng lúc, lưu lịch sử trò chuyện, hiển thị thông báo và đếm số tin nhắn chưa đọc (`unread`) từ các peer khác.
- **Truyền file đa luồng (TCP):** Mở kết nối TCP riêng biệt để gửi file theo từng mảnh 64 KB, hiển thị tiến độ `%`, không làm gián đoạn quá trình chat, tự động lưu vào `downloads/` và xóa ngay file tải dở nếu đứt kết nối giữa chừng.
- **Giao diện Console không vỡ dòng:** Sử dụng `prompt_toolkit` kết hợp `patch_stdout()` giúp tin nhắn đến không làm hỏng dòng chữ người dùng đang gõ.

## 3. Yêu cầu môi trường & Cài đặt
- **Python:** 3.8 trở lên.
- **Thư viện:** `prompt_toolkit`.

Cài đặt thư viện:
```bash
pip install -r requirements.txt
```

## 4. Cấu trúc repository
```text
lan-chat-file-sharing/
├── lanchat.py          # Điểm chạy chính (CLI args, kiểm tra hợp lệ, khởi tạo luồng)
├── config.py           # Hằng số cấu hình (UDP_PORT, timeout, chunk size)
├── state.py            # Trạng thái dùng chung (AppState) bảo vệ bằng threading.Lock
├── protocol.py         # Message Framing và recv_line() / recv_exact()
├── discovery.py        # Luồng UDP Broadcaster & UDP Listener
├── network.py          # Luồng TCP Acceptor, TCP Receiver, File Sender
├── ui.py               # Giao diện Console không vỡ dòng và 7 lệnh CLI
├── requirements.txt    # Danh sách thư viện cần cài đặt
├── .gitignore          # Loại trừ file tạm và file tải về khi test
├── downloads/          # Thư mục lưu file nhận được
├── docs/wireshark/     # Nơi lưu ảnh chụp gói tin Wireshark (UDP & TCP 3-way handshake)
├── report/             # Nơi lưu file báo cáo đồ án (5-10 trang)
└── README.md           # Tài liệu hướng dẫn cài đặt, chạy và kiểm thử
```

## 5. Hướng dẫn chạy chương trình

### Chạy trên 2+ máy tính trong cùng mạng LAN / Wi-Fi
```bash
# Máy 1 (mặc định dùng TCP port 5000)
python lanchat.py --name Phu

# Máy 2 (có thể dùng port mặc định hoặc chỉ định riêng)
python lanchat.py --name Minh --port 5002
```
> **Lưu ý:** Khi chạy lần đầu trên Windows, chọn **Allow access** ở bảng Windows Firewall. Nếu Wi-Fi công cộng bật Client Isolation (chặn UDP Broadcast), hãy dùng điện thoại phát Hotspot chung cho các máy.

### Chạy thử nhiều cửa sổ trên cùng 1 máy tính (Local Test)
Mở 2+ cửa sổ Terminal và gán cổng TCP khác nhau (thêm `--local` nếu không có mạng LAN):
```bash
# Terminal 1
python lanchat.py --name Phu --port 5001 --local

# Terminal 2
python lanchat.py --name Minh --port 5002 --local
```

## 6. Danh sách lệnh CLI
| Lệnh | Chức năng |
| --- | --- |
| `/list` | Hiển thị danh sách peer online kèm số thứ tự, IP:Port, trạng thái và số tin chưa đọc |
| `/chat <name\|number>` | Mở hoặc chuyển khung chat với peer theo tên hoặc số thứ tự |
| `/send <filepath>` | Gửi file cho đối tác đang chat hiện tại |
| `/leave` | Rời khỏi khung chat hiện tại |
| `/status <online\|away>` | Đổi trạng thái hiển thị (`online` hoặc `away`) |
| `/help` | Xem danh sách lệnh |
| `/quit` | Đóng toàn bộ kết nối và thoát chương trình |

## 7. Giao thức ứng dụng & Mô hình luồng
### Giao thức
- **UDP Discovery (Port 9999):** `HELLO|<username>|<tcp_port>|<status>`
- **TCP Định danh:** `IDENT|<username>|<tcp_port>\n`
- **TCP Tin nhắn:** `MSG|<byte_length>\n<utf8_payload>`
- **TCP Truyền file:** `FILE|<sender>|<filename>|<file_size>\n<raw_bytes>`
- **TCP Ngắt kết nối:** `BYE\n`

### Mô hình đa luồng
| Luồng | Nhiệm vụ |
| --- | --- |
| `Main` | Đọc lệnh bàn phím (`prompt_toolkit`), gửi tin nhắn |
| `UDP broadcaster` | Gửi gói `HELLO` mỗi 3 giây |
| `UDP listener` | Nhận gói `HELLO`, cập nhật danh sách online, xóa peer quá 10 giây |
| `TCP acceptor` | Lắng nghe kết nối TCP đến, tạo luồng `TCP receiver` mới |
| `TCP receiver` | Mỗi kết nối một luồng: nhận tin nhắn `MSG`/`BYE` hoặc lưu file `FILE` |
| `File sender` | Mỗi lần `/send` một luồng, mở kết nối TCP riêng để gửi file không chặn chat |

## 8. Kịch bản kiểm thử nhanh
1. **Discovery & Timeout:** Mở 2 cửa sổ, chờ 3 giây kiểm tra tự phát hiện nhau; gõ `/status away` kiểm tra cập nhật trạng thái; tắt 1 cửa sổ và chờ 10 giây kiểm tra thông báo offline.
2. **TCP Chat & Unread:** Gửi tin nhắn có tiếng Việt và ký tự `|` trước khi bên kia `/chat` để kiểm tra framing và bộ đếm `unread`.
3. **Chống vỡ dòng Console:** Gõ dở một câu chưa bấm `Enter` trong khi máy kia gửi liên tiếp nhiều tin nhắn.
4. **Truyền file & Xử lý lỗi:** Gửi file lớn (20–50 MB) đồng thời vẫn nhắn tin bình thường; test nhấn `Ctrl + C` tắt đột ngột máy gửi giữa chừng để xác nhận máy nhận tự xóa file tải dở trong `downloads/`.
