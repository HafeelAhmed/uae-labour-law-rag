"""Starting and stopping, with a stand-in for Ollama."""

import socket
import sys
from pathlib import Path

import pytest

from uae_rag import start

FAKE = """
import os, socket, time
assert os.environ["LLAMA_ARG_CACHE_RAM"] == "0"
assert os.environ["LLAMA_ARG_CTX_CHECKPOINTS"] == "4"
host, port = os.environ["OLLAMA_HOST"].split(":")
server = socket.create_server((host, int(port)))
time.sleep(60)
"""


@pytest.fixture
def port() -> int:
    with socket.create_server(("127.0.0.1", 0)) as free:
        number: int = free.getsockname()[1]
    return number


@pytest.fixture(autouse=True)
def folder(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    monkeypatch.chdir(tmp_path)  # "python serve" runs the file "serve" from here
    monkeypatch.setattr(start, "OLLAMA_LOG", tmp_path / "ollama.log")
    return tmp_path


def test_ollama_starts_with_the_memory_settings_and_stops(folder: Path, port: int) -> None:
    (folder / "serve").write_text(FAKE, encoding="utf-8")
    server = start.start_ollama(sys.executable, port)
    assert server is not None and start.listening(port)
    start.stop(server)
    assert server.poll() is not None and not start.listening(port)


def test_ollama_that_fails_or_hangs_is_reported(folder: Path, port: int) -> None:
    (folder / "serve").write_text("raise SystemExit('broken')", encoding="utf-8")
    assert start.start_ollama(sys.executable, port) is None
    assert "broken" in start.OLLAMA_LOG.read_text(encoding="utf-8")
    (folder / "serve").write_text("import time; time.sleep(60)", encoding="utf-8")
    assert start.start_ollama(sys.executable, port, seconds=0.5) is None


def test_running_ollama_is_never_stopped(monkeypatch: pytest.MonkeyPatch, port: int) -> None:
    answers = iter(["", "S"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    with socket.create_server(("127.0.0.1", port)):
        assert start.wait_until_free(port) is False
        assert start.listening(port)
    assert start.wait_until_free(port) is True


def test_says_what_is_missing(monkeypatch: pytest.MonkeyPatch, folder: Path, port: int) -> None:
    monkeypatch.setattr(start, "PASSAGES", folder / "missing")
    with pytest.raises(SystemExit, match="uae_rag.download"):
        start.main()
    monkeypatch.setattr(start, "PASSAGES", folder)
    monkeypatch.setattr(start, "INDEX", folder)
    monkeypatch.setattr(start, "PAGE_PORT", port)
    with socket.create_server(("127.0.0.1", port)), pytest.raises(SystemExit, match="in use"):
        start.main()
