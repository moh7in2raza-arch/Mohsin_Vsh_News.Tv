from src.app.infrastructure.database.connection import get_connection


from contextlib import contextmanager
from datetime import datetime

from src.app.infrastructure.database.connection import get_connection


class UserRepository:
    def __init__(self, conn=None):
        self._external_conn = conn

    @contextmanager
    def _connection(self):
        if self._external_conn is not None:
            yield self._external_conn
        else:
            with get_connection() as conn:
                yield conn

    def get_by_username(self, username: str) -> dict | None:
        with self._connection() as conn:
            row = conn.execute(
                """
                SELECT
                    id,
                    username,
                    password_hash,
                    is_active,
                    must_change_password,
                    failed_attempts,
                    locked_until
                FROM users
                WHERE username = %s
                FOR UPDATE
                """,
                (username,),
            ).fetchone()

        if row is None:
            return None
        return {
            "id": row[0],
            "username": row[1],
            "password_hash": row[2],
            "is_active": row[3],
            "must_change_password": row[4],
            "failed_attempts": row[5],
            "locked_until": row[6],
        }

    def get_by_id(self, user_id: int) -> dict | None:
        with self._connection() as conn:
            row = conn.execute(
                """
                SELECT id, username, password_hash, is_active,
                       must_change_password, failed_attempts, locked_until
                FROM users
                WHERE id = %s
                FOR UPDATE
                """,
                (user_id,),
            ).fetchone()
        if row is None:
            return None
        return {
            "id": row[0],
            "username": row[1],
            "password_hash": row[2],
            "is_active": row[3],
            "must_change_password": row[4],
            "failed_attempts": row[5],
            "locked_until": row[6],
        }

    def record_failed_attempt(
        self, user_id: int, threshold: int, lockout_minutes: int
    ) -> tuple[int, datetime | None]:
        with self._connection() as conn:
            row = conn.execute(
                """
                UPDATE users
                SET failed_attempts = failed_attempts + 1,
                    locked_until = CASE
                        WHEN failed_attempts + 1 >= %s
                        THEN now() + (%s * interval '1 minute')
                        ELSE NULL
                    END
                WHERE id = %s
                RETURNING failed_attempts, locked_until
                """,
                (threshold, lockout_minutes, user_id),
            ).fetchone()
        return row[0], row[1]

    def reset_failed_attempts(self, user_id: int) -> None:
        with self._connection() as conn:
            conn.execute(
                "UPDATE users SET failed_attempts = 0, locked_until = NULL "
                "WHERE id = %s",
                (user_id,),
            )

    def update_password(self, user_id: int, password_hash: str) -> None:
        with self._connection() as conn:
            cursor = conn.execute(
                """
                UPDATE users
                SET password_hash = %s, must_change_password = FALSE,
                    failed_attempts = 0, locked_until = NULL
                WHERE id = %s
                """,
                (password_hash, user_id),
            )
        if cursor.rowcount != 1:
            raise RuntimeError("The user account no longer exists")