"""Read secrets from environment variables (default)."""
from __future__ import annotations

import os


class EnvSecretsProvider:
    name = "env"

    def get(self, key: str) -> str | None:
        v = os.environ.get(key)
        return v if v else None
