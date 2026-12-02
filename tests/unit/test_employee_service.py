from decimal import Decimal

import pytest

from src.app.application.services.employee_service import EmployeeService
from src.app.application.services.permission_service import PermissionDenied
from src.app.application.session import Session
from src.app.domain.hr.employee import Employee
from src.app.domain.security import permissions as P


class _EmployeeRepository:
    def __init__(self):
        self.rows = [
            {
                "employee_code": "EMP-1",
                "full_name": "Test Employee",
                "department": "Accounts",
                "designation": "Clerk",
                "cnic": "12345-1234567-1",
                "phone": "03001234567",
                "joining_date": None,
                "salary": Decimal("50000.00"),
                "status": "Active",
            }
        ]
        self.added = []

    def list_all(self):
        return [dict(row) for row in self.rows]

    def add(self, employee):
        self.added.append(employee)
        return 12

    def update(self, employee):
        return None

    def delete(self, employee_id):
        return None

    def get(self, employee_id):
        return None


class _Audit:
    def __init__(self):
        self.entries = []

    def record(self, *entry):
        self.entries.append(entry)


class _UnitOfWork:
    def __init__(self):
        self.employees = _EmployeeRepository()
        self.audit = _Audit()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def _factory():
    state = _UnitOfWork()
    return lambda: state, state


@pytest.mark.parametrize("operation", ["create_employee", "update_employee", "delete_employee"])
def test_employee_mutations_require_employee_manage_permission(operation):
    factory, state = _factory()
    service = EmployeeService(factory)
    employee = Employee(
        employee_id="EMP-2",
        full_name="Test Employee",
        cnic="12345-1234567-1",
        phone="03001234567",
        email="",
        department="Accounts",
        designation="Clerk",
        joining_date=None,
        salary=Decimal("1000.00"),
        status="Active",
    )

    args = (
        (Session(2, "viewer", frozenset()), employee)
        if operation != "delete_employee"
        else (Session(2, "viewer", frozenset()), "EMP-1")
    )
    with pytest.raises(PermissionDenied):
        getattr(service, operation)(*args)

    assert state.employees.added == []
    assert state.audit.entries == []


def test_employee_mutation_is_audited_in_the_unit_of_work():
    factory, state = _factory()
    service = EmployeeService(factory)
    session = Session(1, "admin", frozenset({P.EMPLOYEE_MANAGE}))
    employee = Employee(
        employee_id="EMP-2",
        full_name="Test Employee",
        cnic="12345-1234567-1",
        phone="03001234567",
        email="",
        department="Accounts",
        designation="Clerk",
        joining_date=None,
        salary=Decimal("1000.00"),
        status="Active",
    )

    service.create_employee(session, employee)

    assert state.audit.entries == [
        (1, "employee.create", "employee", 12)
    ]


def test_employee_listing_masks_sensitive_fields_for_viewers_and_exports():
    factory, _ = _factory()
    service = EmployeeService(factory)
    viewer = Session(2, "viewer", frozenset({P.EMPLOYEE_VIEW}))
    sensitive_viewer = Session(
        3, "view-only", frozenset({P.EMPLOYEE_VIEW, P.EMPLOYEE_SENSITIVE_VIEW})
    )
    exporter = Session(
        4,
        "exporter",
        frozenset({
            P.EMPLOYEE_VIEW,
            P.EMPLOYEE_SENSITIVE_VIEW,
            P.EMPLOYEE_SENSITIVE_EXPORT,
        }),
    )

    masked = service.list_employees(viewer)[0]
    restricted_export = service.list_employees(sensitive_viewer, for_export=True)[0]
    permitted_export = service.list_employees(exporter, for_export=True)[0]

    assert masked["cnic"] == "*****-*******-*"
    assert masked["salary"] == "***"
    assert restricted_export["cnic"] == "*****-*******-*"
    assert restricted_export["salary"] == "***"
    assert permitted_export["cnic"] == "12345-1234567-1"
    assert permitted_export["salary"] == Decimal("50000.00")
