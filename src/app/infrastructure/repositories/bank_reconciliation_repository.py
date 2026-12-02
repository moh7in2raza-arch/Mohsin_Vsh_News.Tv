from src.app.infrastructure.repositories._sql import fetch_all, fetch_one


class BankReconciliationRepository:
    def __init__(self, conn):
        self.conn = conn

    def bank_accounts(self) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT a.id, a.code, a.name
               FROM accounts a
               JOIN account_headers h ON h.id = a.header_id
               WHERE a.is_active AND h.code = 'ASSET_CASH'
               ORDER BY a.code""",
        )

    def is_active_bank_account(self, account_id: int) -> bool:
        return self.conn.execute(
            """SELECT 1
               FROM accounts a
               JOIN account_headers h ON h.id = a.header_id
               WHERE a.id = %s AND a.is_active AND h.code = 'ASSET_CASH'""",
            (account_id,),
        ).fetchone() is not None

    def insert_statement_line(
        self, account_id, statement_date, reference, description, amount, created_by
    ) -> int:
        row = self.conn.execute(
            """INSERT INTO bank_statement_lines
                   (account_id, statement_date, reference, description, amount, created_by)
               VALUES (%s, %s, %s, %s, %s, %s)
               RETURNING id""",
            (
                account_id, statement_date, reference, description, amount, created_by,
            ),
        ).fetchone()
        return row[0]

    def list_statement_lines(self, account_id, date_from, date_to) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT bs.id, bs.statement_date, bs.reference, bs.description,
                      bs.amount, bs.is_reconciled,
                      COALESCE(vh.voucher_no, '') AS voucher_no
               FROM bank_statement_lines bs
               LEFT JOIN journal_lines jl
                   ON jl.id = bs.matched_journal_line_id
               LEFT JOIN journal_entries je ON je.id = jl.entry_id
               LEFT JOIN voucher_headers vh ON vh.id = je.voucher_id
               WHERE bs.account_id = %s
                 AND bs.statement_date BETWEEN %s AND %s
               ORDER BY bs.statement_date, bs.id""",
            (account_id, date_from, date_to),
        )

    def unmatched_book_lines(self, account_id, date_from, date_to) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT jl.id, vh.voucher_date AS entry_date, vh.voucher_no,
                      COALESCE(vh.narration, '') AS narration,
                      jl.debit, jl.credit, jl.debit - jl.credit AS signed_amount
               FROM journal_lines jl
               JOIN journal_entries je ON je.id = jl.entry_id
               JOIN voucher_headers vh ON vh.id = je.voucher_id
               WHERE jl.account_id = %s
                 AND vh.voucher_date BETWEEN %s AND %s
                 AND NOT EXISTS (
                     SELECT 1 FROM bank_statement_lines bs
                     WHERE bs.matched_journal_line_id = jl.id
                       AND bs.is_reconciled
                 )
               ORDER BY vh.voucher_date, je.id, jl.id""",
            (account_id, date_from, date_to),
        )

    def report_rows(self, account_id, date_from, date_to) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT bs.statement_date, bs.reference, bs.description,
                      bs.amount AS statement_amount,
                      COALESCE(vh.voucher_no, '') AS voucher_no,
                      vh.voucher_date,
                      CASE WHEN jl.id IS NULL THEN NULL
                           ELSE jl.debit - jl.credit END AS book_amount,
                      CASE WHEN bs.is_reconciled THEN 'MATCHED'
                           ELSE 'STATEMENT ONLY' END AS status
               FROM bank_statement_lines bs
               LEFT JOIN journal_lines jl
                   ON jl.id = bs.matched_journal_line_id
               LEFT JOIN journal_entries je ON je.id = jl.entry_id
               LEFT JOIN voucher_headers vh ON vh.id = je.voucher_id
               WHERE bs.account_id = %s
                 AND bs.statement_date BETWEEN %s AND %s
               UNION ALL
               SELECT vh.voucher_date, '', COALESCE(vh.narration, ''),
                      NULL::numeric, vh.voucher_no, vh.voucher_date,
                      jl.debit - jl.credit, 'BOOK ONLY'
               FROM journal_lines jl
               JOIN journal_entries je ON je.id = jl.entry_id
               JOIN voucher_headers vh ON vh.id = je.voucher_id
               WHERE jl.account_id = %s
                 AND vh.voucher_date BETWEEN %s AND %s
                 AND NOT EXISTS (
                     SELECT 1 FROM bank_statement_lines bs
                     WHERE bs.matched_journal_line_id = jl.id
                       AND bs.is_reconciled
                 )
               ORDER BY statement_date, voucher_no, reference""",
            (account_id, date_from, date_to, account_id, date_from, date_to),
        )

    def statement_for_match(self, statement_id: int):
        return fetch_one(
            self.conn,
            """SELECT id, account_id, amount, is_reconciled,
                      matched_journal_line_id
               FROM bank_statement_lines WHERE id = %s FOR UPDATE""",
            (statement_id,),
        )

    def book_line_for_match(self, journal_line_id: int):
        return fetch_one(
            self.conn,
            """SELECT jl.id, jl.account_id, jl.debit, jl.credit,
                      h.code AS header_code, a.is_active
               FROM journal_lines jl
               JOIN accounts a ON a.id = jl.account_id
               JOIN account_headers h ON h.id = a.header_id
               WHERE jl.id = %s FOR UPDATE OF jl""",
            (journal_line_id,),
        )

    def is_journal_line_reconciled(self, journal_line_id: int) -> bool:
        return self.conn.execute(
            """SELECT 1 FROM bank_statement_lines
               WHERE matched_journal_line_id = %s AND is_reconciled""",
            (journal_line_id,),
        ).fetchone() is not None

    def match_statement_line(
        self, statement_id: int, journal_line_id: int, user_id: int
    ) -> None:
        self.conn.execute(
            """UPDATE bank_statement_lines
               SET is_reconciled = TRUE, matched_journal_line_id = %s,
                   matched_by = %s, matched_at = now()
               WHERE id = %s""",
            (journal_line_id, user_id, statement_id),
        )

    def unmatch_statement_line(self, statement_id: int) -> None:
        self.conn.execute(
            """UPDATE bank_statement_lines
               SET is_reconciled = FALSE, matched_journal_line_id = NULL,
                   matched_by = NULL, matched_at = NULL
               WHERE id = %s""",
            (statement_id,),
        )
