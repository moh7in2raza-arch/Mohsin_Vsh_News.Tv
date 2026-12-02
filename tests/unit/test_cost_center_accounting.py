from datetime import date
from decimal import Decimal

import pytest

from src.app.application.services.voucher_service import VoucherError, VoucherService
from src.app.application.session import Session
from src.app.domain.accounting.journal import JournalLine, reverse_lines
from src.app.domain.security import permissions as P
from src.app.infrastructure.repositories.report_repository import ReportRepository


class _Cursor:
    def __init__(self, connection):
        self.connection = connection

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, sql, params):
        self.connection.sql = sql
        self.connection.params = params

    def fetchall(self):
        return []

    def fetchone(self):
        return {"net": Decimal("0")}


class _Connection:
    def cursor(self, **kwargs):
        return _Cursor(self)


def test_cost_center_filter_is_applied_to_trial_balance_and_ledger():
    conn = _Connection()
    reports = ReportRepository(conn)
    as_of = date(2026, 12, 31)

    reports.trial_balance(as_of, 7)
    assert "jl.cost_center_id = %s" in conn.sql
    assert conn.params[:3] == (as_of, 7, 7)

    reports.ledger_opening(3, date(2026, 1, 1), 7)
    assert "jl.cost_center_id = %s" in conn.sql
    assert conn.params == (
        7, date(2026, 1, 1), date(2026, 1, 1), 7, 7, 3,
    )

    reports.ledger_rows(3, date(2026, 1, 1), as_of, 7)
    assert "jl.cost_center_id = %s" in conn.sql
    assert conn.params == (3, date(2026, 1, 1), as_of, 7, 7)


def test_reversal_keeps_cost_center_allocation():
    reversed_lines = reverse_lines(
        [JournalLine(3, Decimal("10"), Decimal("0"), 7)]
    )
    assert reversed_lines == [
        JournalLine(3, Decimal("0"), Decimal("10"), 7)
    ]


class _VoucherRepository:
    def is_period_open(self, voucher_date, lock=False):
        return True


class _Accounts:
    def usable_ids(self, account_ids):
        return account_ids

    def posting_details(self, account_ids):
        return {account_id: {"type": "Expense", "header_code": "EXPENSE"} for account_id in account_ids}


class _CostCenters:
    def active_ids(self, ids):
        return {center_id for center_id in ids if center_id == 7}


class _Audit:
    def record(self, *args):
        pass


class _UnitOfWork:
    def __init__(self):
        self.vouchers = _VoucherRepository()
        self.accounts = _Accounts()
        self.cost_centers = _CostCenters()
        self.audit = _Audit()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_voucher_rejects_unknown_cost_center_before_writing():
    service = VoucherService(_UnitOfWork)
    session = Session(1, "clerk", frozenset({P.VOUCHER_CREATE}))
    lines = [
        {"account_id": 1, "debit": "12.00", "cost_center_id": 99},
        {"account_id": 2, "credit": "12.00"},
    ]

    with pytest.raises(VoucherError, match="unknown or inactive cost center"):
        service.create_draft(session, date(2026, 1, 1), "", lines)
