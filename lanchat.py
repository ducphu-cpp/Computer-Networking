import argparse
import threading
import config
from state import AppState
from discovery import udp_broadcaster, udp_listener
from network import create_tcp_server, tcp_acceptor, close_all_connections
from ui import run_ui


def main():
    parser = argparse.ArgumentParser(description="LAN Chat & File Sharing (P2P)")
    parser.add_argument("--name", required=True, help="Display username (no spaces or '|')")
    parser.add_argument(
        "--port",
        type=int,
        default=config.DEFAULT_TCP_PORT,
        help=f"TCP listening port (default: {config.DEFAULT_TCP_PORT})",
    )
    parser.add_argument(
        "--local",
        action="store_true",
        help="Broadcast to 127.255.255.255 for offline single-machine testing",
    )
    args = parser.parse_args()

    if not args.name.strip() or "|" in args.name or " " in args.name:
        print("[Error] Username cannot be empty or contain spaces or '|'.")
        return

    if not (1 <= args.port <= 65535):
        print("[Error] TCP port must be between 1 and 65535.")
        return

    try:
        tcp_server = create_tcp_server(args.port)
    except OSError as e:
        print(f"[Error] Cannot bind TCP port {args.port}: {e}")
        return

    state = AppState(username=args.name, tcp_port=args.port)

    print(f"[*] Listening on TCP port {args.port}")
    print(f"[*] Broadcasting presence on UDP port {config.UDP_PORT}")

    threading.Thread(target=udp_broadcaster, args=(state, args.local), daemon=True).start()
    threading.Thread(target=udp_listener, args=(state,), daemon=True).start()
    threading.Thread(target=tcp_acceptor, args=(state, tcp_server), daemon=True).start()

    try:
        run_ui(state)
    finally:
        state.running = False
        close_all_connections(state)
        print("[*] Goodbye!")


if __name__ == "__main__":
    main()
