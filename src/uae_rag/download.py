"""Downloads the official PDFs and checks them.

Run: uv run python -m uae_rag.download
"""

import hashlib
import urllib.request
from pathlib import Path

from uae_rag.files import write_atomic
from uae_rag.models import RAW, load_sources


class ChecksumError(Exception):
    """A downloaded file is not the one this project was built with."""


def fetch(url: str, target: Path, sha256: str) -> bool:
    """Download one file unless a correct copy is there. Returns True if it was downloaded."""
    if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == sha256:
        return False
    if not url.startswith("https://"):
        raise ValueError(f"not an https address: {url}")
    with urllib.request.urlopen(url, timeout=60) as response:  # noqa: S310 - https checked above
        content = response.read()
    found = hashlib.sha256(content).hexdigest()
    if found != sha256:
        raise ChecksumError(
            f"{target.name}: expected {sha256[:12]}, got {found[:12]}. "
            "The publisher may have changed the file; for the PDFs see docs/DATA.md."
        )
    write_atomic(target, content)
    return True


def main() -> None:
    """Fetch every file listed in data/sources.json."""
    for file in load_sources().files:
        new = fetch(file.url, RAW / file.name, file.sha256)
        print(f"{'downloaded' if new else 'already here'}: {file.name}")


if __name__ == "__main__":
    main()
