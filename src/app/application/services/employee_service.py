from __future__ import annotations

import os
import uuid
import zipfile
from pathlib import Path

from src.app.application.services.permission_service import PermissionService
from src.app.application.session import Session
from src.app.domain.hr.employee import Employee
from src.app.domain.security import permissions as P
from src.app.infrastructure.database.unit_of_work import UnitOfWork

MASKED_CNIC = "*****-*******-*"
MASKED_SALARY = "***"
MAX_DOCUMENT_SIZE = 10 * 1024 * 1024
DOCUMENT_TYPES = {
    ".docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", b"PK\x03\x04"),
    ".jpg": ("image/jpeg", b"\xff\xd8\xff"),
    ".jpeg": ("image/jpeg", b"\xff\xd8\xff"),
    ".pdf": ("application/pdf", b"%PDF-"),
    ".png": ("image/png", b"\x89PNG\r\n\x1a\n"),
}


class EmployeeDocumentError(ValueError):
    pass


class EmployeeError(ValueError):
    pass


def employee_document_storage_root(document_root: Path | None = None) -> Path:
    if document_root is not None:
        return Path(document_root)
    local_app_data = os.environ.get("LOCALAPPDATA")
    base = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
    return base / "VSH ERP" / "employee-documents"


class EmployeeService:
    def __init__(self, uow_factory=UnitOfWork, document_root: Path | None = None):
        self._uow_factory = uow_factory
        self._document_root = document_root

    def create_employee(self, session: Session, employee: Employee) -> Employee:
        PermissionService.require(session.permissions, P.EMPLOYEE_MANAGE)
        PermissionService.require(session.permissions, P.EMPLOYEE_SENSITIVE_VIEW)
        try:
            employee.validate()
            with self._uow_factory() as uow:
                employee_id = uow.employees.add(employee)
                uow.audit.record(
                    session.user_id, "employee.create", "employee", employee_id
                )
        except ValueError as error:
            raise EmployeeError(str(error)) from error
        return employee

    def update_employee(self, session: Session, employee: Employee) -> Employee:
        PermissionService.require(session.permissions, P.EMPLOYEE_MANAGE)
        PermissionService.require(session.permissions, P.EMPLOYEE_SENSITIVE_VIEW)
        try:
            employee.validate()
            with self._uow_factory() as uow:
                uow.employees.update(employee)
                uow.audit.record(
                    session.user_id, "employee.update", "employee", employee.employee_id
                )
        except ValueError as error:
            raise EmployeeError(str(error)) from error
        return employee

    def delete_employee(self, session: Session, employee_id: str) -> None:
        PermissionService.require(session.permissions, P.EMPLOYEE_MANAGE)
        with self._uow_factory() as uow:
            if uow.employees.list_documents(employee_id):
                raise EmployeeError(
                    "Remove employee documents before deleting this employee."
                )
            try:
                uow.employees.delete(employee_id)
            except ValueError as error:
                raise EmployeeError(str(error)) from error
            uow.audit.record(
                session.user_id, "employee.delete", "employee", employee_id
            )

    def get_employee(self, session: Session, employee_id: str) -> Employee | None:
        PermissionService.require(session.permissions, P.EMPLOYEE_VIEW)
        PermissionService.require(session.permissions, P.EMPLOYEE_SENSITIVE_VIEW)
        with self._uow_factory() as uow:
            return uow.employees.get(employee_id)

    def list_employees(
        self,
        session: Session,
        for_export: bool = False,
        query: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> list[dict]:
        PermissionService.require(session.permissions, P.EMPLOYEE_VIEW)
        if page < 1:
            raise ValueError("Page must be greater than zero.")
        if not 1 <= page_size <= 100:
            raise ValueError("Page size must be between 1 and 100.")
        show_sensitive = session.has(P.EMPLOYEE_SENSITIVE_VIEW) and (
            not for_export or session.has(P.EMPLOYEE_SENSITIVE_EXPORT)
        )
        normalized_query = (query or "").strip() or None
        limit = None if for_export else page_size + 1
        offset = 0 if for_export else (page - 1) * page_size
        with self._uow_factory() as uow:
            employees = uow.employees.list_all(
                query=normalized_query, limit=limit, offset=offset
            )
        if show_sensitive:
            return employees
        return [
            {
                **employee,
                "cnic": MASKED_CNIC,
                "salary": MASKED_SALARY,
            }
            for employee in employees
        ]

    def list_active_departments(self, session: Session) -> list[str]:
        PermissionService.require(session.permissions, P.EMPLOYEE_VIEW)
        with self._uow_factory() as uow:
            return uow.employees.list_active_departments()

    def employee_exists(self, session: Session, employee_id: str) -> bool:
        PermissionService.require(session.permissions, P.EMPLOYEE_MANAGE)
        with self._uow_factory() as uow:
            return uow.employees.database_id(employee_id) is not None

    def attach_document(
        self, session: Session, employee_code: str, source_path: str | Path
    ) -> int:
        PermissionService.require(session.permissions, P.EMPLOYEE_MANAGE)
        source = Path(source_path)
        if not source.is_file():
            raise EmployeeDocumentError("Select an existing document file.")
        extension = source.suffix.lower()
        document_type = DOCUMENT_TYPES.get(extension)
        if document_type is None:
            raise EmployeeDocumentError(
                "Only PDF, DOCX, JPG, JPEG, and PNG documents are allowed."
            )
        size = source.stat().st_size
        if not 0 < size <= MAX_DOCUMENT_SIZE:
            raise EmployeeDocumentError("Document size must be between 1 byte and 10 MiB.")
        mime_type, signature = document_type
        with source.open("rb") as source_file:
            prefix = source_file.read(len(signature))
        if not prefix.startswith(signature):
            raise EmployeeDocumentError(
                "The file content does not match its supported document type."
            )
        if extension == ".docx":
            try:
                with zipfile.ZipFile(source) as document:
                    names = set(document.namelist())
            except zipfile.BadZipFile as error:
                raise EmployeeDocumentError("The DOCX file is not a valid document.") from error
            if not {"[Content_Types].xml", "word/document.xml"}.issubset(names):
                raise EmployeeDocumentError("The DOCX file is not a valid document.")

        root = self._storage_root()
        root.mkdir(parents=True, exist_ok=True)
        target = root / f"{uuid.uuid4().hex}{extension}"
        try:
            with self._uow_factory() as uow:
                if uow.employees.database_id(employee_code) is None:
                    raise EmployeeDocumentError("Employee not found.")
                copied_size = self._copy_document(source, target)
                document_id = uow.employees.add_document(
                    employee_code=employee_code,
                    original_filename=source.name,
                    stored_path=str(target.resolve()),
                    mime_type=mime_type,
                    size_bytes=copied_size,
                    uploaded_by=session.user_id,
                )
                uow.audit.record(
                    session.user_id,
                    "employee.document.attach",
                    "employee_document",
                    document_id,
                )
        except Exception:
            try:
                target.unlink(missing_ok=True)
            except OSError as cleanup_error:
                raise EmployeeDocumentError(
                    "Document upload failed and its temporary file could not be removed."
                ) from cleanup_error
            raise
        return document_id

    def list_employee_documents(
        self, session: Session, employee_code: str
    ) -> list[dict]:
        PermissionService.require(session.permissions, P.EMPLOYEE_DOCUMENT_VIEW)
        with self._uow_factory() as uow:
            return uow.employees.list_documents(employee_code)

    def employee_document_path(self, session: Session, document_id: int) -> Path:
        PermissionService.require(session.permissions, P.EMPLOYEE_DOCUMENT_VIEW)
        with self._uow_factory() as uow:
            document = uow.employees.get_document(document_id)
        if document is None:
            raise EmployeeDocumentError("Employee document not found.")
        root = self._storage_root().resolve()
        try:
            path = Path(document["stored_path"]).resolve(strict=True)
        except OSError as error:
            raise EmployeeDocumentError("The stored employee document is unavailable.") from error
        if not path.is_relative_to(root) or not path.is_file():
            raise EmployeeDocumentError("The stored employee document path is invalid.")
        return path

    def _storage_root(self) -> Path:
        return employee_document_storage_root(self._document_root)

    @staticmethod
    def _copy_document(source: Path, target: Path) -> int:
        copied_size = 0
        try:
            with source.open("rb") as source_file, target.open("xb") as target_file:
                while chunk := source_file.read(64 * 1024):
                    copied_size += len(chunk)
                    if copied_size > MAX_DOCUMENT_SIZE:
                        raise EmployeeDocumentError(
                            "Document size must not exceed 10 MiB."
                        )
                    target_file.write(chunk)
        except Exception:
            target.unlink(missing_ok=True)
            raise
        if copied_size == 0:
            target.unlink(missing_ok=True)
            raise EmployeeDocumentError("Empty documents cannot be attached.")
        return copied_size
    