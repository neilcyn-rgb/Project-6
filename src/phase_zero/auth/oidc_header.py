"""OIDC-via-reverse-proxy provider.

Trusts X-Forwarded-User / X-Forwarded-Groups headers set by an upstream
oauth2-proxy (or enclave SSO) terminator. Streamlit cannot read inbound
HTTP headers directly; the production deployment uses a thin sidecar
that writes the user identity into a per-session file the app reads.

v0.1 status: STUB. Implementation lands when the hardened deploy is
actually being stood up.
"""
from __future__ import annotations

from phase_zero.auth.base import User


class OidcHeaderAuthProvider:
    name = "oidc_header"

    def current_user(self) -> User:
        raise NotImplementedError(
            "OIDC-header provider implementation is deferred to enclave-deploy time"
        )
