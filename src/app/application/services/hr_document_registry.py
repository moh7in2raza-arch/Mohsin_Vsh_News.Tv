from dataclasses import dataclass
from pathlib import Path

from src.app.application.services.word_document_service import (
    CNIC,
    JOINING_DATE_PERSONAL,
    MASTER_TEMPLATE,
    PERSONAL_NAME,
    PHONE,
    POSITION_DEPARTMENT,
    POSITION_DESIGNATION,
    POSITION_EMPLOYEE_ID,
    POSITION_JOINING_DATE,
    POSITION_SALARY,
    SIGNATURE_CELLS,
)

APPROVED_APPLICATION_FORM_SHA256 = (
    "34BBF0CE77B45982230795198800BDE49DE4371937A92727874CF5A9C906FE27"
)


@dataclass(frozen=True)
class HrDocumentFieldMapping:
    employee_field: str
    table_cell: tuple[int, int, int]


@dataclass(frozen=True)
class HrDocumentType:
    code: str
    title: str
    status: str
    master_path: Path | None
    master_sha256: str | None
    field_mappings: tuple[HrDocumentFieldMapping, ...] | None
    required_fields: tuple[str, ...] | None
    signature_cells: tuple[tuple[int, int, int], ...] | None

    @property
    def enabled(self) -> bool:
        return self.status == "available"


HR_DOCUMENT_TYPES = (
    HrDocumentType(
        code="employee_application_form",
        title="Employee Application Form",
        status="available",
        master_path=MASTER_TEMPLATE,
        master_sha256=APPROVED_APPLICATION_FORM_SHA256,
        field_mappings=(
            HrDocumentFieldMapping("full_name", PERSONAL_NAME),
            HrDocumentFieldMapping("cnic", CNIC),
            HrDocumentFieldMapping("joining_date", JOINING_DATE_PERSONAL),
            HrDocumentFieldMapping("phone", PHONE),
            HrDocumentFieldMapping("designation", POSITION_DESIGNATION),
            HrDocumentFieldMapping("department", POSITION_DEPARTMENT),
            HrDocumentFieldMapping("joining_date", POSITION_JOINING_DATE),
            HrDocumentFieldMapping("salary", POSITION_SALARY),
            HrDocumentFieldMapping("employee_id", POSITION_EMPLOYEE_ID),
        ),
        required_fields=None,
        signature_cells=SIGNATURE_CELLS,
    ),
    HrDocumentType(
        "appointment_letter", "Appointment Letter", "pending approved master",
        None, None, None, None, None,
    ),
    HrDocumentType(
        "offer_letter", "Offer Letter", "pending approved master",
        None, None, None, None, None,
    ),
    HrDocumentType(
        "employment_contract", "Employment Contract", "pending approved master",
        None, None, None, None, None,
    ),
    HrDocumentType(
        "salary_certificate", "Salary Certificate", "pending approved master",
        None, None, None, None, None,
    ),
    HrDocumentType(
        "experience_certificate", "Experience Certificate",
        "pending approved master", None, None, None, None, None,
    ),
    HrDocumentType(
        "noc_certificate", "NOC Certificate", "pending approved master",
        None, None, None, None, None,
    ),
    HrDocumentType(
        "leave_approval_letter", "Leave Approval Letter",
        "pending approved master", None, None, None, None, None,
    ),
    HrDocumentType(
        "promotion_letter", "Promotion Letter", "pending approved master",
        None, None, None, None, None,
    ),
    HrDocumentType(
        "increment_letter", "Increment Letter", "pending approved master",
        None, None, None, None, None,
    ),
    HrDocumentType(
        "transfer_letter", "Transfer Letter", "pending approved master",
        None, None, None, None, None,
    ),
    HrDocumentType(
        "warning_letter", "Warning Letter", "pending approved master",
        None, None, None, None, None,
    ),
    HrDocumentType(
        "show_cause_notice", "Show Cause Notice", "pending approved master",
        None, None, None, None, None,
    ),
    HrDocumentType(
        "termination_letter", "Termination Letter", "pending approved master",
        None, None, None, None, None,
    ),
    HrDocumentType(
        "resignation_acceptance_letter", "Resignation Acceptance Letter",
        "pending approved master", None, None, None, None, None,
    ),
    HrDocumentType(
        "relieving_letter", "Relieving Letter", "pending approved master",
        None, None, None, None, None,
    ),
    HrDocumentType(
        "clearance_form", "Clearance Form", "pending approved master",
        None, None, None, None, None,
    ),
)

HR_DOCUMENT_TYPE_BY_CODE = {
    document_type.code: document_type
    for document_type in HR_DOCUMENT_TYPES
}
