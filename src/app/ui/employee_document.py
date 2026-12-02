from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices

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
    EmployeeDocumentError,
    employee_mapping,
    generate_pdf,
    populate_employee_docx,
    print_employee_docx,
    _W_NS as W_NS,
    _XML_NS as XML_NS,
)

__all__ = (
    "CNIC",
    "EmployeeDocumentError",
    "JOINING_DATE_PERSONAL",
    "MASTER_TEMPLATE",
    "PERSONAL_NAME",
    "PHONE",
    "POSITION_DEPARTMENT",
    "POSITION_DESIGNATION",
    "POSITION_EMPLOYEE_ID",
    "POSITION_JOINING_DATE",
    "POSITION_SALARY",
    "SIGNATURE_CELLS",
    "W_NS",
    "XML_NS",
    "employee_mapping",
    "generate_pdf",
    "populate_employee_docx",
    "preview_employee_pdf",
    "print_employee_docx",
)


def preview_employee_pdf(employee, directory: Path) -> Path:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    employee_id = (
        str(getattr(employee, "employee_id", "employee")).strip() or "employee"
    )
    docx_path = directory / f"{employee_id}_Employee_Application_Form.docx"
    pdf_path = directory / f"{employee_id}_Employee_Application_Form.pdf"
    populate_employee_docx(employee, docx_path)
    generate_pdf(docx_path, pdf_path)
    if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(pdf_path))):
        raise EmployeeDocumentError(
            "The generated PDF could not be opened for preview"
        )
    return pdf_path
