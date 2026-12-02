import pytest

from src.app.application.services.party_service import PartyError, PartyService
from src.app.application.services.permission_service import PermissionDenied
from src.app.application.session import Session
from src.app.domain.security import permissions as P


class _Parties:
    def __init__(self):
        self.inserted = []

    def list_active(self, party_type):
        return [{"id": 6, "code": "C-1", "name": "Customer", "is_active": True}]

    def get_active(self, party_type, party_id):
        if party_id == 6:
            return {"id": 6, "code": "C-1", "name": "Customer"}
        return None

    def insert(self, party_type, code, name, phone, email):
        self.inserted.append((party_type, code, name, phone, email))
        return 6

    def code_exists(self, party_type, code):
        return code == "TAKEN"


class _Audit:
    def __init__(self):
        self.records = []

    def record(self, *record):
        self.records.append(record)


class _UnitOfWork:
    def __init__(self):
        self.parties = _Parties()
        self.audit = _Audit()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_party_master_mutations_are_permission_checked_and_audited():
    uow = _UnitOfWork()
    service = PartyService(lambda: uow)
    admin = Session(2, "admin", frozenset({P.ACCOUNT_MANAGE}))

    assert service.create_customer(
        admin, " C-1 ", " Customer ", "123", "customer@example.com"
    ) == 6
    assert uow.parties.inserted == [
        ("customer", "C-1", "Customer", "123", "customer@example.com")
    ]
    assert uow.audit.records == [(2, "customer.create", "customer", 6)]

    with pytest.raises(PartyError, match="required"):
        service.create_supplier(admin, "", "Supplier")
    with pytest.raises(PartyError, match="email"):
        service.create_customer(admin, "C-2", "Customer 2", email="invalid")
    with pytest.raises(PartyError, match="already exists"):
        service.create_customer(admin, "TAKEN", "Duplicate")

    clerk = Session(3, "clerk", frozenset({P.VOUCHER_CREATE}))
    with pytest.raises(PermissionDenied):
        service.create_customer(clerk, "C-3", "Customer 3")
    assert service.list_customers(clerk)[0]["id"] == 6
