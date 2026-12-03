from src.app.infrastructure.repositories._sql import fetch_all


class AccountRepository:
    def __init__(self, conn):
        self.conn = conn

    def list_all(self, active_only=True) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT id, code, name, type, normal_balance, is_active
               FROM accounts WHERE (NOT %s OR is_active) ORDER BY code""",
            (active_only,),
        )

    def code_exists(self, code: str) -> bool:
        return self.conn.execute(
            "SELECT 1 FROM accounts WHERE code = %s", (code,)
        ).fetchone() is not None

    def insert(self, code, name, account_type, normal_balance) -> int:
        has_header = self.conn.execute(
            """SELECT EXISTS (
                   SELECT 1 FROM information_schema.columns
                   WHERE table_name = 'accounts' AND column_name = 'header_id'
               )"""
        ).fetchone()[0]
        if has_header:
            header = self.conn.execute(
                """SELECT id FROM account_headers
                   WHERE type = %s ORDER BY id LIMIT 1""",
                (account_type,),
            ).fetchone()
            if header is None:
                raise ValueError("No account head exists for this account type")
            row = self.conn.execute(
                """INSERT INTO accounts
                       (code, name, type, normal_balance, is_active, header_id)
                   VALUES (%s, %s, %s, %s, TRUE, %s) RETURNING id""",
                (code, name, account_type, normal_balance, header[0]),
            ).fetchone()
        else:
            row = self.conn.execute(
                """INSERT INTO accounts (code, name, type, normal_balance, is_active)
                   VALUES (%s, %s, %s, %s, TRUE) RETURNING id""",
                (code, name, account_type, normal_balance),
            ).fetchone()
        return row[0]

    def usable_ids(self, ids) -> set:
        rows = self.conn.execute(
            "SELECT id FROM accounts WHERE id = ANY(%s) AND is_active", (list(ids),)
        ).fetchall()
        return {r[0] for r in rows}

    def set_opening_balance(self, account_id: int, effective_date, debit, credit) -> None:
        has_table = self.conn.execute(
            """SELECT EXISTS (
                   SELECT 1 FROM information_schema.tables
                   WHERE table_name = 'account_opening_balances'
               )"""
        ).fetchone()[0]
        if has_table:
            self.conn.execute(
                """INSERT INTO account_opening_balances
                       (account_id, effective_date, debit, credit)
                   VALUES (%s, %s, %s, %s)
                   ON CONFLICT (account_id, effective_date) DO UPDATE SET
                       debit = EXCLUDED.debit, credit = EXCLUDED.credit""",
                (account_id, effective_date, debit, credit),
            )
        else:
            net = debit - credit
            self.conn.execute(
                """UPDATE accounts
                   SET opening_balance = %s, opening_balance_date = %s
                   WHERE id = %s""",
                (net, effective_date, account_id),
            )
    