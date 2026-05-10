"""AuthProvider Protocol + factory."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class User:
    username: str
    display_name: str
    groups: tuple[str, ...] = field(default_factory=tuple)
    is_anonymous: bool = False


class AuthProvider(Protocol):
    name: str

    def current_user(self) -> User: ...


def build_auth_provider() -> AuthProvider:
    backend = os.environ.get("PHASE_ZERO_AUTH", "none").lower()
    if backend == "none":
        from phase_zero.auth.none_provider import NoneAuthProvider
        return NoneAuthProvider()
    if backend == "local":
        from phase_zero.auth.streamlit_authenticator import StreamlitAuthenticatorProvider
        return StreamlitAuthenticatorProvider()
    if backend == "oidc_header":
        from phase_zero.auth.oidc_header import OidcHeaderAuthProvider
        return OidcHeaderAuthProvider()
    raise ValueError(f"unknown PHASE_ZERO_AUTH={backend!r}")
