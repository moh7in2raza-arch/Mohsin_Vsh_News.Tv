from src.app.infrastructure.repositories._sql import fetch_all, fetch_one

_TABLES = {"customer": "customers", "supplier": "suppliers"}


class PartyRepository:
    def __init__(self, conn):
        self.conn = conn

    def list_active(self, party_type: str) -> list[dict]:
        table = _TABLES[party_type]
        return fetch_all(
            self.conn,
            f"""SELECT id, code, name, phone, email, is_active
                FROM {table} WHERE is_active ORDER BY code""",
        )

    def get_active(self, party_type: str, party_id: int):
        table = _TABLES[party_type]
        return fetch_one(
            self.conn,
            f"SELECT id, code, name FROM {table} WHERE id = %s AND is_active",
            (party_id,),
        )

    def code_exists(self, party_type: str, code: str) -> bool:
        table = _TABLES[party_type]
        return self.conn.execute(
            f"SELECT 1 FROM {table} WHERE code = %s",
            (code,),
        ).fetchone() is not None

    def insert(self, party_type: str, code: str, name: str, phone: str, email: str) -> int:
        table = _TABLES[party_type]
        row = self.conn.execute(
            f"""INSERT INTO {table} (code, name, phone, email)
                VALUES (%s, %s, %s, %s) RETURNING id""",
            (code, name, phone, email),
        ).fetchone()
        return row[0]
