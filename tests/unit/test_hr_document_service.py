from datetime import date
from decimal import Decimal
from hashlib import sha256
from zipfile import ZipFile

import pytest

from src.app.application.services.hr_document_registry import (
    APPROVED_APPLICATION_FORM_SHA256,
    HR_DOCUMENT_TYPE_BY_CODE,
    HR_DOCUMENT_TYPES,
)
from src.app.application.services.hr_document_service import (
    HrDocumentError,
    HrDocumentService,
)
from src.app.application.services import hr_document_service as service_module
from src.app.application.services.permission_service import (
    PermissionDenied,
)
from src.app.application.session import Session
from src.app.domain.hr.employee import Employee
from src.app.domain.security import permissions as P
from src.app.application.services.word_document_service import MASTER_TEMPLATE


_EXPORT_PERMISSIONS = frozenset(
    {
        P.EMPLOYEE_VIEW,
        P.EMPLOYEE_MANAGE,
        P.EMPLOYEE_SENSITIVE_EXPORT,
    }
)


def _session(permissions=_EXPORT_PERMISSIONS):
    return Session(7, "hr-user", frozenset(permissions))


def _employee():
    return Employee(
        employee_id="EMP-7",
        full_name="Test Employee",
        cnic="12345-6789012-3",
        phone="0300-1234567",
        email="test@example.com",
        department="News",
        designation="Reporter",
        joining_date=date(2025, 1, 1),
        salary=Decimal("65000.00"),
        status="Active",
    )


class _FakeUnitOfWork:
    def __init__(self, employee, audit_events):
        self.employees = self
        self.audit = self
        self._employee = employee
        self._audit_events = audit_events

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def get(self, employee_code):
        return self._employee if employee_code == self._employee.employee_id else None

    def database_id(self, employee_code):
        return 17 if employee_code == self._employee.employee_id else None

    def record(self, user_id, action, entity, entity_id):
        self._audit_events.append((user_id, action, entity, entity_id))


def test_registry_enables_only_the_approved_application_form():
    enabled = [item for item in HR_DOCUMENT_TYPES if item.enabled]

    assert len(HR_DOCUMENT_TYPES) == 17
    assert [item.code for item in HR_DOCUMENT_TYPES[1:]] == [
        "appointment_letter",
        "offer_letter",
        "employment_contract",
        "salary_certificate",
        "experience_certificate",
        "noc_certificate",
        "leave_approval_letter",
        "promotion_letter",
        "increment_letter",
        "transfer_letter",
        "warning_letter",
        "show_cause_notice",
        "termination_letter",
        "resignation_acceptance_letter",
        "relieving_letter",
        "clearance_form",
    ]
    assert [item.code for item in enabled] == ["employee_application_form"]
    assert enabled[0].master_path == MASTER_TEMPLATE
    assert enabled[0].master_sha256 == APPROVED_APPLICATION_FORM_SHA256
    assert enabled[0].required_fields is None
    assert len(enabled[0].field_mappings) == 9

    pending = [
        item for item in HR_DOCUMENT_TYPES
        if item.status == "pending approved master"
    ]
    assert len(pending) == 16
    assert all(
        item.master_path is None
        and item.master_sha256 is None
        and item.field_mappings is None
        and item.required_fields is None
        and item.signature_cells is None
        for item in pending
    )


def test_pending_document_type_cannot_generate_or_create_an_output(tmp_path):
    factory_calls = []

    def fail_if_called():
        factory_calls.append(True)
        pytest.fail("Pending document types must fail before database access.")

    output = tmp_path / "appointment.docx"
    service = HrDocumentService(uow_factory=fail_if_called)

    with pytest.raises(HrDocumentError, match="pending an approved master"):
        service.generate_docx(
            _session(),
            "EMP-7",
            "appointment_letter",
            output,
        )

    assert not output.exists()
    assert factory_calls == []


@pytest.mark.parametrize(
    "permissions, missing",
    [
        (frozenset({P.EMPLOYEE_SENSITIVE_EXPORT}), P.EMPLOYEE_MANAGE),
        (frozenset({P.EMPLOYEE_MANAGE}), P.EMPLOYEE_SENSITIVE_EXPORT),
    ],
)
def test_generation_requires_both_employee_permissions(
    tmp_path, permissions, missing
):
    service = HrDocumentService(
        uow_factory=lambda: pytest.fail("Unauthorized generation reached the UoW.")
    )

    with pytest.raises(PermissionDenied, match=missing):
        service.generate_docx(
            _session(permissions),
            "EMP-7",
            "employee_application_form",
            tmp_path / "form.docx",
        )


def test_approved_form_generation_audits_and_preserves_master(tmp_path):
    employee = _employee()
    audit_events = []
    service = HrDocumentService(
        uow_factory=lambda: _FakeUnitOfWork(employee, audit_events)
    )
    master_hash = sha256(MASTER_TEMPLATE.read_bytes()).hexdigest().upper()
    output = tmp_path / "generated" / "employee_form.docx"

    result = service.generate_docx(
        _session(),
        employee.employee_id,
        "employee_application_form",
        output,
    )

    assert result == output.resolve()
    with ZipFile(result) as generated:
        assert generated.testzip() is None
    assert sha256(MASTER_TEMPLATE.read_bytes()).hexdigest().upper() == master_hash
    assert master_hash == APPROVED_APPLICATION_FORM_SHA256
    assert audit_events == [
        (
            7,
            "hr_document.generate_docx.employee_application_form",
            "employee",
            17,
        )
    ]


def test_generated_output_cannot_be_saved_in_attachment_storage(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    service = HrDocumentService(
        uow_factory=lambda: pytest.fail("Attachment path should be rejected first.")
    )

    with pytest.raises(HrDocumentError, match="separately from employee attachments"):
        service.generate_docx(
            _session(),
            "EMP-7",
            "employee_application_form",
            tmp_path / "VSH ERP" / "employee-documents" / "form.docx",
        )


def test_pdf_export_reuses_word_helper_and_keeps_source_docx(
    tmp_path, monkeypatch
):
    employee = _employee()
    audit_events = []
    service = HrDocumentService(
        uow_factory=lambda: _FakeUnitOfWork(employee, audit_events)
    )
    output_directory = tmp_path / "generated" / "hr_documents"
    monkeypatch.setattr(
        HrDocumentService,
        "default_output_directory",
        staticmethod(lambda: output_directory),
    )

    def fake_word_conversion(input_docx, output_pdf):
        assert input_docx.is_file()
        output_pdf.parent.mkdir(parents=True, exist_ok=True)
        output_pdf.write_bytes(b"%PDF-test")
        return output_pdf

    monkeypatch.setattr(
        service_module, "convert_docx_to_pdf", fake_word_conversion
    )
    output_pdf = tmp_path / "chosen" / "employee-form.pdf"

    result = service.generate_pdf(
        _session(),
        employee.employee_id,
        "employee_application_form",
        output_pdf,
    )

    assert result == output_pdf.resolve()
    assert result.read_bytes() == b"%PDF-test"
    source_docs = list(output_directory.glob("*.docx"))
    assert len(source_docs) == 1
    assert audit_events[-1] == (
        7,
        "hr_document.export_pdf.employee_application_form",
        "employee",
        17,
    )


def test_registry_lookup_returns_pending_status_without_master_details():
    item = HR_DOCUMENT_TYPE_BY_CODE["clearance_form"]

    assert item.status == "pending approved master"
    assert not item.enabled
    assert item.master_path is None
    assert item.field_mappings is None
