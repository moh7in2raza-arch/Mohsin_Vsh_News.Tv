from src.app.infrastructure.repositories._sql import fetch_all, fetch_one

_FROM = """
    FROM journal_lines jl
    JOIN journal_entries je ON je.id = jl.entry_id
    JOIN voucher_headers vh ON vh.id = je.voucher_id
"""


class ReportRepository:
    def __init__(self, conn):
        self.conn = conn

    def trial_balance(self, as_of) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT a.code, a.name,
                      GREATEST(SUM(jl.debit) - SUM(jl.credit), 0)  AS debit,
                      GREATEST(SUM(jl.credit) - SUM(jl.debit), 0)  AS credit"""
            + _FROM
            + """ JOIN accounts a ON a.id = jl.account_id
                  WHERE vh.voucher_date <= %s
                  GROUP BY a.code, a.name ORDER BY a.code""",
            (as_of,),
        )

    def ledger_opening(self, account_id, date_from):
        row = fetch_one(
            self.conn,
            "SELECT COALESCE(SUM(jl.debit) - SUM(jl.credit), 0) AS net" + _FROM
            + " WHERE jl.account_id = %s AND vh.voucher_date < %s",
            (account_id, date_from),
        )
        return row["net"]

    def ledger_rows(self, account_id, date_from, date_to) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT vh.voucher_date AS entry_date,
                      vh.voucher_no,
                      COALESCE(vh.cheque_no, '') AS cheque_no,
                      vh.cheque_date,
                      COALESCE(vh.party_name, '') AS party_name,
                      je.kind,
                      vh.narration,
                      jl.debit,
                      jl.credit""" + _FROM
            + """ WHERE jl.account_id = %s AND vh.voucher_date BETWEEN %s AND %s
                  ORDER BY vh.voucher_date, je.id, jl.id""",
            (account_id, date_from, date_to),
        )

    def opening_balances(self, account_id, date_from):
        has_table = self.conn.execute(
            """SELECT EXISTS (
                   SELECT 1 FROM information_schema.tables
                   WHERE table_name = 'account_opening_balances'
               )"""
        ).fetchone()[0]
        if has_table:
            row = fetch_one(
                self.conn,
                """SELECT COALESCE(SUM(debit) - SUM(credit), 0) AS net
                   FROM account_opening_balances
                   WHERE account_id = %s AND effective_date < %s""",
                (account_id, date_from),
            )
            return row["net"]
        row = fetch_one(
            self.conn,
            """SELECT COALESCE(opening_balance, 0) AS net
               FROM accounts
               WHERE id = %s AND opening_balance_date < %s""",
            (account_id, date_from),
        )
        return row["net"] if row else 0

    def general_ledger(self, date_from, date_to) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT a.code, a.name,
                      COALESCE((
                          SELECT SUM(ob.debit) - SUM(ob.credit)
                          FROM account_opening_balances ob
                          WHERE ob.account_id = a.id AND ob.effective_date < %s
                      ), 0) +
                      COALESCE((
                          SELECT SUM(jl.debit) - SUM(jl.credit)
                          FROM journal_lines jl
                          JOIN journal_entries je ON je.id = jl.entry_id
                          JOIN voucher_headers vh ON vh.id = je.voucher_id
                          WHERE jl.account_id = a.id AND vh.voucher_date < %s
                      ), 0) AS opening_balance,
                      COALESCE((
                          SELECT SUM(jl.debit) FROM journal_lines jl
                          JOIN journal_entries je ON je.id = jl.entry_id
                          JOIN voucher_headers vh ON vh.id = je.voucher_id
                          WHERE jl.account_id = a.id
                            AND vh.voucher_date BETWEEN %s AND %s
                      ), 0) AS debit,
                      COALESCE((
                          SELECT SUM(jl.credit) FROM journal_lines jl
                          JOIN journal_entries je ON je.id = jl.entry_id
                          JOIN voucher_headers vh ON vh.id = je.voucher_id
                          WHERE jl.account_id = a.id
                            AND vh.voucher_date BETWEEN %s AND %s
                      ), 0) AS credit
               FROM accounts a
               WHERE a.is_active
               ORDER BY a.code""",
            (date_from, date_from, date_from, date_to, date_from, date_to),
        )

    def profit_and_loss(self, date_from, date_to) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT a.code, a.name, a.type,
                      COALESCE(SUM(jl.credit) - SUM(jl.debit), 0) AS income_amount,
                      COALESCE(SUM(jl.debit) - SUM(jl.credit), 0) AS expense_amount
               FROM accounts a
               JOIN journal_lines jl ON jl.account_id = a.id
               JOIN journal_entries je ON je.id = jl.entry_id
               JOIN voucher_headers vh ON vh.id = je.voucher_id
               WHERE a.type IN ('Income','Expense')
                 AND vh.voucher_date BETWEEN %s AND %s
               GROUP BY a.code, a.name, a.type
               HAVING SUM(jl.debit) <> 0 OR SUM(jl.credit) <> 0
               ORDER BY a.type, a.code""",
            (date_from, date_to),
        )

    def balance_sheet(self, as_of) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT a.code, a.name, a.type,
                      COALESCE(SUM(jl.debit) - SUM(jl.credit), 0) AS net
               FROM accounts a
               LEFT JOIN journal_lines jl ON jl.account_id = a.id
               LEFT JOIN journal_entries je ON je.id = jl.entry_id
               LEFT JOIN voucher_headers vh ON vh.id = je.voucher_id
                  AND vh.voucher_date <= %s
               WHERE a.type IN ('Asset','Liability','Equity')
               GROUP BY a.code, a.name, a.type
               HAVING SUM(jl.debit) - SUM(jl.credit) <> 0
                  OR a.type IN ('Asset','Liability','Equity')
               ORDER BY a.type, a.code""",
            (as_of,),
        )
