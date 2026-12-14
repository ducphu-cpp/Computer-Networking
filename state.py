import threading
import time


class AppState:
    def __init__(self, username: str, tcp_port: int):
        self.lock = threading.Lock()
        self.running = True

        self.username = username
        self.tcp_port = tcp_port
        self.status = "online"      # "online" | "away"
        self.active_peer = None     # username of current chat partner

        # peers[username] = {"ip": str, "port": int, "status": str, "last_seen": float}
        self.peers = {}
        self.connections = {}       # connections[username] = socket
        self.history = {}           # history[username] = list[str]
        self.unread = {}            # unread[username] = int

    def update_peer(self, username: str, ip: str, port: int, status: str) -> tuple[bool, bool]:
        """Update peer info. Returns (is_new, status_changed)."""
        now = time.time()
        with self.lock:
            if username not in self.peers:
                self.peers[username] = {
                    "ip": ip,
                    "port": port,
                    "status": status,
                    "last_seen": now,
                }
                return True, False

            old_status = self.peers[username]["status"]
            self.peers[username].update({
                "ip": ip,
                "port": port,
                "status": status,
                "last_seen": now,
            })
            return False, (old_status != status)

    def remove_expired_peers(self, timeout: float) -> list[str]:
        """Remove peers whose last_seen exceeds timeout and return their usernames."""
        now = time.time()
        expired = []
        with self.lock:
            for name, info in list(self.peers.items()):
                if now - info["last_seen"] > timeout:
                    expired.append(name)
                    del self.peers[name]
        return expired

    def get_peers_snapshot(self) -> dict:
        """Return a thread-safe copy of the online peers dictionary."""
        with self.lock:
            return {k: dict(v) for k, v in self.peers.items()}
