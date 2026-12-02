class rom:
    ...

from src.app.infrastructure.repositories._sql import fetch_all, fetch_one
from src.app.domain.accounting.voucher_types import VOUCHER_TYPE_PREFIXES

_SEPARATE_NUMBERING_SEQUENCES = {
    "Payment": "voucher_no_pv_seq",
    "Receipt": "voucher_no_rv_seq",
    "Journal": "voucher_no_jv_seq",
    "Contra": "voucher_no_cv_seq",
}

_HEADER_SQL = """
    SELECT h.id, h.voucher_no, h.voucher_date, h.narration, h.status,
           h.party_name, h.cheque_no, h.cheque_date, h.voucher_type,
           h.reference_no, h.customer_id, h.supplier_id,
           h.tax_code_id, h.tax_amount,
           COALESCE((SELECT SUM(debit)  FROM voucher_lines WHERE voucher_id = h.id), 0) AS debit,
           COALESCE((SELECT SUM(credit) FROM voucher_lines WHERE voucher_id = h.id), 0) AS credit
    FROM voucher_headers h
"""


class VoucherRepository:
    """All SQL for vouchers and journal entries. Works on a shared connection
    so callers can keep business data and audit rows in one transaction."""

    def __init__(self, conn):
        self.conn = conn

    # ---- vouchers ----
    def next_voucher_no(self, year: int, voucher_type: str = "Journal") -> str:
        prefix = VOUCHER_TYPE_PREFIXES[voucher_type]
        sequence_name = _SEPARATE_NUMBERING_SEQUENCES.get(voucher_type)
        if sequence_name is None:
            row = self.conn.execute(
                "SELECT nextval('voucher_no_seq')"
            ).fetchone()
        else:
            row = self.conn.execute(
                "SELECT nextval(%s::regclass)",
                (sequence_name,),
            ).fetchone()
        n = row[0]
        return f"{prefix}-{year}-{n:06d}"

    def insert_header(
        self, voucher_no, voucher_date, narration, created_by,
        party_name="", cheque_no="", cheque_date=None, voucher_type="Journal",
        reference_no="", customer_id=None, supplier_id=None,
        tax_code_id=None, tax_amount=0,
    ) -> int:
        row = self.conn.execute(
            """INSERT INTO voucher_headers
                   (voucher_no, voucher_date, narration, status, created_by,
                    party_name, cheque_no, cheque_date, voucher_type, reference_no,
                    customer_id, supplier_id, tax_code_id, tax_amount)
               VALUES (%s, %s, %s, 'Draft', %s, %s, %s, %s, %s, %s, %s, %s,
                       %s, %s)
               RETURNING id""",
            (
                voucher_no, voucher_date, narration, created_by,
                party_name, cheque_no, cheque_date, voucher_type, reference_no,
                customer_id, supplier_id, tax_code_id, tax_amount,
            ),
        ).fetchone()
        return row[0]

    def insert_lines(self, voucher_id, lines) -> None:
        with self.conn.cursor() as cur:
            cur.executemany(
                """INSERT INTO voucher_lines
                       (voucher_id, account_id, debit, credit, description,
                        cost_center_id, is_tax_line, tax_adjustment,
                        quantity, rate, line_amount)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                [
                    (
                        voucher_id,
                        line["account_id"],
                        line["debit"],
                        line["credit"],
                        line["description"],
                        line["cost_center_id"],
                        line["is_tax_line"],
                        line["tax_adjustment"],
                        line["quantity"],
                        line["rate"],
                        line["line_amount"],
                    )
                    for line in lines
                ],
            )

    def update_draft_header(
        self, voucher_id, voucher_date, narration, party_name,
        cheque_no, cheque_date, reference_no, customer_id=None, supplier_id=None,
        tax_code_id=None, tax_amount=0,
    ) -> None:
        self.conn.execute(
            """UPDATE voucher_headers
               SET voucher_date = %s, narration = %s, party_name = %s,
                   cheque_no = %s, cheque_date = %s, reference_no = %s,
                   customer_id = %s, supplier_id = %s,
                   tax_code_id = %s, tax_amount = %s
               WHERE id = %s AND status = 'Draft'""",
            (
                voucher_date, narration, party_name, cheque_no, cheque_date,
                reference_no, customer_id, supplier_id,
                tax_code_id, tax_amount, voucher_id,
            ),
        )

    def replace_lines(self, voucher_id, lines) -> None:
        self.conn.execute(
            "DELETE FROM voucher_lines WHERE voucher_id = %s",
            (voucher_id,),
        )
        self.insert_lines(voucher_id, lines)

    def get_header(self, voucher_id, lock=False):
        sql = _HEADER_SQL + " WHERE h.id = %s"
        if lock:
            sql += " FOR UPDATE OF h"
        return fetch_one(self.conn, sql, (voucher_id,))

    def get_lines(self, voucher_id) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT l.account_id, a.code AS account_code, a.name AS account_name,
                      l.debit, l.credit, COALESCE(l.description, '') AS description,
                      l.cost_center_id,
                      l.is_tax_line,
                      l.tax_adjustment,
                      l.quantity,
                      l.rate,
                      l.line_amount,
                      COALESCE(cc.code || ' | ' || cc.name, '') AS cost_center_label
               FROM voucher_lines l JOIN accounts a ON a.id = l.account_id
               LEFT JOIN cost_centers cc ON cc.id = l.cost_center_id
               WHERE l.voucher_id = %s ORDER BY l.id""",
            (voucher_id,),
        )

    def set_status(self, voucher_id, status) -> None:
        self.conn.execute(
            "UPDATE voucher_headers SET status = %s WHERE id = %s",
            (status, voucher_id),
        )

    def delete_draft(self, voucher_id: int) -> None:
        self.conn.execute(
            """UPDATE voucher_headers SET status = 'Deleted'
               WHERE id = %s AND status = 'Draft'""",
            (voucher_id,),
        )

    def is_period_open(self, voucher_date, lock=False) -> bool:
        sql = """SELECT is_closed FROM fiscal_periods
                 WHERE start_date <= %s AND end_date >= %s
                 ORDER BY start_date DESC LIMIT 2"""
        if lock:
            sql += " FOR SHARE"
        rows = self.conn.execute(
            sql, (voucher_date, voucher_date)
        ).fetchall()
        return len(rows) == 1 and not rows[0][0]

    def list_headers(self, status=None, query=None, limit=500) -> list[dict]:
        return fetch_all(
            self.conn,
            _HEADER_SQL
            + """ WHERE ((%s::text IS NOT NULL AND h.status = %s)
                       OR (%s::text IS NULL AND h.status <> 'Deleted'))
                  AND (%s::text IS NULL OR
                       h.voucher_no ILIKE %s OR
                       COALESCE(h.narration, '') ILIKE %s OR
                       h.party_name ILIKE %s OR h.cheque_no ILIKE %s OR
                       h.reference_no ILIKE %s OR h.voucher_type ILIKE %s)
                  ORDER BY h.id DESC LIMIT %s""",
            (
                status, status, status, query,
                f"%{query}%", f"%{query}%", f"%{query}%",
                f"%{query}%", f"%{query}%", f"%{query}%", limit,
            ),
        )

    # ---- journal ----
    def create_journal_entry(
        self, voucher_id: int, user_id: int,
        kind: str = "Posting", reverses_entry_id: int | None = None,
    ) -> int:
        row = self.conn.execute(
            """INSERT INTO journal_entries (voucher_id, posted_by, kind, reverses_entry_id)
               VALUES (%s, %s, %s, %s) RETURNING id""",
            (voucher_id, user_id, kind, reverses_entry_id),
        ).fetchone()
        return row[0]

    def insert_journal_lines(self, entry_id, lines) -> None:
        with self.conn.cursor() as cur:
            cur.executemany(
                """INSERT INTO journal_lines
                       (entry_id, account_id, debit, credit, cost_center_id,
                        quantity, rate, line_amount)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                    [
                        (
                            entry_id,
                            line.account_id,
                            line.debit,
                            line.credit,
                            line.cost_center_id,
                            line.quantity,
                            line.rate,
                            line.line_amount,
                        )
                        for line in lines
                    ],
            )

    def find_posting_entry(self, voucher_id):
        row = self.conn.execute(
            "SELECT id FROM journal_entries WHERE voucher_id = %s AND kind = 'Posting'",
            (voucher_id,),
        ).fetchone()
        return row[0] if row else None

    def get_journal_lines(self, entry_id) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT account_id, debit, credit, cost_center_id,
                      quantity, rate, line_amount
               FROM journal_lines WHERE entry_id = %s ORDER BY id""",
            (entry_id,),
        )
    
