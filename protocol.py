import socket


def recv_line(sock: socket.socket) -> str:
    """Read one byte at a time until '\n' to extract a complete protocol header."""
    buf = bytearray()
    while True:
        chunk = sock.recv(1)
        if not chunk:
            raise ConnectionError("Connection closed by peer.")
        if chunk == b"\n":
            return buf.decode("utf-8", errors="replace")
        buf.extend(chunk)


def recv_exact(sock: socket.socket, n: int) -> bytes:
    """Loop recv() until exactly n payload bytes are received."""
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("Connection closed mid-message.")
        buf.extend(chunk)
    return bytes(buf)


def send_ident(sock: socket.socket, username: str, tcp_port: int):
    """Send identification header immediately after opening a chat TCP connection."""
    header = f"IDENT|{username}|{tcp_port}\n".encode("utf-8")
    sock.sendall(header)


def send_msg(sock: socket.socket, text: str):
    """Frame and send a UTF-8 chat message: MSG|<byte_length>\n<payload>."""
    payload = text.encode("utf-8")
    header = f"MSG|{len(payload)}\n".encode("utf-8")
    sock.sendall(header + payload)


def send_file_header(sock: socket.socket, sender: str, filename: str, file_size: int):
    """Send header for a dedicated file transfer connection: FILE|<sender>|<filename>|<size>\n."""
    safe_name = filename.replace("|", "_").replace("\n", "_")
    header = f"FILE|{sender}|{safe_name}|{file_size}\n".encode("utf-8")
    sock.sendall(header)


def send_bye(sock: socket.socket):
    """Send graceful disconnect header."""
    try:
        sock.sendall(b"BYE\n")
    except OSError:
        pass
