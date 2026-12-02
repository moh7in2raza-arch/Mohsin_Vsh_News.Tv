from datetime import datetime, timedelta, timezone

import pytest
from argon2 import PasswordHasher

from src.app.application.services.auth_service import (
    AuthError,
    AuthService,
    MAX_LOGIN_ATTEMPTS,
)


class _Users:
    def __init__(self, state):
        self.state = state

    def get_by_username(self, username):
        if self.state["username"] != username:
            return None
        return dict(self.state)

    def get_by_id(self, user_id):
        return dict(self.state) if user_id == self.state["id"] else None

    def record_failed_attempt(self, user_id, threshold, lockout_minutes):
        self.state["failed_attempts"] += 1
        if self.state["failed_attempts"] >= threshold:
            self.state["locked_until"] = datetime.now(timezone.utc) + timedelta(
                minutes=lockout_minutes
            )
        return self.state["failed_attempts"], self.state["locked_until"]

    def reset_failed_attempts(self, user_id):
        self.state["failed_attempts"] = 0
        self.state["locked_until"] = None

    def update_password(self, user_id, password_hash):
        self.state["password_hash"] = password_hash
        self.state["must_change_password"] = False
        self.reset_failed_attempts(user_id)


class _Audit:
    def __init__(self, entries):
        self.entries = entries

    def record(self, user_id, action, entity=None, entity_id=None):
        self.entries.append((user_id, action, entity, entity_id))


class _Permissions:
    def codes_for_user(self, user_id):
        return frozenset({"employee.view"})


class _UnitOfWork:
    def __init__(self, state, entries):
        self.users = _Users(state)
        self.audit = _Audit(entries)
        self.permissions = _Permissions()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def _service():
    hasher = PasswordHasher()
    state = {
        "id": 7,
        "username": "operator",
        "password_hash": hasher.hash("correct-password"),
        "is_active": True,
        "must_change_password": True,
        "failed_attempts": 0,
        "locked_until": None,
    }
    entries = []
    service = AuthService(lambda: _UnitOfWork(state, entries))
    return service, state, entries


def test_login_lockout_is_audited_and_blocks_correct_password():
    service, state, entries = _service()

    for _ in range(MAX_LOGIN_ATTEMPTS):
        with pytest.raises(AuthError, match="Invalid username or password"):
            service.login("operator", "wrong-password")

    assert state["failed_attempts"] == MAX_LOGIN_ATTEMPTS
    assert state["locked_until"] > datetime.now(timezone.utc)
    assert sum(action == "auth.login_failed" for _, action, _, _ in entries) == 5
    assert sum(action == "auth.account_locked" for _, action, _, _ in entries) == 1

    with pytest.raises(AuthError, match="temporarily locked"):
        service.login("operator", "correct-password")

    assert entries[-1][1] == "auth.login_locked"


def test_expired_lockout_resets_counter_before_another_failed_attempt():
    service, state, _ = _service()
    state["failed_attempts"] = MAX_LOGIN_ATTEMPTS
    state["locked_until"] = datetime.now(timezone.utc) - timedelta(seconds=1)

    with pytest.raises(AuthError, match="Invalid username or password"):
        service.login("operator", "wrong-password")

    assert state["failed_attempts"] == 1
    assert state["locked_until"] is None


def test_forced_password_change_updates_password_and_session():
    service, state, entries = _service()
    session = service.login("operator", "correct-password")

    assert session.must_change_password is True
    changed = service.change_password(
        session, "correct-password", "a-new-password-long-enough"
    )

    assert changed.must_change_password is False
    assert service.current_session == changed
    assert PasswordHasher().verify(
        state["password_hash"], "a-new-password-long-enough"
    )
    assert entries[-1][1] == "auth.password_changed"


def test_password_change_rejects_short_or_incorrect_password():
    service, _, _ = _service()
    session = service.login("operator", "correct-password")

    with pytest.raises(AuthError, match="at least"):
        service.change_password(session, "correct-password", "short")
    with pytest.raises(AuthError, match="incorrect"):
        service.change_password(
            session, "wrong-password", "a-new-password-long-enough"
        )


def test_unknown_user_login_is_audited():
    service, _, entries = _service()

    with pytest.raises(AuthError, match="Invalid username or password"):
        service.login("missing", "wrong-password")

    assert entries == [(None, "auth.login_failed", "missing", None)]
