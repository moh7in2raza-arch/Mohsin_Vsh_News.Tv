from src.app.infrastructure.repositories._sql import fetch_all, fetch_one


class TaxCodeRepository:
    def __init__(self, conn):
        self.conn = conn

    def list_active(self, tax_type=None) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT tc.id, tc.code, tc.name, tc.tax_type, tc.rate,
                      tc.account_id, a.code AS account_code,
                      a.name AS account_name
               FROM tax_codes tc
               JOIN accounts a ON a.id = tc.account_id
               WHERE tc.is_active
                 AND (%s::text IS NULL OR tc.tax_type = %s)
               ORDER BY tc.code""",
            (tax_type, tax_type),
        )

    def get_active(self, tax_code_id: int):
        return fetch_one(
            self.conn,
            """SELECT id, code, name, tax_type, rate, account_id
               FROM tax_codes WHERE id = %s AND is_active""",
            (tax_code_id,),
        )

    def insert(
        self, code: str, name: str, tax_type: str, rate, account_id: int
    ) -> int:
        row = self.conn.execute(
            """INSERT INTO tax_codes (code, name, tax_type, rate, account_id)
               VALUES (%s, %s, %s, %s, %s) RETURNING id""",
            (code, name, tax_type, rate, account_id),
        ).fetchone()
        return row[0]

    def code_exists(self, code: str) -> bool:
        return self.conn.execute(
            "SELECT 1 FROM tax_codes WHERE code = %s", (code,)
        ).fetchone() is not None
