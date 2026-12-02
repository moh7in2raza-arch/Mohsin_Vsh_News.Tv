from decimal import Decimal

import pytest

from src.app.application.services.permission_service import PermissionDenied
from src.app.application.services.tax_code_service import (
    TaxCodeError,
    TaxCodeService,
)
from src.app.application.session import Session
from src.app.domain.security import permissions as P


class _TaxCodes:
    def __init__(self):
        self.inserted = []

    def code_exists(self, code):
        return code == "USED"

    def insert(self, *values):
        self.inserted.append(values)
        return 12


class _Accounts:
    def posting_details(self, ids):
        account_id = next(iter(ids))
        account_type = {3: "Liability", 4: "Asset"}.get(account_id)
        return (
            {account_id: {"type": account_type}}
            if account_type is not None
            else {}
        )


class _Audit:
    def __init__(self):
        self.records = []

    def record(self, *record):
        self.records.append(record)


class _UnitOfWork:
    def __init__(self):
        self.tax_codes = _TaxCodes()
        self.accounts = _Accounts()
        self.audit = _Audit()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_tax_code_create_validates_account_and_audits():
    uow = _UnitOfWork()
    service = TaxCodeService(lambda: uow)
    session = Session(2, "accountant", frozenset({P.TAX_CODE_MANAGE}))

    assert service.create(session, " GST ", " General Tax ", "Sales", "7.5", 3) == 12
    assert uow.tax_codes.inserted == [
        ("GST", "General Tax", "Sales", Decimal("7.5"), 3)
    ]
    assert uow.audit.records == [(2, "tax_code.create", "tax_code", 12)]

    with pytest.raises(TaxCodeError, match="already exists"):
        service.create(session, "USED", "Duplicate", "Sales", "5", 3)
    with pytest.raises(TaxCodeError, match="active liability"):
        service.create(session, "GST-P", "Input tax", "Sales", "5", 4)
    with pytest.raises(TaxCodeError, match="at most four decimals"):
        service.create(session, "GST-X", "Bad rate", "Sales", "1.12345", 3)


def test_tax_code_mutation_requires_tax_management_permission():
    service = TaxCodeService(_UnitOfWork)
    session = Session(7, "clerk", frozenset({P.VOUCHER_CREATE}))

    with pytest.raises(PermissionDenied):
        service.create(session, "GST", "General Tax", "Sales", "5", 3)
