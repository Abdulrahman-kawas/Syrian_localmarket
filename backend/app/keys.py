"""Print fresh secrets for ``.env``. Reads nothing and stores nothing.

python -m app.keys
"""

from __future__ import annotations

import secrets


def generate() -> dict[str, str]:
    """64 hexadecimal characters each, as docs/CONTRACT.md section 12 asks."""
    return {
        name: secrets.token_hex(32) for name in ("JWT_SECRET_KEY", "PROOF_PEPPER", "QR_SIGNING_KEY")
    }


if __name__ == "__main__":
    for name, value in generate().items():
        print(f"{name}={value}")
