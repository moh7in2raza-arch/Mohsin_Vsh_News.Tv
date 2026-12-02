from datetime import date
from decimal import Decimal

import pytest

from src.app.application.services.account_service import AccountError, AccountService
from src.app.application.services.permission_service import PermissionDenied
from src.app.application.session import Session
from src.app.domain.security import permissions as P


class _Accounts:
    def __init__(self):
        self.updated = None

    def update_opening_balance(self, account_id, amount, effective_date):
        self.updated = (account_id, amount, effective_date)
        return account_id == 8


class _Audit:
    def __init__(self):
        self.records = []

    def record(self, *record):
        self.records.append(record)


class _UnitOfWork:
    def __init__(self):
        self.accounts = _Accounts()
        self.audit = _Audit()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_setting_opening_balance_validates_and_audits():
    uow = _UnitOfWork()
    service = AccountService(lambda: uow)
    session = Session(2, "accountant", frozenset({P.ACCOUNT_MANAGE}))
    effective_date = date(2026, 1, 1)

    service.set_opening_balance(session, 8, "-123.456", effective_date)

    assert uow.accounts.updated == (
        8,
        Decimal("-123.46"),
        effective_date,
    )
    assert uow.audit.records == [
        (2, "account.opening_balance.update", "account", 8)
    ]

    with pytest.raises(AccountError, match="finite"):
        service.set_opening_balance(session, 8, "NaN", effective_date)
    with pytest.raises(AccountError, match="not found"):
        service.set_opening_balance(session, 9, "10.00", effective_date)


def test_setting_opening_balance_requires_account_management_permission():
    service = AccountService(_UnitOfWork)
    session = Session(2, "clerk", frozenset({P.REPORT_VIEW}))

    with pytest.raises(PermissionDenied):
        service.set_opening_balance(session, 8, "10.00", date(2026, 1, 1))
