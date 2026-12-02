from datetime import date
from pathlib import Path
from decimal import Decimal

import pytest

from src.app.application.services.employee_service import EmployeeService
from src.app.application.services.permission_service import PermissionDenied
from src.app.application.services.employee_service import (
    MAX_DOCUMENT_SIZE,
    EmployeeDocumentError,
)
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
        self.documents = {}

    def list_all(self, query=None, limit=None, offset=0):
        return [dict(row) for row in self.rows]

    def list_active_departments(self):
        return ["Accounts", "Human Resources"]

    def database_id(self, employee_id):
        return 12 if employee_id == "EMP-1" else None

    def add(self, employee):
        self.added.append(employee)
        return 12

    def update(self, employee):
        return None

    def delete(self, employee_id):
        return None

    def get(self, employee_id):
        return None

    def list_documents(self, employee_code):
        return []

    def add_document(self, **values):
        self.added.append(values)
        self.documents[21] = {"id": 21, **values}
        return 21

    def get_document(self, document_id):
        return self.documents.get(document_id)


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
        joining_date=date(2026, 1, 1),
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
    session = Session(
        1, "admin", frozenset({P.EMPLOYEE_MANAGE, P.EMPLOYEE_SENSITIVE_VIEW})
    )
    employee = Employee(
        employee_id="EMP-2",
        full_name="Test Employee",
        cnic="12345-1234567-1",
        phone="03001234567",
        email="",
        department="Accounts",
        designation="Clerk",
        joining_date=date(2026, 1, 1),
        salary=Decimal("1000.00"),
        status="Active",
    )

    service.create_employee(session, employee)

    assert state.audit.entries == [
        (1, "employee.create", "employee", 12)
    ]


def test_employee_update_and_delete_are_audited():
    factory, state = _factory()
    service = EmployeeService(factory)
    session = Session(
        1, "admin", frozenset({P.EMPLOYEE_MANAGE, P.EMPLOYEE_SENSITIVE_VIEW})
    )
    employee = Employee(
        employee_id="EMP-1",
        full_name="Test Employee",
        cnic="12345-1234567-1",
        phone="03001234567",
        email="",
        department="Accounts",
        designation="Clerk",
        joining_date=date(2026, 1, 1),
        salary=Decimal("1000.00"),
        status="Active",
    )

    service.update_employee(session, employee)
    service.delete_employee(session, "EMP-1")

    assert [entry[1] for entry in state.audit.entries] == [
        "employee.update",
        "employee.delete",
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


def test_document_attachment_is_stored_with_metadata_and_audit(tmp_path):
    factory, state = _factory()
    service = EmployeeService(factory, document_root=tmp_path)
    session = Session(1, "admin", frozenset({P.EMPLOYEE_MANAGE}))
    source = tmp_path / "source.pdf"
    source.write_bytes(b"%PDF-1.7\nemployee-file")

    document_id = service.attach_document(session, "EMP-1", source)

    metadata = state.employees.documents[document_id]
    stored_path = metadata["stored_path"]
    assert stored_path != str(source)
    assert Path(stored_path).read_bytes() == source.read_bytes()
    assert metadata["original_filename"] == "source.pdf"
    assert metadata["size_bytes"] == len(source.read_bytes())
    assert state.audit.entries[-1] == (
        1,
        "employee.document.attach",
        "employee_document",
        document_id,
    )


def test_document_attachment_rejects_unsupported_and_oversized_files(tmp_path):
    factory, _ = _factory()
    service = EmployeeService(factory, document_root=tmp_path / "stored")
    session = Session(1, "admin", frozenset({P.EMPLOYEE_MANAGE}))
    unsupported = tmp_path / "script.exe"
    unsupported.write_bytes(b"MZ")
    oversized = tmp_path / "large.pdf"
    with oversized.open("wb") as file:
        file.truncate(MAX_DOCUMENT_SIZE + 1)

    with pytest.raises(EmployeeDocumentError, match="Only PDF"):
        service.attach_document(session, "EMP-1", unsupported)
    with pytest.raises(EmployeeDocumentError, match="10 MiB"):
        service.attach_document(session, "EMP-1", oversized)


def test_document_listing_and_open_require_document_view_permission(tmp_path):
    factory, _ = _factory()
    service = EmployeeService(factory, document_root=tmp_path)
    session = Session(2, "viewer", frozenset({P.EMPLOYEE_VIEW}))

    with pytest.raises(PermissionDenied):
        service.list_employee_documents(session, "EMP-1")
    with pytest.raises(PermissionDenied):
        service.employee_document_path(session, 21)
