from src.app.infrastructure.repositories._sql import fetch_all, fetch_one

_FROM = """
    FROM journal_lines jl
    JOIN journal_entries je ON je.id = jl.entry_id
    JOIN voucher_headers vh ON vh.id = je.voucher_id
"""


class ReportRepository:
    def __init__(self, conn):
        self.conn = conn

    def _opening_balances_sql(self, cutoff_operator: str) -> str:
        if cutoff_operator not in {"<", "<="}:
            raise ValueError("Unsupported opening-balance cutoff")

        has_table = self.conn.execute(
            """SELECT EXISTS (
                   SELECT 1 FROM information_schema.tables
                   WHERE table_schema = current_schema()
                     AND table_name = 'account_opening_balances'
               )"""
        ).fetchone()[0]
        if has_table:
            return f"""SELECT account_id,
                              SUM(debit) - SUM(credit) AS net
                       FROM account_opening_balances
                       WHERE effective_date {cutoff_operator} %s
                       GROUP BY account_id"""

        columns = {
            row[0]
            for row in self.conn.execute(
                """SELECT column_name
                   FROM information_schema.columns
                   WHERE table_schema = current_schema()
                     AND table_name = 'accounts'
                     AND column_name IN (
                         'opening_balance', 'opening_balance_date'
                     )"""
            ).fetchall()
        }
        if {"opening_balance", "opening_balance_date"} <= columns:
            return f"""SELECT id AS account_id,
                              COALESCE(opening_balance, 0) AS net
                       FROM accounts
                       WHERE opening_balance_date {cutoff_operator} %s
                         AND COALESCE(opening_balance, 0) <> 0"""
        return """SELECT NULL::bigint AS account_id,
                         0::numeric AS net
                  WHERE FALSE"""

    def trial_balance(self, as_of) -> list[dict]:
        opening_sql = self._opening_balances_sql("<=")
        return fetch_all(
            self.conn,
            """WITH posted AS (
                   SELECT jl.account_id,
                          SUM(jl.debit) - SUM(jl.credit) AS net
                   """ + _FROM + """
                   WHERE vh.voucher_date <= %s
                     AND je.kind IN ('Posting', 'Reversal')
                   GROUP BY jl.account_id
               ),
               openings AS (""" + opening_sql + """)
               SELECT a.code, a.name,
                      GREATEST(
                          COALESCE(posted.net, 0) + COALESCE(openings.net, 0),
                          0
                      ) AS debit,
                      GREATEST(
                          -(COALESCE(posted.net, 0) + COALESCE(openings.net, 0)),
                          0
                      ) AS credit
               FROM accounts a
               LEFT JOIN posted ON posted.account_id = a.id
               LEFT JOIN openings ON openings.account_id = a.id
               WHERE posted.account_id IS NOT NULL
                  OR openings.account_id IS NOT NULL
               ORDER BY a.code""",
            (as_of, as_of) if "%s" in opening_sql else (as_of,),
        )

    def ledger_opening(self, account_id, date_from):
        row = fetch_one(
            self.conn,
            "SELECT COALESCE(SUM(jl.debit) - SUM(jl.credit), 0) AS net" + _FROM
            + """ WHERE jl.account_id = %s AND vh.voucher_date < %s
                  AND je.kind IN ('Posting', 'Reversal')""",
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
                  AND je.kind IN ('Posting', 'Reversal')
                  ORDER BY vh.voucher_date, je.id, jl.id""",
            (account_id, date_from, date_to),
        )

    def opening_balances(self, account_id, date_from):
        opening_sql = self._opening_balances_sql("<=")
        query = (
            "SELECT COALESCE(SUM(openings.net), 0) AS net "
            "FROM (" + opening_sql + ") openings "
            "WHERE openings.account_id = %s"
        )
        params = (date_from, account_id) if "%s" in opening_sql else (account_id,)
        row = fetch_one(self.conn, query, params)
        return row["net"]

    def general_ledger(self, date_from, date_to) -> list[dict]:
        opening_sql = self._opening_balances_sql("<=")
        opening_params = (date_from,) if "%s" in opening_sql else ()
        return fetch_all(
            self.conn,
            """SELECT a.code, a.name,
                      COALESCE(openings.net, 0) +
                      COALESCE(prior.net, 0) AS opening_balance,
                      COALESCE(period.debit, 0) AS debit,
                      COALESCE(period.credit, 0) AS credit
               FROM accounts a
               LEFT JOIN (""" + opening_sql + """) openings
                 ON openings.account_id = a.id
               LEFT JOIN (
                   SELECT jl.account_id,
                          SUM(jl.debit) - SUM(jl.credit) AS net
                   """ + _FROM + """
                   WHERE vh.voucher_date < %s
                     AND je.kind IN ('Posting', 'Reversal')
                   GROUP BY jl.account_id
               ) prior ON prior.account_id = a.id
               LEFT JOIN (
                   SELECT jl.account_id,
                          SUM(jl.debit) AS debit,
                          SUM(jl.credit) AS credit
                   """ + _FROM + """
                   WHERE vh.voucher_date BETWEEN %s AND %s
                     AND je.kind IN ('Posting', 'Reversal')
                   GROUP BY jl.account_id
               ) period ON period.account_id = a.id
               WHERE a.is_active
               ORDER BY a.code""",
            opening_params + (date_from, date_from, date_to),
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
