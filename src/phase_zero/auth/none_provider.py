"""Anonymous local-user provider — default for personal/local deploy."""
from __future__ import annotations

from phase_zero.auth.base import User


class NoneAuthProvider:
    name = "none"

    def current_user(self) -> User:
        return User(
            username="local",
            display_name="Local User",
            groups=("local",),
            is_anonymous=True,
        )
