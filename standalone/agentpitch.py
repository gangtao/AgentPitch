"""Start of the standalone program: the `agent-pitch` command with its own Python (issue #314).

Without arguments it starts the server on a free port, keeps the data in ~/AgentPitch and opens the browser.
With arguments it is the `agent-pitch` command.
"""
from __future__ import annotations

import multiprocessing
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

PORT = 8765


def _free_port(first: int) -> int:
    for port in range(first, first + 50):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise SystemExit("No free port between 8765 and 8814.")


def _open_browser(url: str) -> None:
    direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(120):
        try:
            direct.open(f"{url}/api/health", timeout=1).close()
            break
        except OSError:
            time.sleep(0.5)
    webbrowser.open(url)


def _start_everything() -> None:
    port = _free_port(int(os.environ.get("AGENTPITCH_PORT", PORT)))
    data = Path(os.environ.get("AGENTPITCH_DATA", Path.home() / "AgentPitch"))
    data.mkdir(parents=True, exist_ok=True)
    url = f"http://localhost:{port}"
    print(f"\n  Agent Pitch runs at {url}\n  Teams, tactics and matches are in {data}\n  Close this window or press Ctrl+C to stop.\n", flush=True)
    if not os.environ.get("AGENTPITCH_NO_BROWSER"):
        threading.Thread(target=_open_browser, args=(url,), daemon=True).start()
    sys.argv = [sys.argv[0], "serve", "--port", str(port), "--data-dir", str(data)]


def main() -> None:
    multiprocessing.freeze_support()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")      # the Windows console has another default
    # The app starts matches with `sys.executable -m src.cli …`. Here that is this program.
    if sys.argv[1:3] == ["-m", "src.cli"]:
        del sys.argv[1:3]
    if len(sys.argv) == 1:
        _start_everything()
    from src.cli import main as cli
    cli()


if __name__ == "__main__":
    main()
