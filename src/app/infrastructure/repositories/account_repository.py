from src.app.infrastructure.repositories._sql import fetch_all, fetch_one


class AccountRepository:
    def __init__(self, conn):
        self.conn = conn

    def list_all(self, active_only=True) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT a.id, a.code, a.name, a.type, a.normal_balance, a.is_active,
                      h.name AS header_name, a.opening_balance,
                      a.opening_balance_date,
                      CASE WHEN a.opening_balance_date <= CURRENT_DATE
                           THEN a.opening_balance ELSE 0 END
                      + COALESCE((
                          SELECT SUM(jl.debit - jl.credit)
                          FROM journal_lines jl
                          JOIN journal_entries je ON je.id = jl.entry_id
                          JOIN voucher_headers vh ON vh.id = je.voucher_id
                          WHERE jl.account_id = a.id
                            AND vh.voucher_date >= a.opening_balance_date
                            AND vh.voucher_date <= CURRENT_DATE
                      ), 0) AS current_balance
               FROM accounts a
               LEFT JOIN account_headers h ON h.id = a.header_id
               WHERE (NOT %s OR a.is_active)
               ORDER BY a.code""",
            (active_only,),
        )

    def list_headers(self) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT id, code, name, type
               FROM account_headers WHERE is_active ORDER BY type, code""",
        )

    def header_type(self, header_id: int):
        row = fetch_one(
            self.conn,
            "SELECT type FROM account_headers WHERE id = %s AND is_active",
            (header_id,),
        )
        return row["type"] if row else None

    def default_header_id(self, account_type: str):
        row = fetch_one(
            self.conn,
            """SELECT id FROM account_headers
               WHERE type = %s AND code = %s AND is_active""",
            (account_type, f"{account_type.upper()}_OTHER"),
        )
        return row["id"] if row else None

    def header_id_by_code(self, code: str):
        row = fetch_one(
            self.conn,
            "SELECT id FROM account_headers WHERE code = %s AND is_active",
            (code,),
        )
        return row["id"] if row else None

    def code_exists(self, code: str) -> bool:
        return self.conn.execute(
            "SELECT 1 FROM accounts WHERE code = %s", (code,)
        ).fetchone() is not None

    def name_exists(self, name: str, account_type: str) -> bool:
        return self.conn.execute(
            """SELECT 1 FROM accounts
               WHERE lower(name) = lower(%s) AND type = %s""",
            (name, account_type),
        ).fetchone() is not None

    def insert(
        self, code, name, account_type, normal_balance, header_id=None,
        opening_balance=0, opening_balance_date=None,
    ) -> int:
        row = self.conn.execute(
            """INSERT INTO accounts
                   (code, name, type, normal_balance, is_active, header_id,
                    opening_balance, opening_balance_date)
               VALUES (%s, %s, %s, %s, TRUE, %s, %s,
                       COALESCE(%s, CURRENT_DATE))
               RETURNING id""",
            (
                code, name, account_type, normal_balance, header_id,
                opening_balance, opening_balance_date,
            ),
        ).fetchone()
        return row[0]

    def update_opening_balance(
        self, account_id: int, amount, effective_date
    ) -> bool:
        row = self.conn.execute(
            """UPDATE accounts
               SET opening_balance = %s, opening_balance_date = %s
               WHERE id = %s
               RETURNING id""",
            (amount, effective_date, account_id),
        ).fetchone()
        return row is not None

    def usable_ids(self, ids) -> set:
        rows = self.conn.execute(
            "SELECT id FROM accounts WHERE id = ANY(%s) AND is_active", (list(ids),)
        ).fetchall()
        return {r[0] for r in rows}

    def posting_details(self, ids) -> dict[int, dict]:
        rows = fetch_all(
            self.conn,
            """SELECT a.id, a.type, h.code AS header_code
               FROM accounts a
               LEFT JOIN account_headers h ON h.id = a.header_id
               WHERE a.id = ANY(%s) AND a.is_active""",
            (list(ids),),
        )
        return {row["id"]: row for row in rows}
    