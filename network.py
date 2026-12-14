import os
import socket
import threading
from datetime import datetime
import config
from state import AppState
import protocol


def _timestamp() -> str:
    return datetime.now().strftime("%H:%M:%S")


def _unique_save_path(filename: str) -> str:
    """Create a collision-free save path inside DOWNLOAD_DIR."""
    os.makedirs(config.DOWNLOAD_DIR, exist_ok=True)
    clean_name = os.path.basename(filename)
    base, ext = os.path.splitext(clean_name)
    candidate = os.path.join(config.DOWNLOAD_DIR, clean_name)
    counter = 1
    while os.path.exists(candidate):
        candidate = os.path.join(config.DOWNLOAD_DIR, f"{base}_{counter}{ext}")
        counter += 1
    return candidate


def create_tcp_server(tcp_port: int) -> socket.socket:
    """Create, bind, and start listening on the TCP server socket."""
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("", tcp_port))
    server.listen(10)
    server.settimeout(1.0)
    return server


def _receive_file(conn: socket.socket, sender_name: str, filename: str, file_size: int):
    """Receive file chunks, report progress, and delete partial file on error."""
    save_path = _unique_save_path(filename)
    received = 0
    last_reported = -1

    print(f"[File] Receiving '{filename}' ({file_size:,} bytes) from {sender_name}...")

    try:
        with open(save_path, "wb") as f:
            while received < file_size:
                to_read = min(config.CHUNK_SIZE, file_size - received)
                chunk = conn.recv(to_read)
                if not chunk:
                    raise ConnectionError("Connection lost during file transfer.")
                f.write(chunk)
                received += len(chunk)

                if file_size > 0:
                    percent = int((received * 100) / file_size)
                    milestone = (percent // 25) * 25
                    if milestone > last_reported and milestone < 100:
                        last_reported = milestone
                        print(f"[File] Receiving '{filename}' from {sender_name}: {milestone}%")

        print(f"[File] Saved '{filename}' from {sender_name} -> {save_path} (100%)")

    except (ConnectionError, OSError) as e:
        print(f"[File Error] Transfer of '{filename}' from {sender_name} failed: {e}")
        if os.path.exists(save_path):
            try:
                os.remove(save_path)
                print(f"[File] Deleted incomplete file: {save_path}")
            except OSError:
                pass


def tcp_acceptor(state: AppState, server: socket.socket):
    """Accept incoming TCP connections and spawn a receiver thread per connection."""
    try:
        while state.running:
            try:
                conn, _addr = server.accept()
                t = threading.Thread(
                    target=tcp_receiver, args=(state, conn, None), daemon=True
                )
                t.start()
            except socket.timeout:
                continue
            except OSError:
                break
    finally:
        server.close()


def tcp_receiver(state: AppState, conn: socket.socket, known_peer: str | None):
    """Handle one TCP connection (either a dedicated file transfer or a chat session)."""
    peer_name = known_peer
    try:
        if peer_name is None:
            first_line = protocol.recv_line(conn)
            parts = first_line.split("|")

            # Dedicated file transfer connection
            if parts[0] == "FILE" and len(parts) == 4:
                sender_name = parts[1]
                filename = parts[2]
                file_size = int(parts[3])
                _receive_file(conn, sender_name, filename, file_size)
                return

            # Chat connection identification
            if parts[0] != "IDENT" or len(parts) != 3:
                return
            peer_name = parts[1]

            with state.lock:
                old_conn = state.connections.get(peer_name)
                if old_conn and old_conn is not conn:
                    try:
                        old_conn.close()
                    except OSError:
                        pass
                state.connections[peer_name] = conn

        while state.running:
            header = protocol.recv_line(conn)
            parts = header.split("|")
            cmd = parts[0]

            if cmd == "MSG" and len(parts) == 2:
                length = int(parts[1])
                payload = protocol.recv_exact(conn, length)
                text = payload.decode("utf-8", errors="replace")
                formatted = f"[{_timestamp()}] [{peer_name}] {text}"

                with state.lock:
                    state.history.setdefault(peer_name, []).append(formatted)
                    is_active = state.active_peer == peer_name
                    if not is_active:
                        state.unread[peer_name] = state.unread.get(peer_name, 0) + 1
                        unread_count = state.unread[peer_name]

                if is_active:
                    print(formatted)
                else:
                    print(f"[*] New message from {peer_name} ({unread_count} unread)")

            elif cmd == "BYE":
                print(f"[*] {peer_name} closed the chat.")
                break

    except (ConnectionError, OSError, ValueError):
        if peer_name and state.running:
            print(f"[*] Lost connection with {peer_name}.")
    finally:
        if peer_name:
            with state.lock:
                if state.connections.get(peer_name) is conn:
                    del state.connections[peer_name]
                if state.active_peer == peer_name:
                    state.active_peer = None
        try:
            conn.close()
        except OSError:
            pass


def _file_sender_worker(state: AppState, target_name: str, peer_ip: str, peer_port: int, filepath: str):
    """Open a separate TCP connection to send a file without blocking chat."""
    filename = os.path.basename(filepath)
    file_size = os.path.getsize(filepath)
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    try:
        sock.settimeout(10.0)
        sock.connect((peer_ip, peer_port))
        sock.settimeout(None)

        protocol.send_file_header(sock, state.username, filename, file_size)
        print(f"[File] Sending '{filename}' ({file_size:,} bytes) to {target_name}...")

        sent = 0
        last_reported = -1
        with open(filepath, "rb") as f:
            while True:
                chunk = f.read(config.CHUNK_SIZE)
                if not chunk:
                    break
                sock.sendall(chunk)
                sent += len(chunk)

                if file_size > 0:
                    percent = int((sent * 100) / file_size)
                    milestone = (percent // 25) * 25
                    if milestone > last_reported and milestone < 100:
                        last_reported = milestone
                        print(f"[File] Sending '{filename}' to {target_name}: {milestone}%")

        print(f"[File] Finished sending '{filename}' to {target_name} (100% Done).")

    except OSError as e:
        print(f"[File Error] Failed to send '{filename}' to {target_name}: {e}")
    finally:
        try:
            sock.close()
        except OSError:
            pass


def send_file(state: AppState, raw_filepath: str):
    """Validate conditions and launch a background file sender thread."""
    filepath = raw_filepath.strip().strip('"').strip("'")

    with state.lock:
        target = state.active_peer
        peer_info = state.peers.get(target) if target else None

    if not target:
        print("[*] Not in an active chat. Use /chat <name|number> first.")
        return

    if not peer_info:
        print(f"[*] Peer '{target}' is currently offline.")
        return

    if not os.path.isfile(filepath):
        print(f"[*] File not found: {filepath}")
        return

    t = threading.Thread(
        target=_file_sender_worker,
        args=(state, target, peer_info["ip"], peer_info["port"], filepath),
        daemon=True,
    )
    t.start()


def connect_to_peer(state: AppState, target_name: str) -> bool:
    """Connect (or reuse existing TCP socket) to target_name and switch active chat."""
    with state.lock:
        if target_name == state.username:
            print("[*] Cannot chat with yourself.")
            return False

        existing_conn = state.connections.get(target_name)
        peer_info = state.peers.get(target_name)

    if existing_conn is None:
        if not peer_info:
            print(f"[*] Peer '{target_name}' is not online.")
            return False

        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5.0)
            sock.connect((peer_info["ip"], peer_info["port"]))
            sock.settimeout(None)
            protocol.send_ident(sock, state.username, state.tcp_port)
        except OSError as e:
            print(f"[*] Failed to connect to {target_name}: {e}")
            return False

        with state.lock:
            state.connections[target_name] = sock

        t = threading.Thread(
            target=tcp_receiver, args=(state, sock, target_name), daemon=True
        )
        t.start()
        print(f"[*] Connected to {target_name} ({peer_info['ip']}:{peer_info['port']})")

    with state.lock:
        state.active_peer = target_name
        unread_count = state.unread.get(target_name, 0)
        state.unread[target_name] = 0
        past_messages = list(state.history.get(target_name, []))

    if unread_count > 0:
        print(f"[*] Switched to {target_name} — {unread_count} unread:")
    else:
        print(f"[*] Chatting with {target_name}. Type /leave to exit chat.")

    for line in past_messages[-10:]:
        print(line)
    return True


def send_chat_message(state: AppState, text: str):
    """Send a line of chat text to the current active_peer."""
    with state.lock:
        target = state.active_peer
        conn = state.connections.get(target) if target else None

    if not target or not conn:
        print("[*] Not in an active chat. Use /chat <name|number> first.")
        return

    try:
        protocol.send_msg(conn, text)
        formatted = f"[{_timestamp()}] [{state.username}] {text}"
        with state.lock:
            state.history.setdefault(target, []).append(formatted)
        print(formatted)
    except OSError:
        print(f"[*] Failed to send message. {target} may be offline.")


def leave_chat(state: AppState):
    """Leave the current chat room."""
    with state.lock:
        target = state.active_peer
        state.active_peer = None

    if target:
        print(f"[*] Left chat with {target}.")
    else:
        print("[*] You are not in any chat.")


def close_all_connections(state: AppState):
    """Send BYE and close all open TCP connections on exit."""
    with state.lock:
        conns = list(state.connections.values())
        state.connections.clear()
    for conn in conns:
        protocol.send_bye(conn)
        try:
            conn.close()
        except OSError:
            pass
