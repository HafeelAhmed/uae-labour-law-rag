"""Downloading, data shapes and the committed summary."""

import hashlib
import io
import json
import urllib.request
from pathlib import Path

import pytest
from pydantic import ValidationError

from uae_rag.download import ChecksumError, fetch
from uae_rag.models import SUMMARY, Passage, load_sources

CONTENT = b"law"
SHA = hashlib.sha256(CONTENT).hexdigest()


def fake_web(monkeypatch: pytest.MonkeyPatch, content: bytes) -> None:
    monkeypatch.setattr(urllib.request, "urlopen", lambda url, timeout: io.BytesIO(content))


def test_fetch_saves_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_web(monkeypatch, CONTENT)
    target = tmp_path / "raw" / "law.pdf"
    assert fetch("https://example.org/law.pdf", target, SHA)
    assert target.read_bytes() == CONTENT
    assert not fetch("https://example.org/law.pdf", target, SHA)


def test_wrong_checksum_keeps_the_old_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_web(monkeypatch, b"changed")
    target = tmp_path / "law.pdf"
    target.write_bytes(b"old")
    with pytest.raises(ChecksumError):
        fetch("https://example.org/law.pdf", target, SHA)
    assert target.read_bytes() == b"old"


def test_only_https(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="https"):
        fetch("file:///etc/hosts", tmp_path / "x.pdf", SHA)


def test_unknown_field_is_an_error() -> None:
    with pytest.raises(ValidationError, match="extra"):
        Passage.model_validate({"surprise": 1})


def test_summary_matches_sources_and_has_no_gaps() -> None:
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    sources = load_sources()
    for file in sources.files:
        assert summary["sha256"][file.name] == file.sha256
    for document in sources.documents:
        entry = summary["documents"][document.id]
        assert entry["en"]["articles"] == entry["ar"]["articles"] == document.articles
        assert entry["only_in_english"] == entry["only_in_arabic"] == []
