# LAN Chat & File Sharing (Peer-to-Peer)

Ứng dụng nhắn tin và truyền file trực tiếp trong mạng LAN theo kiến trúc **Peer-to-Peer (P2P)**, sử dụng đồng thời **UDP Broadcast** (khám phá peer & trạng thái) và **TCP Socket** (nhắn tin hai chiều, truyền file đa luồng).

## 1. Thông tin nhóm
| STT | Họ và tên | MSSV |
| :-: | --- | --- |
| 1 | Huỳnh Đức Phú | 25120415 |
| 2 | Nguyễn Minh Nhật | 25120403 | 

## 2. Tính năng chính
- **Khám phá peer & trạng thái (UDP):** Gửi gói `HELLO` broadcast mỗi 3 giây trên cổng `9999`, cập nhật danh sách online (`online` / `away`) và tự động xóa peer sau 10 giây không phản hồi (timeout).
- **Nhắn tin hai chiều (TCP):** Kết nối trực tiếp tới nhiều peer cùng lúc, lưu lịch sử trò chuyện, hiển thị thông báo và đếm số tin nhắn chưa đọc (`unread`) từ các peer khác.
- **Truyền file đa luồng (TCP):** Mở kết nối TCP riêng biệt để gửi file theo từng mảnh 64 KB, hiển thị tiến độ `%`, không làm gián đoạn quá trình chat, tự động lưu vào `downloads/` và xóa ngay file tải dở nếu đứt kết nối giữa chừng.
- **Giao diện Console không vỡ dòng:** Sử dụng `prompt_toolkit` kết hợp `patch_stdout()` giúp tin nhắn đến không làm hỏng dòng chữ người dùng đang gõ.

## 3. Yêu cầu môi trường & Cài đặt

- **Python:** Phiên bản **3.10 trở lên**
- **Thư viện ngoài duy nhất:** `prompt_toolkit` (các thư viện khác như `socket`, `threading`, `os`, `time`, `argparse` đều có sẵn trong Python).

### 3.1. Cài đặt trên Windows
1. **Cài Python 3.10+:** Tải tại [python.org/downloads](https://www.python.org/downloads/) (nhớ tích chọn **Add python.exe to PATH** khi cài), hoặc cài nhanh bằng Command Prompt (`cmd`):
   ```cmd
   winget install Python.Python.3.12
   ```
2. **Kiểm tra Python & pip:** Mở mới Command Prompt / PowerShell trong thư mục dự án và chạy:
   ```cmd
   python --version
   pip --version
   ```
3. **Cài thư viện `prompt_toolkit`:**
   ```cmd
   pip install -r requirements.txt
   ```
   *(Hoặc cài trực tiếp: `pip install prompt_toolkit`)*

> **Lưu ý tường lửa Windows:** Khi chạy chương trình lần đầu, hộp thoại **Windows Defender Firewall** sẽ hiện lên — hãy tích chọn cả **Private networks** và **Public networks** rồi bấm **Allow access** để không bị chặn UDP 9999 và cổng TCP.

### 3.2. Cài đặt trên Linux (Ubuntu/Debian) & macOS

**Trên Linux (Ubuntu / Debian):**
1. **Cài Python 3, pip và venv (nếu chưa có):**
   ```bash
   sudo apt update
   sudo apt install -y python3 python3-pip python3-venv
   ```
2. **Cài thư viện `prompt_toolkit`:**
   * *Cách 1 (Khuyên dùng — dùng môi trường ảo để tránh lỗi `externally-managed-environment` trên Ubuntu 24.04+):*
     ```bash
     python3 -m venv .venv
     source .venv/bin/activate
     pip install -r requirements.txt
     ```
   * *Cách 2 (Cài thẳng bằng gói hệ thống Ubuntu/Debian):*
     ```bash
     sudo apt install -y python3-prompt-toolkit
     ```
3. **Mở cổng tường lửa (nếu máy đang bật `ufw`):**
   ```bash
   sudo ufw allow 9999/udp
   sudo ufw allow 5000:5010/tcp
   ```

**Trên macOS:**
1. **Cài Python 3.10+ (nếu chưa có):** Tải từ [python.org/downloads](https://www.python.org/downloads/) hoặc cài qua Homebrew:
   ```bash
   brew install python
   ```
2. **Tạo môi trường ảo và cài thư viện:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
   *(Hoặc chạy trực tiếp `pip3 install -r requirements.txt` nếu không dùng môi trường ảo).*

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
├── docs/wireshark/     # Ảnh chụp gói tin Wireshark (UDP Broadcast & TCP 3-way handshake)
├── report/             # File báo cáo đồ án (5–10 trang)
└── README.md           # Tài liệu hướng dẫn cài đặt, chạy và kiểm thử
```

## 5. Hướng dẫn chạy chương trình

> **Lưu ý mạng LAN:** Nếu Wi-Fi công cộng/trường học bật *Client Isolation* (chặn gói UDP Broadcast giữa các máy), hãy dùng điện thoại phát **Hotspot** chung cho các máy khi chạy thử hoặc demo.

### 5.1. Cách chạy trên Windows (CMD / PowerShell)

**Chạy trên 2+ máy tính trong cùng mạng LAN / Wi-Fi:**
```cmd
:: Máy 1
python lanchat.py --name Phu --port 5001

:: Máy 2
python lanchat.py --name Minh --port 5002
```
*(Nếu bỏ qua `--port`, chương trình tự dùng cổng mặc định `5000`).*

**Chạy thử nhiều cửa sổ trên cùng 1 máy tính (Local Test):**
Mở 2 cửa sổ Terminal tại thư mục dự án, gán cổng TCP khác nhau và thêm cờ `--local`:
```cmd
:: Cửa sổ 1
python lanchat.py --name Phu --port 5001 --local

:: Cửa sổ 2
python lanchat.py --name Minh --port 5002 --local
```

### 5.2. Cách chạy trên Linux / macOS (Terminal)
*(Nếu đã tạo môi trường ảo ở bước cài đặt, nhớ kích hoạt trước bằng `source .venv/bin/activate`).*

**Chạy trên 2+ máy tính trong cùng mạng LAN / Wi-Fi:**
```bash
# Máy 1
python3 lanchat.py --name Phu --port 5001

# Máy 2
python3 lanchat.py --name Nhat --port 5002
```

**Chạy thử nhiều cửa sổ trên cùng 1 máy tính (Local Test):**
```bash
# Terminal 1
python3 lanchat.py --name Phu --port 5001 --local

# Terminal 2
python3 lanchat.py --name Nhat --port 5002 --local
```

## 6. Danh sách lệnh CLI
| Lệnh | Chức năng |
| --- | --- |
| `/list` | Hiển thị danh sách peer online kèm số thứ tự, IP:Port, trạng thái và số tin chưa đọc |
| `/chat <name\|number>` | Mở hoặc chuyển khung chat với peer theo tên hoặc số thứ tự (VD: `/chat Minh` hoặc `/chat 1`) |
| `/send <filepath>` | Gửi file cho đối tác đang chat hiện tại (Windows: `/send "C:\path\file.pdf"`, Linux/macOS: `/send ./file.pdf`) |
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
4. **Truyền file & Xử lý lỗi:** Gửi file lớn (20–50 MB) đồng thời vẫn nhắn tin bình thường; nhấn `Ctrl + C` hoặc `X (Kill Terminal)`  tắt đột ngột máy gửi giữa chừng để xác nhận máy nhận tự xóa file tải dở trong `downloads/`.
