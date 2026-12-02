from concurrent.futures import ThreadPoolExecutor
from datetime import date
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql

from src.app.application.services.account_service import AccountService
from src.app.application.services.attendance_import_service import (
    AttendanceImportService,
)
from src.app.application.services.bank_reconciliation_service import (
    BankReconciliationError,
    BankReconciliationService,
)
from src.app.application.services.cost_center_service import CostCenterService
from src.app.application.services.employee_service import EmployeeService
from src.app.application.services.party_service import PartyService
from src.app.application.services.permission_service import PermissionDenied
from src.app.application.services.payroll_service import PayrollError, PayrollService
from src.app.application.services.tax_code_service import TaxCodeService
from src.app.application.services.report_service import ReportService
from src.app.application.services.voucher_service import VoucherError, VoucherService
from src.app.application.session import Session
from src.app.domain.hr.employee import Employee
from src.app.domain.security import permissions as P
from src.app.infrastructure.database.connection import get_connection
from src.app.infrastructure.database.migrator import MIGRATIONS_DIR, _NAME
from src.app.infrastructure.database.unit_of_work import UnitOfWork
from src.app.infrastructure.repositories.voucher_repository import VoucherRepository
from tools.validate_live_db import run_checks


@pytest.fixture
def accounting():
    try:
        conn = get_connection()
    except Exception as exc:
        pytest.skip(f"database not reachable: {exc}")

    schema = f"voucher_test_{uuid4().hex}"
    try:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    except psycopg.Error as exc:
        conn.close()
        pytest.skip(f"database role cannot create isolated schemas: {exc}")

    try:
        conn.execute(
            sql.SQL("SET LOCAL search_path TO {}, public").format(
                sql.Identifier(schema)
            )
        )
        paths = sorted(
            path for path in MIGRATIONS_DIR.glob("*.sql") if _NAME.match(path.name)
        )
        for path in paths:
            if path.name == "0012_accounting_vouchers_and_chart.sql":
                with conn.cursor() as cursor:
                    cursor.executemany(
                        """INSERT INTO accounts
                               (code, name, type, normal_balance, is_active)
                           VALUES (%s, %s, %s, %s, TRUE)""",
                        [
                            ("1000", "Cash in hand", "Asset", "D"),
                            ("1010", "Bank", "Asset", "D"),
                            ("1100", "Accounts receivable", "Asset", "D"),
                            ("1500", "Fixed assets", "Asset", "D"),
                            ("2000", "Accounts payable", "Liability", "C"),
                            ("2100", "Salaries payable", "Liability", "C"),
                            ("3000", "Owner's capital", "Equity", "C"),
                            ("3100", "Retained earnings", "Equity", "C"),
                            ("4000", "Service income", "Income", "C"),
                            ("4100", "Other income", "Income", "C"),
                            ("5000", "Salaries expense", "Expense", "D"),
                            ("5100", "Rent expense", "Expense", "D"),
                            ("5200", "Utilities expense", "Expense", "D"),
                            ("5300", "Office expense", "Expense", "D"),
                        ],
                    )
            conn.execute(path.read_text(encoding="utf-8-sig"))

        user_id = conn.execute(
            """INSERT INTO users (username, full_name, password_hash)
               VALUES (%s, %s, %s) RETURNING id""",
            (f"voucher-test-{uuid4().hex}", "Voucher Test", "unused"),
        ).fetchone()[0]
        factory = lambda: UnitOfWork(connection=conn)
        session = Session(user_id, "voucher-test", frozenset(P.ALL))
        yield conn, factory, session
    finally:
        conn.rollback()
        conn.close()


def test_voucher_types_edit_soft_delete_post_and_ledger(accounting):
    conn, factory, session = accounting
    accounts = AccountService(factory)
    vouchers = VoucherService(factory)
    reports = ReportService(factory)
    by_name = {
        account.name.lower(): account
        for account in accounts.list_accounts(session)
    }
    required_accounts = {
        "cash in hand", "cash at bank", "accounts receivable", "inventory",
        "fixed assets", "accounts payable", "accrued expenses", "loans payable",
        "owner capital", "retained earnings", "sales revenue", "service revenue",
        "other income", "salary expense", "rent expense", "utilities expense",
        "office expense", "transport expense", "miscellaneous expense",
    }
    assert required_accounts <= by_name.keys()
    assert conn.execute("SELECT COUNT(*) FROM account_groups").fetchone()[0] == 5
    assert conn.execute("SELECT COUNT(*) FROM account_headers").fetchone()[0] >= 20
    assert conn.execute(
        "SELECT COUNT(*) FROM fiscal_periods WHERE is_closed = FALSE"
    ).fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0] == 24
    assert conn.execute(
        "SELECT name FROM accounts WHERE code = '1000'"
    ).fetchone()[0] == "Cash in hand"
    assert conn.execute(
        "SELECT COUNT(*) FROM accounts WHERE header_id IS NULL"
    ).fetchone()[0] == 0
    submit_roles = {
        row[0]
        for row in conn.execute(
            """SELECT rp.role_id
               FROM role_permissions rp
               JOIN permissions p ON p.id = rp.permission_id
               WHERE p.code = 'voucher.submit'"""
        ).fetchall()
    }
    check_roles = {
        row[0]
        for row in conn.execute(
            """SELECT rp.role_id
               FROM role_permissions rp
               JOIN permissions p ON p.id = rp.permission_id
               WHERE p.code = 'voucher.check'"""
        ).fetchall()
    }
    assert check_roles == submit_roles
    cash = by_name["cash in hand"]
    bank = by_name["cash at bank"]
    rent = by_name["rent expense"]
    payable = by_name["accounts payable"]
    sales = by_name["sales revenue"]

    with pytest.raises(VoucherError, match="open financial year"):
        vouchers.create_draft(
            session,
            date(2000, 1, 1),
            "Outside the fiscal year",
            [
                {"account_id": rent.id, "debit": "1", "credit": "0"},
                {"account_id": cash.id, "debit": "0", "credit": "1"},
            ],
        )

    voucher_id = vouchers.create_draft(
        session,
        date.today(),
        "Office rent",
        [
            {"account_id": rent.id, "debit": "100.00", "credit": "0"},
            {"account_id": cash.id, "debit": "0", "credit": "100.00"},
        ],
        party_name="Landlord",
        cheque_no="CHQ-100",
        cheque_date=date.today(),
        voucher_type="Payment",
        reference_no="INV-PV-001",
    )
    detail = vouchers.get_voucher(session, voucher_id)
    assert detail.header.voucher_no.startswith("PV-")
    assert detail.header.voucher_type == "Payment"
    assert detail.header.reference_no == "INV-PV-001"

    with pytest.raises(VoucherError, match="balanced"):
        vouchers.create_draft(
            session,
            date.today(),
            "Unbalanced",
            [
                {"account_id": rent.id, "debit": "10", "credit": "0"},
                {"account_id": cash.id, "debit": "0", "credit": "9"},
            ],
        )

    vouchers.update_draft(
        session,
        voucher_id,
        date.today(),
        "Updated rent",
        [
            {"account_id": rent.id, "debit": "125.00", "credit": "0",
             "description": "Monthly rent"},
            {"account_id": cash.id, "debit": "0", "credit": "125.00",
             "description": "Paid by cheque"},
        ],
        party_name="Landlord",
        cheque_no="CHQ-101",
        cheque_date=date.today(),
        voucher_type="Payment",
        reference_no="INV-PV-002",
    )
    assert vouchers.get_voucher(session, voucher_id).header.reference_no == "INV-PV-002"
    assert len(vouchers.list_vouchers(session, query="INV-PV-002")) == 1

    vouchers.check(session, voucher_id)
    assert vouchers.get_voucher(session, voucher_id).header.status == "Checked"
    assert conn.execute(
        "SELECT COUNT(*) FROM journal_entries WHERE voucher_id = %s",
        (voucher_id,),
    ).fetchone()[0] == 0
    vouchers.approve(session, voucher_id)
    assert vouchers.get_voucher(session, voucher_id).header.status == "Approved"
    assert conn.execute(
        "SELECT COUNT(*) FROM journal_entries WHERE voucher_id = %s",
        (voucher_id,),
    ).fetchone()[0] == 0
    vouchers.post(session, voucher_id)
    posted = vouchers.get_voucher(session, voucher_id)
    assert posted.header.status == "Posted"
    assert posted.header.debit == posted.header.credit == Decimal("125.00")

    ledger = reports.account_ledger(
        session, rent.id, date.today(), date.today()
    )
    assert ledger[-1].debit == Decimal("125.00")
    assert ledger[-1].voucher_no == posted.header.voucher_no
    trial_balance = {
        row.code: row for row in reports.trial_balance(session, date.today())
    }
    assert trial_balance[rent.code].debit == Decimal("125.00")
    assert conn.execute(
        "SELECT COUNT(*) FROM journal_entries WHERE voucher_id = %s",
        (voucher_id,),
    ).fetchone()[0] == 1
    with pytest.raises(VoucherError, match="Only draft vouchers"):
        vouchers.update_draft(
            session,
            voucher_id,
            date.today(),
            "Not editable",
            [
                {"account_id": rent.id, "debit": "125", "credit": "0"},
                {"account_id": cash.id, "debit": "0", "credit": "125"},
            ],
        )
    with pytest.raises(VoucherError, match="Only draft vouchers"):
        vouchers.delete_draft(session, voucher_id)

    journal_voucher = vouchers.create_draft(
        session,
        date.today(),
        "Journal adjustment",
        [
            {"account_id": rent.id, "debit": "10", "credit": "0"},
            {"account_id": payable.id, "debit": "0", "credit": "10"},
        ],
    )
    assert vouchers.get_voucher(session, journal_voucher).header.voucher_no.startswith(
        "JV-"
    )

    sales_voucher = vouchers.create_draft(
        session,
        date.today(),
        "Cash sale",
        [
            {"account_id": by_name["accounts receivable"].id, "debit": "25", "credit": "0"},
            {
                "account_id": sales.id, "debit": "0", "credit": "25",
                "quantity": "1", "rate": "25",
            },
        ],
        party_name="Customer",
        voucher_type="Sales",
        reference_no="INV-S-01",
        customer_id=PartyService(factory).create_customer(
            session, "TEST-CUST", "Test Customer"
        ),
    )

    receipt_voucher = vouchers.create_draft(
        session,
        date.today(),
        "Customer receipt",
        [
            {"account_id": cash.id, "debit": "25", "credit": "0"},
            {"account_id": sales.id, "debit": "0", "credit": "25"},
        ],
        voucher_type="Receipt",
    )
    contra_voucher = vouchers.create_draft(
        session,
        date.today(),
        "Bank deposit",
        [
            {"account_id": bank.id, "debit": "25", "credit": "0"},
            {"account_id": cash.id, "debit": "0", "credit": "25"},
        ],
        voucher_type="Contra",
    )
    purchase_voucher = vouchers.create_draft(
        session,
        date.today(),
        "Office supply purchase",
        [
            {
                "account_id": rent.id, "debit": "25", "credit": "0",
                "quantity": "1", "rate": "25",
            },
            {"account_id": payable.id, "debit": "0", "credit": "25"},
        ],
        party_name="Supplier",
        voucher_type="Purchase",
        reference_no="SUP-INV-01",
        supplier_id=PartyService(factory).create_supplier(
            session, "TEST-SUP", "Test Supplier"
        ),
    )
    for voucher_id, voucher_type, prefix in (
        (sales_voucher, "Sales", "SV-"),
        (receipt_voucher, "Receipt", "RV-"),
        (contra_voucher, "Contra", "CV-"),
        (purchase_voucher, "Purchase", "PU-"),
    ):
        header = vouchers.get_voucher(session, voucher_id).header
        assert header.voucher_type == voucher_type
        assert header.voucher_no.startswith(prefix)

    with pytest.raises(VoucherError, match="must credit a cash or bank"):
        vouchers.create_draft(
            session,
            date.today(),
            "Invalid payment",
            [
                {"account_id": rent.id, "debit": "25", "credit": "0"},
                {"account_id": sales.id, "debit": "0", "credit": "25"},
            ],
            voucher_type="Payment",
        )

    vouchers.delete_draft(session, sales_voucher)
    vouchers.delete_draft(session, receipt_voucher)
    vouchers.delete_draft(session, contra_voucher)
    vouchers.delete_draft(session, purchase_voucher)
    vouchers.delete_draft(session, journal_voucher)
    deleted = vouchers.get_voucher(session, sales_voucher)
    assert deleted.header.status == "Deleted"
    assert len(deleted.lines) == 2
    assert all(
        row.id != sales_voucher for row in vouchers.list_vouchers(session)
    )
    assert any(
        row.id == sales_voucher
        for row in vouchers.list_vouchers(session, status="Deleted")
    )
    assert conn.execute(
        "SELECT COUNT(*) FROM journal_entries WHERE voucher_id = %s",
        (sales_voucher,),
    ).fetchone()[0] == 0


def test_legacy_submit_alias_checks_and_checked_voucher_returns_to_prepared(
    accounting,
):
    conn, factory, session = accounting
    accounts = AccountService(factory)
    vouchers = VoucherService(factory)
    cash = accounts.create_account(session, "WF-1000", "Workflow cash", "Asset")
    income = accounts.create_account(
        session, "WF-4000", "Workflow income", "Income"
    )
    voucher_id = vouchers.create_draft(
        session,
        date.today(),
        "Workflow compatibility",
        [
            {"account_id": cash, "debit": "12.00", "credit": "0"},
            {"account_id": income, "debit": "0", "credit": "12.00"},
        ],
    )

    legacy_submitter = Session(
        session.user_id, "legacy-submitter", frozenset({P.VOUCHER_SUBMIT})
    )
    vouchers.submit(legacy_submitter, voucher_id)
    assert vouchers.get_voucher(session, voucher_id).header.status == "Checked"
    assert conn.execute(
        "SELECT COUNT(*) FROM journal_entries WHERE voucher_id = %s",
        (voucher_id,),
    ).fetchone()[0] == 0

    approver = Session(
        session.user_id, "approver", frozenset({P.VOUCHER_APPROVE})
    )
    vouchers.return_to_draft(approver, voucher_id)
    assert vouchers.get_voucher(session, voucher_id).header.status == "Draft"
    assert conn.execute(
        "SELECT action FROM audit_log WHERE entity = 'voucher' "
        "AND entity_id = %s ORDER BY id",
        (voucher_id,),
    ).fetchall() == [
        ("voucher.create",),
        ("voucher.check",),
        ("voucher.return_to_draft",),
    ]


def test_voucher_number_sequences_preserve_history_and_are_concurrent():
    setup = get_connection()
    schema = f"voucher_number_test_{uuid4().hex}"
    schema_created = False
    existing_numbers = [
        "PV-2025-000024",
        "RV-2025-000138",
        "JV-2025-000161",
        "CV-2025-000003",
        "SV-2025-000500",
        "PU-2025-000501",
    ]
    try:
        setup.execute(
            sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema))
        )
        setup.commit()
        schema_created = True
        setup.execute(
            sql.SQL("SET search_path TO {}, public").format(
                sql.Identifier(schema)
            )
        )
        setup.execute(
            """CREATE TABLE voucher_headers (
                   voucher_no TEXT NOT NULL UNIQUE
               )"""
        )
        setup.execute("CREATE SEQUENCE voucher_no_seq")
        setup.execute("SELECT setval('voucher_no_seq', 600, TRUE)")
        with setup.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO voucher_headers (voucher_no) VALUES (%s)",
                [(number,) for number in existing_numbers],
            )
        setup.commit()

        before = setup.execute(
            "SELECT voucher_no FROM voucher_headers ORDER BY voucher_no"
        ).fetchall()
        migration = (
            MIGRATIONS_DIR / "0024_voucher_number_series.sql"
        ).read_text(encoding="utf-8-sig")
        setup.execute(migration)
        setup.commit()

        assert setup.execute(
            "SELECT last_value, is_called FROM voucher_no_seq"
        ).fetchone() == (600, True)
        repository = VoucherRepository(setup)
        assert repository.next_voucher_no(2026, "Payment") == "PV-2026-000025"
        assert repository.next_voucher_no(2026, "Receipt") == "RV-2026-000139"
        assert repository.next_voucher_no(2026, "Journal") == "JV-2026-000162"
        assert repository.next_voucher_no(2026, "Contra") == "CV-2026-000004"
        assert repository.next_voucher_no(2026, "Sales") == "SV-2026-000601"
        assert repository.next_voucher_no(2026, "Purchase") == "PU-2026-000602"
        setup.commit()

        setup.execute(migration)
        setup.commit()
        assert repository.next_voucher_no(2026, "Payment") == "PV-2026-000026"
        assert setup.execute(
            "SELECT voucher_no FROM voucher_headers ORDER BY voucher_no"
        ).fetchall() == before
        assert setup.execute(
            "SELECT last_value FROM voucher_no_seq"
        ).fetchone()[0] == 602
        setup.commit()

        def allocate_payment(_):
            connection = get_connection()
            try:
                connection.execute(
                    sql.SQL("SET search_path TO {}, public").format(
                        sql.Identifier(schema)
                    )
                )
                number = VoucherRepository(connection).next_voucher_no(
                    2026, "Payment"
                )
                connection.execute(
                    "INSERT INTO voucher_headers (voucher_no) VALUES (%s)",
                    (number,),
                )
                connection.commit()
                return number
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=8) as executor:
            concurrent_numbers = list(executor.map(allocate_payment, range(32)))
        assert len(set(concurrent_numbers)) == len(concurrent_numbers)
        assert "PV-2026-000026" not in concurrent_numbers
        stored_numbers = {
            row[0]
            for row in setup.execute(
                "SELECT voucher_no FROM voucher_headers"
            ).fetchall()
        }
        assert stored_numbers == set(existing_numbers) | set(concurrent_numbers)
    finally:
        setup.close()
        if schema_created:
            cleanup = get_connection()
            try:
                cleanup.execute(
                    sql.SQL("DROP SCHEMA {} CASCADE").format(
                        sql.Identifier(schema)
                    )
                )
                cleanup.commit()
            finally:
                cleanup.close()


def test_cost_center_allocation_posts_filters_and_reverses(accounting):
    conn, factory, session = accounting
    accounts = AccountService(factory)
    vouchers = VoucherService(factory)
    reports = ReportService(factory)
    center_id = CostCenterService(factory).create(
        session, f"CC-{uuid4().hex[:8]}", "Operations"
    )
    cash_id = accounts.create_account(session, "CC-1000", "CC cash", "Asset")
    income_id = accounts.create_account(
        session, "CC-4000", "CC income", "Income"
    )

    voucher_id = vouchers.create_draft(
        session,
        date.today(),
        "Cost center allocation",
        [
            {
                "account_id": cash_id,
                "debit": "80.00",
                "cost_center_id": center_id,
            },
            {
                "account_id": income_id,
                "credit": "80.00",
                "cost_center_id": center_id,
            },
        ],
    )
    vouchers.submit(session, voucher_id)
    vouchers.approve(session, voucher_id)
    vouchers.post(session, voucher_id)

    filtered = {
        row.code: row
        for row in reports.trial_balance(session, date.today(), center_id)
    }
    assert filtered["CC-1000"].debit == Decimal("80.00")
    assert filtered["CC-4000"].credit == Decimal("80.00")
    ledger = reports.account_ledger(
        session, cash_id, date.today(), date.today(), center_id
    )
    assert ledger[-1].debit == Decimal("80.00")

    vouchers.reverse(session, voucher_id)
    assert conn.execute(
        """SELECT COUNT(*) FROM journal_lines jl
           JOIN journal_entries je ON je.id = jl.entry_id
           WHERE je.voucher_id = %s AND jl.cost_center_id = %s""",
        (voucher_id, center_id),
    ).fetchone()[0] == 4


def test_opening_balances_flow_into_trial_balance_ledger_and_account_master(
    accounting,
):
    _, factory, session = accounting
    accounts = AccountService(factory)
    reports = ReportService(factory)
    opening_date = date(date.today().year, 1, 1)
    debit_account = accounts.create_account(
        session,
        "OB-1000",
        "Opening cash",
        "Asset",
        opening_balance="400.00",
        opening_balance_date=opening_date,
    )
    credit_account = accounts.create_account(
        session,
        "OB-4000",
        "Opening capital",
        "Equity",
        opening_balance="-400.00",
        opening_balance_date=opening_date,
    )

    before_opening = reports.trial_balance(
        session, date(opening_date.year - 1, 12, 31)
    )
    assert not {row.code for row in before_opening} & {"OB-1000", "OB-4000"}

    accounts.set_opening_balance(session, debit_account, "450.00", opening_date)
    accounts.set_opening_balance(session, credit_account, "-450.00", opening_date)
    balances = {
        row.code: row
        for row in reports.trial_balance(session, date.today())
    }
    assert balances["OB-1000"].opening_balance == Decimal("450.00")
    assert balances["OB-1000"].debit == Decimal("450.00")
    assert balances["OB-4000"].opening_balance == Decimal("-450.00")
    assert balances["OB-4000"].credit == Decimal("450.00")

    ledger = reports.account_ledger(
        session,
        debit_account,
        opening_date,
        date.today(),
    )
    assert ledger[0].narration == "Opening balance"
    assert ledger[0].balance == Decimal("450.00")

    current = {
        account.code: account.current_balance
        for account in accounts.list_accounts(session)
    }
    assert current["OB-1000"] == Decimal("450.00")
    assert current["OB-4000"] == Decimal("-450.00")


def test_balance_sheet_groups_balances_and_includes_current_earnings(accounting):
    _, factory, session = accounting
    accounts = AccountService(factory)
    vouchers = VoucherService(factory)
    reports = ReportService(factory)
    headers = {
        header.code: header.id
        for header in accounts.list_headers(session)
    }

    accounts.create_account(
        session, "BS-1500", "Balance sheet fixed asset", "Asset",
        headers["ASSET_FIXED"], "100.00", date.today(),
    )
    accounts.create_account(
        session, "BS-1000", "Balance sheet cash", "Asset",
        headers["ASSET_CASH"], "50.00", date.today(),
    )
    accounts.create_account(
        session, "BS-2200", "Balance sheet loan", "Liability",
        headers["LIABILITY_LOANS"], "-30.00", date.today(),
    )
    accounts.create_account(
        session, "BS-3200", "Balance sheet capital", "Equity",
        headers["EQUITY_OWNER"], "-120.00", date.today(),
    )
    account_by_name = {
        account.name.lower(): account
        for account in accounts.list_accounts(session)
    }
    voucher_id = vouchers.create_draft(
        session,
        date.today(),
        "Current period earnings",
        [
            {"account_id": account_by_name["balance sheet cash"].id, "debit": "20"},
            {"account_id": account_by_name["sales revenue"].id, "credit": "30"},
            {"account_id": account_by_name["rent expense"].id, "debit": "10"},
        ],
    )
    vouchers.submit(session, voucher_id)
    vouchers.approve(session, voucher_id)
    vouchers.post(session, voucher_id)

    report = reports.balance_sheet(session, date.today())
    asset_rows = {row.code: row for row in report.assets}
    capital_rows = {
        row.code: row for row in report.liabilities_and_capital
    }
    assert asset_rows["BS-1500"].subgroup == "NON-CURRENT / FIXED ASSETS"
    assert asset_rows["BS-1500"].amount == Decimal("100.00")
    assert report.current_earnings == Decimal("20.00")
    assert capital_rows["BS-2200"].amount == Decimal("30.00")
    assert capital_rows["BS-3200"].amount == Decimal("120.00")
    assert report.total_assets == Decimal("170.00")
    assert report.total_liabilities_and_capital == Decimal("170.00")


def test_bank_reconciliation_entry_match_unmatch_and_report(accounting):
    conn, factory, session = accounting
    accounts = AccountService(factory)
    vouchers = VoucherService(factory)
    reconciliation = BankReconciliationService(factory)
    bank_id = next(
        account.id
        for account in accounts.list_accounts(session)
        if account.name.lower() == "cash in hand"
    )
    voucher_id = vouchers.create_draft(
        session,
        date.today(),
        "Bank deposit",
        [
            {"account_id": bank_id, "debit": "100"},
            {
                "account_id": next(
                    account.id
                    for account in accounts.list_accounts(session)
                    if account.name.lower() == "service income"
                ),
                "credit": "100",
            },
        ],
    )
    vouchers.submit(session, voucher_id)
    vouchers.approve(session, voucher_id)
    vouchers.post(session, voucher_id)
    journal_line_id = conn.execute(
        """SELECT jl.id FROM journal_lines jl
           JOIN journal_entries je ON je.id = jl.entry_id
           WHERE je.voucher_id = %s AND jl.account_id = %s""",
        (voucher_id, bank_id),
    ).fetchone()[0]

    statement_id = reconciliation.add_statement_line(
        session, bank_id, date.today(), "Customer deposit", "100.00", "BANK-001"
    )
    with pytest.raises(BankReconciliationError, match="already exists"):
        reconciliation.add_statement_line(
            session, bank_id, date.today(), "Duplicate", "100", "BANK-001"
        )
    mismatch_id = reconciliation.add_statement_line(
        session, bank_id, date.today(), "Incorrect bank amount", "99", "BANK-002"
    )
    with pytest.raises(PermissionDenied):
        reconciliation.add_statement_line(
            Session(session.user_id, "readonly", frozenset({P.REPORT_VIEW})),
            bank_id,
            date.today(),
            "Unauthorized",
            "1",
        )

    before_match = reconciliation.report(
        session, bank_id, date.today(), date.today()
    )
    assert {row.status for row in before_match} == {"STATEMENT ONLY", "BOOK ONLY"}
    with pytest.raises(BankReconciliationError, match="signed bank journal"):
        reconciliation.match(session, mismatch_id, journal_line_id)

    reconciliation.match(session, statement_id, journal_line_id)
    statement = reconciliation.statement_lines(
        session, bank_id, date.today(), date.today()
    )[0]
    assert statement.is_reconciled
    assert statement.voucher_no
    assert reconciliation.unmatched_book_lines(
        session, bank_id, date.today(), date.today()
    ) == []
    matched_report = reconciliation.report(
        session, bank_id, date.today(), date.today()
    )
    matched = [row for row in matched_report if row.status == "MATCHED"]
    assert len(matched) == 1
    assert matched[0].book_amount == Decimal("100.00")

    reconciliation.unmatch(session, statement_id)
    assert not reconciliation.statement_lines(
        session, bank_id, date.today(), date.today()
    )[0].is_reconciled
    assert len(
        reconciliation.unmatched_book_lines(
            session, bank_id, date.today(), date.today()
        )
    ) == 1
    assert conn.execute(
        """SELECT COUNT(*) FROM audit_log
           WHERE entity = 'bank_statement_line' AND entity_id = %s""",
        (statement_id,),
    ).fetchone()[0] == 3


def test_live_database_validator_passes_on_balanced_accounting_schema(accounting):
    conn, _, _ = accounting

    results = run_checks(conn)

    assert len(results) == 10
    assert all(passed and violations == 0 for _, passed, violations in results)


def test_attendance_import_logs_imported_duplicate_and_invalid_rows(accounting):
    conn, factory, session = accounting
    conn.execute(
        "INSERT INTO departments (code, name) VALUES ('ATT', 'Attendance Test')"
    )
    EmployeeService(factory).create_employee(
        session,
        Employee(
            employee_id="ATT-001",
            full_name="Attendance Test",
            cnic="12345-1234567-1",
            phone="03001234567",
            email="attendance@example.com",
            department="Attendance Test",
            designation="Operator",
            joining_date=date.today(),
            salary=Decimal("1000.00"),
            status="Active",
        ),
    )
    service = AttendanceImportService(factory)
    rows = [
        {
            "Employee ID": "ATT-001",
            "Punch": "2026-03-01T08:00:00",
            "_source_row": 2,
        },
        {
            "Employee ID": "ATT-001",
            "Punch": "2026-03-01T08:00:00",
            "_source_row": 3,
        },
        {
            "Employee ID": "UNKNOWN",
            "Punch": "2026-03-01T08:00:00",
            "_source_row": 4,
        },
        {
            "Employee ID": "ATT-001",
            "Punch": "not a date",
            "_source_row": 5,
        },
    ]

    result = service.import_rows(
        session,
        "iVMS-export.csv",
        rows,
        {
            "employee_code": "Employee ID",
            "punch_datetime": "Punch",
            "punch_date": None,
            "punch_time": None,
            "device_id": None,
        },
    )

    assert (result.imported_count, result.duplicate_count, result.rejected_count) == (
        1, 1, 2,
    )
    assert result.status == "CompletedWithErrors"
    log = service.list_import_rows(session, result.batch_id)
    assert [row["status"] for row in log] == [
        "Imported", "Duplicate", "Rejected", "Rejected",
    ]
    assert conn.execute(
        "SELECT COUNT(*) FROM attendance_punches"
    ).fetchone()[0] == 1
    assert conn.execute(
        """SELECT COUNT(*) FROM audit_log
           WHERE entity = 'attendance_import_batch' AND entity_id = %s""",
        (result.batch_id,),
    ).fetchone()[0] == 1


def test_payroll_run_calculates_payslips_and_posts_through_voucher_workflow(
    accounting,
):
    conn, factory, session = accounting
    conn.execute(
        "INSERT INTO departments (code, name) VALUES ('PAY', 'Payroll Test')"
    )
    employee = Employee(
        employee_id="PAY-001",
        full_name="Payroll Test",
        cnic="54321-7654321-9",
        phone="03007654321",
        email="payroll@example.com",
        department="Payroll Test",
        designation="Producer",
        joining_date=date.today(),
        salary=Decimal("3000.00"),
        status="Active",
    )
    EmployeeService(factory).create_employee(session, employee)
    unassigned_employee = Employee(
        employee_id="PAY-UNASSIGNED",
        full_name="Unassigned Payroll Test",
        cnic="54321-7654321-8",
        phone="03007654322",
        email="payroll-unassigned@example.com",
        department="Payroll Test",
        designation="Assistant",
        joining_date=date.today(),
        salary=Decimal("2000.00"),
        status="Active",
    )
    EmployeeService(factory).create_employee(session, unassigned_employee)

    accounts = {
        account.name.casefold(): account
        for account in AccountService(factory).list_accounts(session)
    }
    payroll = PayrollService(factory)
    structure_id = payroll.create_salary_structure(
        session,
        "Monthly Production",
        accounts["salary expense"].id,
        accounts["salaries payable"].id,
        [
            {
                "name": "Housing",
                "component_type": "Allowance",
                "amount": Decimal("100.00"),
                "account_id": accounts["rent expense"].id,
            },
            {
                "name": "Withholding",
                "component_type": "Deduction",
                "amount": Decimal("50.00"),
                "account_id": accounts["accounts payable"].id,
            },
        ],
    )
    payroll.assign_employee(session, employee.employee_id, structure_id)

    month = date.today().replace(day=1)
    punches = [
        {
            "Employee": employee.employee_id,
            "Punch": (
                month + timedelta(days=index)
            ).isoformat() + "T08:00:00",
        }
        for index in range(13)
    ]
    attendance = AttendanceImportService(factory).import_rows(
        session,
        "payroll-attendance.csv",
        punches,
        {
            "employee_code": "Employee",
            "punch_datetime": "Punch",
            "punch_date": None,
            "punch_time": None,
            "device_id": None,
        },
    )
    assert attendance.imported_count == 13

    with pytest.raises(PayrollError, match="Assign every active"):
        payroll.create_monthly_run(session, month, 26)
    payroll.assign_employee(
        session, unassigned_employee.employee_id, structure_id
    )

    result = payroll.create_monthly_run(session, month, 26)
    assert result.employee_count == 2
    assert result.total_base == Decimal("1500.00")
    assert result.total_allowances == Decimal("50.00")
    assert result.total_deductions == Decimal("25.00")
    assert result.total_net == Decimal("1525.00")
    with pytest.raises(PayrollError, match="already exists"):
        payroll.create_monthly_run(session, month, 26)

    item = next(
        item
        for item in payroll.list_run_items(session, result.run_id)
        if item["employee_code"] == employee.employee_id
    )
    payslip = payroll.get_payslip(session, item["id"])
    assert payslip["employee_code"] == employee.employee_id
    assert payslip["net_amount"] == Decimal("1525.00")
    assert [component["component_name"] for component in payslip["components"]] == [
        "Housing", "Withholding",
    ]

    restricted = Session(
        session.user_id, session.username, frozenset({P.PAYROLL_MANAGE})
    )
    with pytest.raises(PermissionDenied, match="voucher.create"):
        payroll.post_run(restricted, result.run_id)
    assert payroll.list_runs(session)[0]["status"] == "Draft"

    voucher_id = payroll.post_run(session, result.run_id)
    voucher = VoucherService(factory).get_voucher(session, voucher_id)
    assert voucher.header.status == "Posted"
    run = next(run for run in payroll.list_runs(session) if run["id"] == result.run_id)
    assert run["status"] == "Posted"
    assert run["voucher_id"] == voucher_id
    assert sum(line.debit for line in voucher.lines) == Decimal("1550.00")
    assert sum(line.credit for line in voucher.lines) == Decimal("1550.00")
    assert conn.execute(
        """SELECT COUNT(*) FROM audit_log
           WHERE entity = 'payroll_run' AND entity_id = %s""",
        (result.run_id,),
    ).fetchone()[0] == 2


def test_customer_and_supplier_subledgers_include_posted_sales_and_settlements(
    accounting,
):
    _, factory, session = accounting
    accounts = AccountService(factory)
    vouchers = VoucherService(factory)
    reports = ReportService(factory)
    parties = PartyService(factory)
    account_by_name = {
        account.name.lower(): account
        for account in accounts.list_accounts(session)
    }
    customer_id = parties.create_customer(session, "C-001", "Subledger customer")
    supplier_id = parties.create_supplier(session, "S-001", "Subledger supplier")
    with pytest.raises(VoucherError, match="require an active customer"):
        vouchers.create_draft(
            session,
            date.today(),
            "Unlinked sale",
            [
                {
                    "account_id": account_by_name["accounts receivable"].id,
                    "debit": "1",
                },
                {"account_id": account_by_name["sales revenue"].id, "credit": "1"},
            ],
            voucher_type="Sales",
            reference_no="UNLINKED",
        )

    transactions = [
        (
            "Sales",
            customer_id,
            [
                {"account_id": account_by_name["accounts receivable"].id, "debit": "100"},
                {
                    "account_id": account_by_name["sales revenue"].id, "credit": "100",
                    "quantity": "10", "rate": "10",
                },
            ],
            "INV-001",
        ),
        (
            "Receipt",
            customer_id,
            [
                {"account_id": account_by_name["cash in hand"].id, "debit": "30"},
                {"account_id": account_by_name["accounts receivable"].id, "credit": "30"},
            ],
            "",
        ),
        (
            "Purchase",
            supplier_id,
            [
                {
                    "account_id": account_by_name["rent expense"].id, "debit": "75",
                    "quantity": "3", "rate": "25",
                },
                {"account_id": account_by_name["accounts payable"].id, "credit": "75"},
            ],
            "SUP-001",
        ),
        (
            "Payment",
            supplier_id,
            [
                {"account_id": account_by_name["accounts payable"].id, "debit": "20"},
                {"account_id": account_by_name["cash in hand"].id, "credit": "20"},
            ],
            "",
        ),
    ]
    for voucher_type, party_id, lines, reference in transactions:
        customer_link = party_id if voucher_type in {"Sales", "Receipt"} else None
        supplier_link = party_id if voucher_type in {"Purchase", "Payment"} else None
        voucher_id = vouchers.create_draft(
            session,
            date.today(),
            voucher_type,
            lines,
            party_name="",
            voucher_type=voucher_type,
            reference_no=reference,
            customer_id=customer_link,
            supplier_id=supplier_link,
        )
        vouchers.submit(session, voucher_id)
        vouchers.approve(session, voucher_id)
        vouchers.post(session, voucher_id)

    customer_rows = reports.customer_subledger(session, date.today())
    supplier_rows = reports.supplier_subledger(session, date.today())
    assert [(row.code, row.balance) for row in customer_rows] == [
        ("C-001", Decimal("70.00"))
    ]
    assert [(row.code, row.balance) for row in supplier_rows] == [
        ("S-001", Decimal("55.00"))
    ]


def test_tax_codes_calculate_sales_and_purchase_tax_and_recalculate_on_edit(
    accounting,
):
    conn, factory, session = accounting
    accounts = AccountService(factory)
    vouchers = VoucherService(factory)
    parties = PartyService(factory)
    tax_codes = TaxCodeService(factory)
    account_by_name = {
        account.name.lower(): account
        for account in accounts.list_accounts(session)
    }
    output_tax_account = accounts.create_account(
        session, "TAX-S-01", "Output tax payable", "Liability"
    )
    input_tax_account = accounts.create_account(
        session, "TAX-P-01", "Input tax asset", "Asset"
    )
    sales_tax_id = tax_codes.create(
        session, "GST-S", "Sales GST", "Sales", "10.0000",
        output_tax_account,
    )
    purchase_tax_id = tax_codes.create(
        session, "GST-P", "Purchase GST", "Purchase", "5",
        input_tax_account,
    )
    customer_id = parties.create_customer(session, "TAX-C", "Tax customer")
    supplier_id = parties.create_supplier(session, "TAX-S", "Tax supplier")

    sales_id = vouchers.create_draft(
        session,
        date.today(),
        "Taxable sale",
        [
            {"account_id": account_by_name["accounts receivable"].id, "debit": "100"},
            {
                "account_id": account_by_name["sales revenue"].id, "credit": "100",
                "quantity": "10", "rate": "10",
            },
        ],
        voucher_type="Sales",
        reference_no="TAX-INV-1",
        customer_id=customer_id,
        tax_code_id=sales_tax_id,
    )
    sales = vouchers.get_voucher(session, sales_id)
    assert sales.header.tax_amount == Decimal("10.00")
    assert sum(line.debit for line in sales.lines) == Decimal("110.00")
    assert sum(line.credit for line in sales.lines) == Decimal("110.00")
    assert sum(line.is_tax_line for line in sales.lines) == 1

    base_lines = [
        {
            "account_id": line.account_id,
            "debit": (
                line.debit - line.tax_adjustment
                if line.debit > 0 else line.debit
            ),
            "credit": (
                line.credit - line.tax_adjustment
                if line.credit > 0 else line.credit
            ),
            "description": line.description,
            "quantity": line.quantity,
            "rate": line.rate,
            "line_amount": line.line_amount,
        }
        for line in sales.lines
        if not line.is_tax_line
    ]
    vouchers.update_draft(
        session,
        sales_id,
        date.today(),
        "Taxable sale edited",
        base_lines,
        voucher_type="Sales",
        reference_no="TAX-INV-1",
        customer_id=customer_id,
        tax_code_id=sales_tax_id,
    )
    edited_sales = vouchers.get_voucher(session, sales_id)
    assert edited_sales.header.tax_amount == Decimal("10.00")
    assert sum(line.is_tax_line for line in edited_sales.lines) == 1
    vouchers.submit(session, sales_id)
    vouchers.approve(session, sales_id)
    vouchers.post(session, sales_id)

    purchase_id = vouchers.create_draft(
        session,
        date.today(),
        "Taxable purchase",
        [
            {
                "account_id": account_by_name["rent expense"].id, "debit": "200",
                "quantity": "2", "rate": "100",
            },
            {"account_id": account_by_name["accounts payable"].id, "credit": "200"},
        ],
        voucher_type="Purchase",
        reference_no="TAX-PUR-1",
        supplier_id=supplier_id,
        tax_code_id=purchase_tax_id,
    )
    purchase = vouchers.get_voucher(session, purchase_id)
    assert purchase.header.tax_amount == Decimal("10.00")
    assert sum(line.debit for line in purchase.lines) == Decimal("210.00")
    assert sum(line.credit for line in purchase.lines) == Decimal("210.00")
    tax_line = next(line for line in purchase.lines if line.is_tax_line)
    assert tax_line.account_id == input_tax_account
    vouchers.submit(session, purchase_id)
    vouchers.approve(session, purchase_id)
    vouchers.post(session, purchase_id)
    assert conn.execute(
        """SELECT COUNT(*) FROM journal_lines jl
           JOIN journal_entries je ON je.id = jl.entry_id
           WHERE je.voucher_id = %s AND jl.account_id = %s""",
        (sales_id, output_tax_account),
    ).fetchone()[0] == 1
    assert conn.execute(
        """SELECT COUNT(*) FROM journal_lines jl
           JOIN journal_entries je ON je.id = jl.entry_id
           WHERE je.voucher_id = %s AND jl.account_id = %s""",
        (purchase_id, input_tax_account),
    ).fetchone()[0] == 1

