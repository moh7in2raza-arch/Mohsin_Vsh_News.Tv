from datetime import date
from decimal import Decimal

import pytest

from src.app.application.services.permission_service import PermissionDenied
from src.app.application.services.report_service import ReportService
from src.app.application.session import Session
from src.app.domain.security import permissions as P


class _Reports:
    def trial_balance(self, as_of):
        return [
            {
                "code": "1000",
                "name": "Cash",
                "debit": Decimal("125.00"),
                "credit": Decimal("0.00"),
            }
        ]

    def general_ledger(self, date_from, date_to):
        return [
            {
                "code": "1000",
                "name": "Cash",
                "opening_balance": Decimal("100.00"),
                "debit": Decimal("25.00"),
                "credit": Decimal("0.00"),
            }
        ]

    def ledger_opening(self, account_id, date_from):
        return Decimal("80.00")

    def opening_balances(self, account_id, date_from):
        return Decimal("20.00")

    def ledger_rows(self, account_id, date_from, date_to):
        return [
            {
                "entry_date": date(2026, 12, 3),
                "voucher_no": "PV-2026-00001",
                "narration": "Payment",
                "debit": Decimal("25.00"),
                "credit": Decimal("0.00"),
                "kind": "Posting",
                "cheque_no": "",
                "cheque_date": None,
                "party_name": "",
            }
        ]


class _UnitOfWork:
    def __init__(self):
        self.reports = _Reports()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def _service():
    return ReportService(_UnitOfWork)


def test_trial_balance_requires_report_permission():
    session = Session(1, "clerk", frozenset())

    with pytest.raises(PermissionDenied):
        _service().trial_balance(session, date(2026, 12, 3))


def test_trial_balance_returns_debit_and_credit_rows():
    session = Session(1, "accountant", frozenset({P.REPORT_VIEW}))

    rows = _service().trial_balance(session, date(2026, 12, 3))

    assert len(rows) == 1
    assert rows[0].code == "1000"
    assert rows[0].debit == Decimal("125.00")
    assert rows[0].credit == Decimal("0.00")


def test_general_ledger_combines_opening_balance_and_period_activity():
    session = Session(1, "accountant", frozenset({P.REPORT_VIEW}))

    rows = _service().general_ledger(
        session, date(2026, 12, 1), date(2026, 12, 31)
    )

    assert rows[0].opening_balance == Decimal("100.00")
    assert rows[0].debit == Decimal("25.00")
    assert rows[0].credit == Decimal("0.00")
    assert rows[0].closing_balance == Decimal("125.00")


def test_account_ledger_combines_opening_sources_and_running_activity():
    session = Session(1, "accountant", frozenset({P.REPORT_VIEW}))

    rows = _service().account_ledger(
        session, 7, date(2026, 12, 1), date(2026, 12, 31)
    )

    assert rows[0].narration == "Opening balance"
    assert rows[0].balance == Decimal("100.00")
    assert rows[1].voucher_no == "PV-2026-00001"
    assert rows[1].balance == Decimal("125.00")


def test_ledger_reports_reject_reversed_date_ranges():
    session = Session(1, "accountant", frozenset({P.REPORT_VIEW}))

    with pytest.raises(ValueError, match="Start date"):
        _service().general_ledger(
            session, date(2026, 12, 31), date(2026, 12, 1)
        )

    with pytest.raises(ValueError, match="Start date"):
        _service().account_ledger(
            session, 7, date(2026, 12, 31), date(2026, 12, 1)
        )
