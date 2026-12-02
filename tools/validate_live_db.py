"""Read-only checks for live accounting integrity.

Run with:
    $env:PYTHONPATH = (Get-Location).Path
    python tools\\validate_live_db.py
"""

from src.app.infrastructure.database.connection import get_connection

MIN_SCHEMA_VERSION = 20

CHECKS = (
    (
        "Journal entries are balanced",
        """SELECT COUNT(*)
           FROM (
               SELECT je.id
               FROM journal_entries je
               LEFT JOIN journal_lines jl ON jl.entry_id = je.id
               GROUP BY je.id
               HAVING COUNT(jl.id) < 2
                   OR COALESCE(SUM(jl.debit), 0)
                      <> COALESCE(SUM(jl.credit), 0)
           ) invalid_entries""",
    ),
    (
        "Journal lines use one nonnegative side",
        """SELECT COUNT(*)
           FROM journal_lines jl
           WHERE jl.debit < 0 OR jl.credit < 0
              OR ((jl.debit > 0) = (jl.credit > 0))""",
    ),
    (
        "Trial balance totals are equal",
        """WITH account_balances AS (
               SELECT a.id,
                      CASE WHEN a.opening_balance_date <= CURRENT_DATE
                           THEN a.opening_balance ELSE 0 END
                      + COALESCE(SUM(
                          CASE WHEN vh.voucher_date >= a.opening_balance_date
                                     AND vh.voucher_date <= CURRENT_DATE
                               THEN jl.debit - jl.credit ELSE 0 END
                      ), 0) AS balance
               FROM accounts a
               LEFT JOIN journal_lines jl ON jl.account_id = a.id
               LEFT JOIN journal_entries je ON je.id = jl.entry_id
               LEFT JOIN voucher_headers vh ON vh.id = je.voucher_id
               GROUP BY a.id, a.opening_balance, a.opening_balance_date
           )
           SELECT CASE
               WHEN COALESCE(SUM(GREATEST(balance, 0)), 0)
                    = COALESCE(SUM(GREATEST(-balance, 0)), 0)
               THEN 0 ELSE 1
           END
           FROM account_balances""",
    ),
    (
        "Voucher lines have valid voucher and account references",
        """SELECT COUNT(*)
           FROM voucher_lines vl
           LEFT JOIN voucher_headers vh ON vh.id = vl.voucher_id
           LEFT JOIN accounts a ON a.id = vl.account_id
           WHERE vh.id IS NULL OR a.id IS NULL""",
    ),
    (
        "Journal entries have valid voucher references",
        """SELECT COUNT(*)
           FROM journal_entries je
           LEFT JOIN voucher_headers vh ON vh.id = je.voucher_id
           WHERE vh.id IS NULL""",
    ),
    (
        "Journal lines have valid entry and account references",
        """SELECT COUNT(*)
           FROM journal_lines jl
           LEFT JOIN journal_entries je ON je.id = jl.entry_id
           LEFT JOIN accounts a ON a.id = jl.account_id
           WHERE je.id IS NULL OR a.id IS NULL""",
    ),
    (
        "Accounts have valid chart headers",
        """SELECT COUNT(*)
           FROM accounts a
           LEFT JOIN account_headers h ON h.id = a.header_id
           WHERE h.id IS NULL""",
    ),
    (
        "Voucher party and tax references are valid",
        """SELECT COUNT(*)
           FROM voucher_headers vh
           LEFT JOIN customers c ON c.id = vh.customer_id
           LEFT JOIN suppliers s ON s.id = vh.supplier_id
           LEFT JOIN tax_codes tc ON tc.id = vh.tax_code_id
           WHERE (vh.customer_id IS NOT NULL AND c.id IS NULL)
              OR (vh.supplier_id IS NOT NULL AND s.id IS NULL)
              OR (vh.tax_code_id IS NOT NULL AND tc.id IS NULL)""",
    ),
    (
        "Cost center references are valid",
        """SELECT COUNT(*)
           FROM (
               SELECT vl.cost_center_id
               FROM voucher_lines vl
               LEFT JOIN cost_centers cc ON cc.id = vl.cost_center_id
               WHERE vl.cost_center_id IS NOT NULL AND cc.id IS NULL
               UNION ALL
               SELECT jl.cost_center_id
               FROM journal_lines jl
               LEFT JOIN cost_centers cc ON cc.id = jl.cost_center_id
               WHERE jl.cost_center_id IS NOT NULL AND cc.id IS NULL
           ) invalid_centers""",
    ),
    (
        "Bank statement match flags and references are consistent",
        """SELECT COUNT(*)
           FROM bank_statement_lines bs
           LEFT JOIN accounts a ON a.id = bs.account_id
           LEFT JOIN journal_lines jl ON jl.id = bs.matched_journal_line_id
           WHERE a.id IS NULL
              OR (bs.is_reconciled AND jl.id IS NULL)
              OR (NOT bs.is_reconciled AND bs.matched_journal_line_id IS NOT NULL)
              OR (bs.is_reconciled AND bs.account_id <> jl.account_id)
              OR (bs.is_reconciled AND bs.amount <> jl.debit - jl.credit)""",
    ),
)


def run_checks(conn) -> list[tuple[str, bool, int]]:
    results = []
    for label, query in CHECKS:
        violations = conn.execute(query).fetchone()[0]
        passed = violations == 0
        print(
            f"[{'PASS' if passed else 'FAIL'}] {label}"
            + ("" if passed else f" ({violations} violation(s))")
        )
        results.append((label, passed, violations))
    return results


def main() -> int:
    with get_connection() as conn:
        version = conn.execute(
            "SELECT COALESCE(MAX(version), 0) FROM schema_version"
        ).fetchone()[0]
        print(f"schema_version = {version}")
        if version < MIN_SCHEMA_VERSION:
            print(
                f"[FAIL] Schema version {MIN_SCHEMA_VERSION} or newer is required."
            )
            return 1
        results = run_checks(conn)
    if all(passed for _, passed, _ in results):
        print("Accounting integrity checks passed.")
        return 0
    print("Accounting integrity checks found issues.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
