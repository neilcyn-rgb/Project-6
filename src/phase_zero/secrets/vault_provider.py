"""HashiCorp Vault secrets provider — STUB until v0.4."""
from __future__ import annotations


class VaultSecretsProvider:
    name = "vault"

    def get(self, key: str) -> str | None:
        raise NotImplementedError("Vault provider is deferred to v0.4+")
