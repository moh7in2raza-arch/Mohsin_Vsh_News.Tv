import pytest

from src.app.application.services.cost_center_service import (
    CostCenterError,
    CostCenterService,
)
from src.app.application.services.permission_service import PermissionDenied
from src.app.application.session import Session
from src.app.domain.security import permissions as P


class _Audit:
    def __init__(self):
        self.records = []

    def record(self, *record):
        self.records.append(record)


class _CostCenters:
    def __init__(self):
        self.inserted = []

    def list_active(self):
        return [{"id": 4, "code": "OPS", "name": "Operations", "is_active": True}]

    def insert(self, code, name):
        self.inserted.append((code, name))
        return 4


class _UnitOfWork:
    def __init__(self):
        self.cost_centers = _CostCenters()
        self.audit = _Audit()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_cost_center_create_requires_permission_and_audits():
    uow = _UnitOfWork()
    service = CostCenterService(lambda: uow)
    session = Session(2, "admin", frozenset({P.COST_CENTER_MANAGE}))

    assert service.create(session, " OPS ", " Operations ") == 4
    assert uow.cost_centers.inserted == [("OPS", "Operations")]
    assert uow.audit.records == [(2, "cost_center.create", "cost_center", 4)]

    with pytest.raises(CostCenterError, match="required"):
        service.create(session, "", "No code")

    denied = Session(3, "clerk", frozenset())
    with pytest.raises(PermissionDenied):
        service.create(denied, "SALES", "Sales")
    with pytest.raises(PermissionDenied):
        service.list_active(denied)


def test_cost_center_list_allows_authorized_accounting_and_report_roles():
    uow = _UnitOfWork()
    service = CostCenterService(lambda: uow)
    session = Session(5, "accountant", frozenset({P.REPORT_VIEW}))

    assert service.list_active(session) == [
        {"id": 4, "code": "OPS", "name": "Operations", "is_active": True}
    ]
