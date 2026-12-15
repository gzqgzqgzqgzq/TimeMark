"""Create an offline configuration without importing the app or exposing a key."""

import os
import secrets
from pathlib import Path


def create_config(root: Path) -> bool:
    template = (root / ".env.example").read_text(encoding="utf-8")
    marker = "JWT_SECRET=\n"
    if template.count(marker) != 1:
        raise ValueError("Expected one blank JWT_SECRET in .env.example")
    config = template.replace(marker, f"JWT_SECRET={secrets.token_urlsafe(48)}\n")
    try:
        # Exclusive creation also protects a previously configured cloud installation.
        fd = os.open(root / ".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return False
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(config)
    return True


if __name__ == "__main__":
    if create_config(Path(__file__).resolve().parents[1]):
        print("Created backend/.env with a random local signing key.")
    else:
        print("Existing backend/.env left unchanged. Check its settings before starting.")
