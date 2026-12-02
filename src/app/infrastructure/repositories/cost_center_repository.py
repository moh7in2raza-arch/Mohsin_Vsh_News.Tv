from src.app.infrastructure.repositories._sql import fetch_all


class CostCenterRepository:
    def __init__(self, conn):
        self.conn = conn

    def list_active(self) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT id, code, name, is_active
               FROM cost_centers
               WHERE is_active
               ORDER BY code""",
        )

    def insert(self, code: str, name: str) -> int:
        row = self.conn.execute(
            """INSERT INTO cost_centers (code, name)
               VALUES (%s, %s)
               RETURNING id""",
            (code, name),
        ).fetchone()
        return row[0]

    def active_ids(self, ids: set[int]) -> set[int]:
        if not ids:
            return set()
        rows = self.conn.execute(
            """SELECT id FROM cost_centers
               WHERE id = ANY(%s) AND is_active""",
            (list(ids),),
        ).fetchall()
        return {row[0] for row in rows}
