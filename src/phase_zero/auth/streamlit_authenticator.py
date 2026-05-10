"""streamlit-authenticator provider — STUB until v0.3."""
from __future__ import annotations

from phase_zero.auth.base import User


class StreamlitAuthenticatorProvider:
    name = "local"

    def current_user(self) -> User:
        raise NotImplementedError("local-auth provider is wired in v0.3")
