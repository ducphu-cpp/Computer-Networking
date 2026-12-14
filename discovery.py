import socket
import time
import config
from state import AppState


def udp_broadcaster(state: AppState, local_only: bool = False):
    """Broadcast HELLO|<username>|<tcp_port>|<status> every BROADCAST_INTERVAL seconds."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)

    target_addr = config.LOCAL_BROADCAST_ADDR if local_only else config.BROADCAST_ADDR

    try:
        while state.running:
            with state.lock:
                msg = f"HELLO|{state.username}|{state.tcp_port}|{state.status}"

            try:
                sock.sendto(msg.encode("utf-8"), (target_addr, config.UDP_PORT))
            except OSError as e:
                print(f"[UDP Broadcast Error] {e}")

            slept = 0.0
            while state.running and slept < config.BROADCAST_INTERVAL:
                time.sleep(0.5)
                slept += 0.5
    finally:
        sock.close()


def udp_listener(state: AppState):
    """Listen for peer HELLO datagrams and remove timed-out peers."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    if hasattr(socket, "SO_REUSEPORT"):
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        except OSError:
            pass

    sock.bind(("", config.UDP_PORT))
    sock.settimeout(1.0)

    try:
        while state.running:
            try:
                data, addr = sock.recvfrom(1024)
                message = data.decode("utf-8", errors="ignore").strip()
                parts = message.split("|")

                if len(parts) == 4 and parts[0] == "HELLO":
                    peer_name = parts[1]
                    peer_port = int(parts[2])
                    peer_status = parts[3]
                    peer_ip = addr[0]

                    # Ignore our own broadcast packet
                    if peer_name == state.username and peer_port == state.tcp_port:
                        continue

                    is_new, status_changed = state.update_peer(
                        peer_name, peer_ip, peer_port, peer_status
                    )
                    if is_new:
                        print(f"[*] {peer_name} ({peer_ip}:{peer_port}) is online.")
                    elif status_changed:
                        print(f"[*] {peer_name} changed status to {peer_status}.")

            except socket.timeout:
                pass
            except (ValueError, OSError):
                continue

            expired = state.remove_expired_peers(config.PEER_TIMEOUT)
            for name in expired:
                print(f"[*] {name} is offline (timeout).")
    finally:
        sock.close()
