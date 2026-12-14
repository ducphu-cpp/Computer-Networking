from prompt_toolkit import PromptSession
from prompt_toolkit.patch_stdout import patch_stdout
from state import AppState
import network


HELP_TEXT = """
Available commands:
  /list                  - Show online users with number, name, IP and status
  /chat <name|number>    - Open a chat with the selected user
  /send <filepath>       - Send a file to the current chat partner
  /leave                 - Close the current chat
  /status <online|away>  - Change your presence status
  /help                  - Show all commands
  /quit                  - Exit the program
""".strip()

_last_listed_peers: list[str] = []


def _get_prompt(state: AppState) -> str:
    """Return dynamic CLI prompt reflecting active chat or current status."""
    with state.lock:
        peer = state.active_peer
        status = state.status
    if peer:
        return f"[{state.username} -> {peer}] > "
    return f"[{state.username} ({status})] > "


def _handle_list(state: AppState):
    global _last_listed_peers
    peers = state.get_peers_snapshot()
    if not peers:
        _last_listed_peers = []
        print("[*] No peers online.")
        return

    with state.lock:
        unread_map = dict(state.unread)
        active = state.active_peer

    sorted_names = sorted(peers.keys())
    _last_listed_peers = sorted_names

    print("[*] Online peers:")
    for idx, name in enumerate(sorted_names, start=1):
        info = peers[name]
        u = unread_map.get(name, 0)
        badge = f" ({u} unread)" if u > 0 else ""
        marker = " *active*" if name == active else ""
        print(f"  {idx}. {name} ({info['ip']}:{info['port']}) {info['status']}{badge}{marker}")


def _resolve_chat_target(state: AppState, arg: str) -> str | None:
    """Resolve <name|number> argument into a peer username."""
    peers = state.get_peers_snapshot()

    if arg in peers:
        return arg

    if arg.isdigit():
        idx = int(arg) - 1
        lookup_list = _last_listed_peers if _last_listed_peers else sorted(peers.keys())
        if 0 <= idx < len(lookup_list):
            return lookup_list[idx]
        print(f"[*] Invalid user number '{arg}'. Type /list to see valid numbers.")
        return None

    return arg


def _handle_command(state: AppState, line: str):
    parts = line.split(" ", 1)
    cmd = parts[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""

    if cmd == "/list":
        _handle_list(state)

    elif cmd == "/chat":
        if not arg:
            print("[*] Usage: /chat <name|number>")
        else:
            target = _resolve_chat_target(state, arg)
            if target:
                network.connect_to_peer(state, target)

    elif cmd == "/send":
        if not arg:
            print("[*] Usage: /send <filepath>")
        else:
            network.send_file(state, arg)

    elif cmd == "/leave":
        network.leave_chat(state)

    elif cmd == "/status":
        if arg in ("online", "away"):
            with state.lock:
                state.status = arg
            print(f"[*] Your status is now '{arg}'.")
        else:
            print("[*] Usage: /status online | /status away")

    elif cmd == "/help":
        print(HELP_TEXT)

    elif cmd == "/quit":
        state.running = False

    else:
        print(f"[*] Unknown command '{cmd}'. Type /help for a list of commands.")


def run_ui(state: AppState):
    """Run main console input loop with prompt_toolkit + patch_stdout()."""
    session = PromptSession()
    print("[*] Type /help to see all commands.")

    with patch_stdout():
        while state.running:
            try:
                line = session.prompt(lambda: _get_prompt(state)).strip()
            except (KeyboardInterrupt, EOFError):
                state.running = False
                break

            if not line:
                continue

            if line.startswith("/"):
                _handle_command(state, line)
            else:
                network.send_chat_message(state, line)
