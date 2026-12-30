"""Safe file writing."""

import os
from pathlib import Path


def write_atomic(target: Path, content: bytes) -> None:
    """Write to a temporary file first, so a crash never leaves half a file."""
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_bytes(content)
    os.replace(temporary, target)
