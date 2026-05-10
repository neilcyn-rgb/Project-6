"""SecretsProvider Protocol + factory."""
from __future__ import annotations

import os
from typing import Protocol


class SecretsProvider(Protocol):
    name: str

    def get(self, key: str) -> str | None: ...


def build_secrets_provider() -> SecretsProvider:
    backend = os.environ.get("PHASE_ZERO_SECRETS", "env").lower()
    if backend == "env":
        from phase_zero.secrets.env_provider import EnvSecretsProvider
        return EnvSecretsProvider()
    if backend == "file":
        from phase_zero.secrets.file_provider import FileSecretsProvider
        return FileSecretsProvider()
    if backend == "vault":
        from phase_zero.secrets.vault_provider import VaultSecretsProvider
        return VaultSecretsProvider()
    raise ValueError(f"unknown PHASE_ZERO_SECRETS={backend!r}")
