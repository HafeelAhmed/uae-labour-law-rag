"""Starts the full local version for start.cmd and stops only what it started.

Run: uv run python -m uae_rag.start
"""

import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

from uae_rag import app
from uae_rag.index import INDEX
from uae_rag.models import PASSAGES, ROOT

PAGE_PORT = 8000
OLLAMA_PORT = 11434
OLLAMA_LOG = ROOT / "build" / "ollama.log"
# Without these two the server slowly takes several GB of memory.
MEMORY = {"LLAMA_ARG_CACHE_RAM": "0", "LLAMA_ARG_CTX_CHECKPOINTS": "4"}
PAGE_BUSY = f"""Port {PAGE_PORT} is already in use, so the page cannot start.
- Is this page already open in another black window? Use that one: http://127.0.0.1:{PAGE_PORT}
- If not, close the other program that uses the port, or restart the computer. Then try again."""
OLLAMA_RUNS = """Ollama is already running. This program did not start it, so it will not stop it.
For written answers it has to start with settings that save memory:
  1. Right-click the Ollama icon near the clock and choose "Quit Ollama".
     If you started it in another window, press Ctrl+C there.
  2. Come back here and press Enter.
Or type s and press Enter to go on with search only."""
NO_OLLAMA = """Ollama is not installed. It runs the language model that writes the answers.
  1. Get it for free from https://ollama.com/download and install it.
  2. Open PowerShell and run once: ollama pull qwen3.5:4b   (3.3 GB)
  3. Quit Ollama (icon near the clock) and start this file again.
Going on with search only."""
OLLAMA_FAILED = f"""Ollama did not start. Going on with search only.
What it said is in {OLLAMA_LOG}"""


def listening(port: int) -> bool:
    with socket.socket() as connection:
        connection.settimeout(1)
        return connection.connect_ex(("127.0.0.1", port)) == 0


def find_ollama() -> str | None:
    """The program on PATH, or where its Windows installer puts it."""
    usual = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
    return shutil.which("ollama") or (str(usual) if usual.is_file() else None)


def wait_until_free(port: int) -> bool:
    """Ask the user to quit Ollama. False means: go on with search only."""
    while listening(port):
        print(OLLAMA_RUNS)
        try:
            if input("> ").strip().lower() == "s":
                return False
        except EOFError:  # nobody can answer
            return False
    return True


def stop(server: subprocess.Popen[bytes]) -> None:
    """Stop the Ollama that this program started, with the model process under it."""
    if server.poll() is None and sys.platform == "win32":
        command = ["taskkill", "/PID", str(server.pid), "/T", "/F"]
        subprocess.run(command, capture_output=True, check=False)  # noqa: S603
    elif server.poll() is None:
        server.terminate()
    server.wait(timeout=30)


def start_ollama(
    program: str, port: int = OLLAMA_PORT, seconds: float = 30
) -> subprocess.Popen[bytes] | None:
    """Start the server and wait until it answers. None means that it did not."""
    OLLAMA_LOG.parent.mkdir(exist_ok=True)
    settings = {**os.environ, **MEMORY, "OLLAMA_HOST": f"127.0.0.1:{port}"}
    with OLLAMA_LOG.open("wb") as log:
        server = subprocess.Popen(  # noqa: S603
            [program, "serve"], env=settings, stdin=subprocess.DEVNULL, stdout=log, stderr=log
        )
    until = time.monotonic() + seconds
    while time.monotonic() < until and server.poll() is None:
        if listening(port):
            return server
        time.sleep(0.2)
    stop(server)
    return None


def open_when_ready(url: str) -> None:
    """Open the browser as soon as the page answers."""
    for _ in range(120):
        try:
            with urllib.request.urlopen(f"{url}/health", timeout=1):  # noqa: S310
                webbrowser.open(url)
                return
        except (urllib.error.URLError, TimeoutError):
            time.sleep(0.5)


def main() -> None:
    if not PASSAGES.exists() or not INDEX.exists():
        raise SystemExit(f"{app.SETUP}\nHow to open PowerShell in this folder: README.md, 'Setup'.")
    if listening(PAGE_PORT):
        raise SystemExit(PAGE_BUSY)
    server = None
    if wait_until_free(OLLAMA_PORT):
        program = find_ollama()
        if program is None:
            print(NO_OLLAMA)
        else:
            print("Starting Ollama ...", flush=True)
            server = start_ollama(program)
            if server is None:
                print(OLLAMA_FAILED)
    url = f"http://127.0.0.1:{PAGE_PORT}"
    threading.Thread(target=open_when_ready, args=(url,), daemon=True).start()
    try:
        app.main(["--port", str(PAGE_PORT), *([] if server else ["--search-only"])])
    except KeyboardInterrupt:
        pass
    finally:
        if server:
            stop(server)
            print("Stopped the page and Ollama.")


if __name__ == "__main__":
    main()
