import logging
from dataclasses import replace
from datetime import datetime, timezone

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError

from src.app.application.session import Session
from src.app.infrastructure.database.unit_of_work import UnitOfWork

log = logging.getLogger(__name__)

MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_MINUTES = 15
MIN_PASSWORD_LENGTH = 12


class AuthError(Exception):
    pass


class AuthService:

    def __init__(self, uow_factory=UnitOfWork):
        self._uow_factory = uow_factory
        self._hasher = PasswordHasher()
        self._session: Session | None = None

    def login(self, username: str, password: str) -> Session:
        username = (username or "").strip()
        failure = None
        session = None
        with self._uow_factory() as uow:
            user = uow.users.get_by_username(username) if username else None
            if user is None:
                uow.audit.record(None, "auth.login_failed", username[:100] or None, None)
                failure = "Invalid username or password"
            else:
                locked_until = user["locked_until"]
                now = datetime.now(timezone.utc)
                if locked_until is not None and locked_until.tzinfo is None:
                    locked_until = locked_until.replace(tzinfo=timezone.utc)
                if locked_until is not None and locked_until > now:
                    uow.audit.record(
                        user["id"], "auth.login_locked", "user", user["id"]
                    )
                    failure = "Account temporarily locked; try again later."
                else:
                    if locked_until is not None:
                        uow.users.reset_failed_attempts(user["id"])
                    if not user["is_active"]:
                        uow.audit.record(
                            user["id"], "auth.login_denied", "user", user["id"]
                        )
                        failure = "User account is disabled"
                    elif not self._password_ok(user, password):
                        attempts, locked_until = uow.users.record_failed_attempt(
                            user["id"], MAX_LOGIN_ATTEMPTS, LOCKOUT_MINUTES
                        )
                        uow.audit.record(
                            user["id"], "auth.login_failed", "user", user["id"]
                        )
                        if attempts >= MAX_LOGIN_ATTEMPTS:
                            uow.audit.record(
                                user["id"], "auth.account_locked", "user", user["id"]
                            )
                        failure = "Invalid username or password"
                    else:
                        uow.users.reset_failed_attempts(user["id"])
                        permissions = uow.permissions.codes_for_user(user["id"])
                        uow.audit.record(
                            user["id"], "auth.login", "user", user["id"]
                        )
                        session = Session(
                            user_id=user["id"],
                            username=user["username"],
                            permissions=permissions,
                            must_change_password=bool(user["must_change_password"]),
                        )
        if failure is not None:
            raise AuthError(failure)
        if session is None:
            raise AuthError("Authentication could not be completed.")
        self._session = session
        return session

    def change_password(
        self, session: Session, current_password: str, new_password: str
    ) -> Session:
        if self._session is None or self._session.user_id != session.user_id:
            raise AuthError("Your session has expired; sign in again.")
        if len(new_password or "") < MIN_PASSWORD_LENGTH:
            raise AuthError(
                f"Password must be at least {MIN_PASSWORD_LENGTH} characters long."
            )

        failure = None
        with self._uow_factory() as uow:
            user = uow.users.get_by_id(session.user_id)
            if user is None:
                failure = "User account no longer exists."
            elif not self._password_ok(user, current_password):
                uow.audit.record(
                    session.user_id, "auth.password_change_failed", "user",
                    session.user_id,
                )
                failure = "Current password is incorrect."
            elif self._password_ok(user, new_password):
                failure = "Choose a password different from your current password."
            else:
                uow.users.update_password(
                    session.user_id, self._hasher.hash(new_password)
                )
                uow.audit.record(
                    session.user_id, "auth.password_changed", "user",
                    session.user_id,
                )
        if failure is not None:
            raise AuthError(failure)

        self._session = replace(session, must_change_password=False)
        return self._session

    def logout(self) -> None:
        if self._session is not None:
            try:
                with self._uow_factory() as uow:
                    uow.audit.record(self._session.user_id, "auth.logout", "user",
                                     self._session.user_id)
            except Exception:
                log.exception("Could not write logout audit record")
        self._session = None

    @property
    def current_session(self) -> Session | None:
        return self._session

    def _password_ok(self, user, password) -> bool:
        if not isinstance(password, str):
            return False
        try:
            return self._hasher.verify(user["password_hash"], password)
        except VerificationError:
            return False
            