from src.app.infrastructure.repositories._sql import fetch_all, fetch_one

_FROM = """
    FROM journal_lines jl
    JOIN journal_entries je ON je.id = jl.entry_id
    JOIN voucher_headers vh ON vh.id = je.voucher_id
"""


class ReportRepository:
    def __init__(self, conn):
        self.conn = conn

    def trial_balance(self, as_of, cost_center_id=None) -> list[dict]:
        return fetch_all(
            self.conn,
            """WITH journal_totals AS (
                   SELECT jl.account_id,
                          SUM(jl.debit) AS total_debit,
                          SUM(jl.credit) AS total_credit
                   FROM journal_lines jl
                   JOIN journal_entries je ON je.id = jl.entry_id
                   JOIN voucher_headers vh ON vh.id = je.voucher_id
                   JOIN accounts source_account ON source_account.id = jl.account_id
                   WHERE vh.voucher_date >= source_account.opening_balance_date
                     AND vh.voucher_date <= %s
                     AND (%s::bigint IS NULL OR jl.cost_center_id = %s)
                   GROUP BY jl.account_id
               )
               SELECT a.code, a.name,
                      CASE WHEN %s::bigint IS NULL
                                 AND a.opening_balance_date <= %s
                           THEN a.opening_balance ELSE 0 END AS opening_balance,
                      COALESCE(jt.total_debit, 0) AS total_debit,
                      COALESCE(jt.total_credit, 0) AS total_credit,
                      GREATEST(
                          CASE WHEN %s::bigint IS NULL
                                     AND a.opening_balance_date <= %s
                               THEN a.opening_balance ELSE 0 END
                          + COALESCE(jt.total_debit, 0)
                          - COALESCE(jt.total_credit, 0), 0
                      ) AS debit,
                      GREATEST(
                          -(CASE WHEN %s::bigint IS NULL
                                      AND a.opening_balance_date <= %s
                                 THEN a.opening_balance ELSE 0 END
                            + COALESCE(jt.total_debit, 0)
                            - COALESCE(jt.total_credit, 0)), 0
                      ) AS credit
               FROM accounts a
               LEFT JOIN journal_totals jt ON jt.account_id = a.id
               WHERE (
                   (CASE WHEN %s::bigint IS NULL
                              AND a.opening_balance_date <= %s
                         THEN a.opening_balance ELSE 0 END) <> 0
                   OR COALESCE(jt.total_debit, 0) <> 0
                   OR COALESCE(jt.total_credit, 0) <> 0
               )
               ORDER BY a.code""",
            (
                as_of, cost_center_id, cost_center_id,
                cost_center_id, as_of,
                cost_center_id, as_of,
                cost_center_id, as_of,
                cost_center_id, as_of,
            ),
        )

    def balance_sheet_accounts(self, as_of) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT a.code, a.name, a.type,
                      COALESCE(h.code, '') AS header_code,
                      CASE WHEN a.opening_balance_date <= %s
                           THEN a.opening_balance ELSE 0 END
                      + COALESCE(SUM(
                          CASE WHEN vh.voucher_date >= a.opening_balance_date
                                     AND vh.voucher_date <= %s
                               THEN jl.debit - jl.credit ELSE 0 END
                      ), 0) AS net_balance
               FROM accounts a
               LEFT JOIN account_headers h ON h.id = a.header_id
               LEFT JOIN journal_lines jl ON jl.account_id = a.id
               LEFT JOIN journal_entries je ON je.id = jl.entry_id
               LEFT JOIN voucher_headers vh ON vh.id = je.voucher_id
               GROUP BY a.id, a.code, a.name, a.type, h.code,
                        a.opening_balance, a.opening_balance_date
               ORDER BY a.code""",
            (as_of, as_of),
        )

    def ledger_opening(self, account_id, date_from, cost_center_id=None):
        row = fetch_one(
            self.conn,
            """SELECT
                   CASE WHEN %s::bigint IS NULL
                              AND a.opening_balance_date <= %s
                        THEN a.opening_balance ELSE 0 END
                   + COALESCE(SUM(
                       CASE WHEN vh.voucher_date >= a.opening_balance_date
                                  AND vh.voucher_date < %s
                                  AND (%s::bigint IS NULL
                                       OR jl.cost_center_id = %s)
                            THEN jl.debit - jl.credit ELSE 0 END
                   ), 0) AS net
               FROM accounts a
               LEFT JOIN journal_lines jl ON jl.account_id = a.id
               LEFT JOIN journal_entries je ON je.id = jl.entry_id
               LEFT JOIN voucher_headers vh ON vh.id = je.voucher_id
               WHERE a.id = %s
               GROUP BY a.opening_balance, a.opening_balance_date""",
            (
                cost_center_id, date_from, date_from,
                cost_center_id, cost_center_id, account_id,
            ),
        )
        return row["net"]

    def ledger_rows(
        self, account_id, date_from, date_to, cost_center_id=None
    ) -> list[dict]:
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
            + """ JOIN accounts a ON a.id = jl.account_id
                  WHERE jl.account_id = %s
                    AND vh.voucher_date >= a.opening_balance_date
                    AND vh.voucher_date BETWEEN %s AND %s
                  AND (%s::bigint IS NULL OR jl.cost_center_id = %s)
                  ORDER BY vh.voucher_date, je.id, jl.id""",
            (account_id, date_from, date_to, cost_center_id, cost_center_id),
        )

    def customer_subledger(self, as_of) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT c.code, c.name,
                      COALESCE(
                          SUM(jl.debit) FILTER (
                              WHERE ah.code = 'ASSET_RECEIVABLES'
                          ), 0) AS debit,
                      COALESCE(
                          SUM(jl.credit) FILTER (
                              WHERE ah.code = 'ASSET_RECEIVABLES'
                          ), 0) AS credit,
                      COALESCE(
                          SUM(jl.debit - jl.credit) FILTER (
                              WHERE ah.code = 'ASSET_RECEIVABLES'
                          ), 0) AS balance
               FROM customers c
               LEFT JOIN voucher_headers vh
                   ON vh.customer_id = c.id AND vh.voucher_date <= %s
               LEFT JOIN journal_entries je ON je.voucher_id = vh.id
               LEFT JOIN journal_lines jl ON jl.entry_id = je.id
               LEFT JOIN accounts a ON a.id = jl.account_id
               LEFT JOIN account_headers ah ON ah.id = a.header_id
               GROUP BY c.id, c.code, c.name
               HAVING COALESCE(
                   SUM(jl.debit - jl.credit) FILTER (
                       WHERE ah.code = 'ASSET_RECEIVABLES'
                   ), 0) <> 0
               ORDER BY c.code""",
            (as_of,),
        )

    def supplier_subledger(self, as_of) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT s.code, s.name,
                      COALESCE(
                          SUM(jl.debit) FILTER (
                              WHERE ah.code = 'LIABILITY_PAYABLES'
                          ), 0) AS debit,
                      COALESCE(
                          SUM(jl.credit) FILTER (
                              WHERE ah.code = 'LIABILITY_PAYABLES'
                          ), 0) AS credit,
                      COALESCE(
                          SUM(jl.credit - jl.debit) FILTER (
                              WHERE ah.code = 'LIABILITY_PAYABLES'
                          ), 0) AS balance
               FROM suppliers s
               LEFT JOIN voucher_headers vh
                   ON vh.supplier_id = s.id AND vh.voucher_date <= %s
               LEFT JOIN journal_entries je ON je.voucher_id = vh.id
               LEFT JOIN journal_lines jl ON jl.entry_id = je.id
               LEFT JOIN accounts a ON a.id = jl.account_id
               LEFT JOIN account_headers ah ON ah.id = a.header_id
               GROUP BY s.id, s.code, s.name
               HAVING COALESCE(
                   SUM(jl.credit - jl.debit) FILTER (
                       WHERE ah.code = 'LIABILITY_PAYABLES'
                   ), 0) <> 0
               ORDER BY s.code""",
            (as_of,),
        )
