"""Read secrets from files mounted under /run/secrets/ (Docker / k8s)."""
from __future__ import annotations

import os
from pathlib import Path


class FileSecretsProvider:
    name = "file"

    def __init__(self, base_dir: str = "/run/secrets") -> None:
        self.base_dir = Path(base_dir)

    def get(self, key: str) -> str | None:
        # /run/secrets/<lowercase_key>; also accept the original casing.
        for candidate in (key.lower(), key):
            p = self.base_dir / candidate
            if p.exists():
                try:
                    return p.read_text(encoding="utf-8").strip()
                except OSError:
                    return None
        # Fall back to env if the file isn't mounted (dev-friendly).
        return os.environ.get(key)
