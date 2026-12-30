"""Secrets for a developer's machine: made once, kept in a git-ignored file.

Nobody has to invent keys to try the project, and no key that works anywhere real is ever
committed. The API and the worker may start at the same moment, so the file appears
complete or not at all and the first one wins.
"""

from __future__ import annotations

import contextlib
import os
import tempfile
from pathlib import Path

from app.keys import generate


def _read(path: Path) -> dict[str, str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return dict(line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))


def load_or_create(path: Path) -> dict[str, str]:
    """Return the three development secrets, creating the file on first use."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        text = "# Made for this machine only. Never copy these to a server.\n"
        text += "".join(f"{name}={value}\n" for name, value in generate().items())
        handle, partial = tempfile.mkstemp(dir=path.parent, prefix=".local-keys-")
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as file:
                file.write(text)
            with contextlib.suppress(FileExistsError):  # another process was faster
                os.link(partial, path)
        finally:
            os.unlink(partial)
    return _read(path)
