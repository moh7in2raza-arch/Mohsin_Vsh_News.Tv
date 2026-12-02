import hashlib
import uuid
from pathlib import Path

from src.app.application.services.permission_service import PermissionService
from src.app.application.session import Session
from src.app.application.services.word_document_service import (
    EmployeeDocumentError,
    generate_pdf as convert_docx_to_pdf,
    populate_employee_docx,
    print_employee_docx,
)
from src.app.application.services.employee_service import (
    employee_document_storage_root,
)
from src.app.domain.security import permissions as P
from src.app.infrastructure.database.unit_of_work import UnitOfWork

from src.app.application.services.hr_document_registry import (
    HR_DOCUMENT_TYPE_BY_CODE,
    HR_DOCUMENT_TYPES,
)


class HrDocumentError(ValueError):
    pass


class HrDocumentService:
    def __init__(self, uow_factory=UnitOfWork):
        self._uow_factory = uow_factory

    def list_document_types(self, session: Session) -> list[dict]:
        PermissionService.require(session.permissions, P.EMPLOYEE_VIEW)
        return [
            {
                "code": document_type.code,
                "title": document_type.title,
                "status": document_type.status,
                "enabled": document_type.enabled,
                "message": (
                    ""
                    if document_type.enabled
                    else "Pending approved master; generation is disabled."
                ),
            }
            for document_type in HR_DOCUMENT_TYPES
        ]

    def list_employees(self, session: Session) -> list[dict]:
        PermissionService.require(session.permissions, P.EMPLOYEE_VIEW)
        with self._uow_factory() as uow:
            return uow.employees.list_document_candidates()

    def generate_docx(
        self,
        session: Session,
        employee_code: str,
        document_code: str,
        destination: str | Path,
    ) -> Path:
        self._require_export_permissions(session)
        employee_code = self._employee_code(employee_code)
        document_type = self._registered_type(document_code)
        output_path = self._destination(
            destination,
            ".docx",
            document_type.master_path,
        )
        return self._generate_source_docx(
            session, employee_code, document_type, output_path
        )

    def generate_pdf(
        self,
        session: Session,
        employee_code: str,
        document_code: str,
        destination: str | Path,
    ) -> Path:
        self._require_export_permissions(session)
        employee_code = self._employee_code(employee_code)
        document_type = self._registered_type(document_code)
        pdf_path = self._destination(
            destination,
            ".pdf",
            document_type.master_path,
        )
        docx_path = self._generate_source_docx(
            session,
            employee_code,
            document_type,
            self._unique_destination(employee_code, document_type, ".docx"),
        )
        temporary_pdf = pdf_path.with_name(
            f".{pdf_path.stem}.{uuid.uuid4().hex}.tmp.pdf"
        )
        created_output = False
        try:
            convert_docx_to_pdf(docx_path, temporary_pdf)
            temporary_pdf.rename(pdf_path)
            created_output = True
            self._record_export(
                session,
                employee_code,
                f"hr_document.export_pdf.{document_type.code}",
            )
        except EmployeeDocumentError as error:
            temporary_pdf.unlink(missing_ok=True)
            if created_output:
                pdf_path.unlink(missing_ok=True)
            raise HrDocumentError(str(error)) from error
        except OSError as error:
            temporary_pdf.unlink(missing_ok=True)
            if created_output:
                pdf_path.unlink(missing_ok=True)
            raise HrDocumentError(f"PDF output failed: {error}") from error
        except Exception:
            temporary_pdf.unlink(missing_ok=True)
            if created_output:
                pdf_path.unlink(missing_ok=True)
            raise
        return pdf_path

    def preview_pdf(
        self,
        session: Session,
        employee_code: str,
        document_code: str,
    ) -> Path:
        self._require_export_permissions(session)
        employee_code = self._employee_code(employee_code)
        document_type = self._registered_type(document_code)
        pdf_path = self._unique_destination(
            employee_code, document_type, ".pdf"
        )
        output_path = self.generate_pdf(
            session, employee_code, document_code, pdf_path
        )
        self._record_export(
            session,
            employee_code,
            f"hr_document.preview.{document_type.code}",
        )
        return output_path

    def print_document(
        self,
        session: Session,
        employee_code: str,
        document_code: str,
    ) -> None:
        self._require_export_permissions(session)
        employee_code = self._employee_code(employee_code)
        document_type = self._registered_type(document_code)
        docx_path = self._generate_source_docx(
            session,
            employee_code,
            document_type,
            self._unique_destination(employee_code, document_type, ".docx"),
        )
        try:
            print_employee_docx(docx_path)
        except EmployeeDocumentError as error:
            raise HrDocumentError(str(error)) from error
        except OSError as error:
            raise HrDocumentError(f"Unable to print the document: {error}") from error
        self._record_export(
            session,
            employee_code,
            f"hr_document.print.{document_type.code}",
        )

    def _generate_source_docx(
        self,
        session: Session,
        employee_code: str,
        document_type,
        output_path: Path,
    ) -> Path:
        self._require_export_permissions(session)
        employee_code = self._employee_code(employee_code)
        master_path = self._verify_master(document_type)
        temporary_path = output_path.with_name(
            f".{output_path.stem}.{uuid.uuid4().hex}.tmp.docx"
        )
        created_output = False
        if output_path.exists():
            raise HrDocumentError("The selected output file already exists.")
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with self._uow_factory() as uow:
                employee = uow.employees.get(employee_code)
                employee_id = uow.employees.database_id(employee_code)
                if employee is None or employee_id is None:
                    raise HrDocumentError("Employee not found.")
                populate_employee_docx(employee, temporary_path)
                if master_path.resolve() == output_path.resolve():
                    raise HrDocumentError(
                        "Generated documents cannot replace the approved master."
                    )
                temporary_path.rename(output_path)
                created_output = True
                uow.audit.record(
                    session.user_id,
                    f"hr_document.generate_docx.{document_type.code}",
                    "employee",
                    employee_id,
                )
        except OSError as error:
            temporary_path.unlink(missing_ok=True)
            if created_output:
                output_path.unlink(missing_ok=True)
            raise HrDocumentError(f"DOCX output failed: {error}") from error
        except Exception:
            temporary_path.unlink(missing_ok=True)
            if created_output:
                output_path.unlink(missing_ok=True)
            raise
        return output_path

    def _verify_master(self, document_type) -> Path:
        master_path = document_type.master_path
        expected_hash = document_type.master_sha256
        if master_path is None or expected_hash is None:
            raise HrDocumentError(
                f"{document_type.title} is pending an approved master."
            )
        if not master_path.is_file():
            raise HrDocumentError(
                f"Approved master not found: {master_path}"
            )
        try:
            actual_hash = hashlib.sha256(master_path.read_bytes()).hexdigest().upper()
        except OSError as error:
            raise HrDocumentError(
                f"Unable to read approved master: {error}"
            ) from error
        if actual_hash != expected_hash.upper():
            raise HrDocumentError(
                "The approved master changed; review its mapping before generating."
            )
        return master_path

    def _record_export(
        self, session: Session, employee_code: str, action: str
    ) -> None:
        with self._uow_factory() as uow:
            employee_id = uow.employees.database_id(employee_code)
            if employee_id is None:
                raise HrDocumentError("Employee not found.")
            uow.audit.record(session.user_id, action, "employee", employee_id)

    @staticmethod
    def _registered_type(document_code: str):
        if not isinstance(document_code, str):
            raise HrDocumentError("Choose a registered HR document type.")
        document_type = HR_DOCUMENT_TYPE_BY_CODE.get(document_code)
        if document_type is None:
            raise HrDocumentError("Choose a registered HR document type.")
        if not document_type.enabled:
            raise HrDocumentError(
                f"{document_type.title} is pending an approved master and cannot "
                "be generated."
            )
        return document_type

    @staticmethod
    def _require_export_permissions(session: Session) -> None:
        PermissionService.require(session.permissions, P.EMPLOYEE_MANAGE)
        PermissionService.require(
            session.permissions, P.EMPLOYEE_SENSITIVE_EXPORT
        )

    @staticmethod
    def _employee_code(employee_code: str) -> str:
        if not isinstance(employee_code, str) or not employee_code.strip():
            raise HrDocumentError("Choose an employee.")
        return employee_code.strip()

    @staticmethod
    def _destination(
        destination: str | Path,
        suffix: str,
        master_path: Path | None,
    ) -> Path:
        if not isinstance(destination, (str, Path)) or not str(destination).strip():
            raise HrDocumentError("Choose an output file path.")
        try:
            output_path = Path(destination).expanduser().resolve()
        except OSError as error:
            raise HrDocumentError(f"Invalid output path: {error}") from error
        if output_path.suffix.casefold() != suffix:
            raise HrDocumentError(f"Output file must use the {suffix} extension.")
        if master_path is not None and output_path == master_path.resolve():
            raise HrDocumentError(
                "Generated documents cannot replace the approved master."
            )
        attachment_root = employee_document_storage_root().resolve()
        if output_path.is_relative_to(attachment_root):
            raise HrDocumentError(
                "Generated HR documents must be saved separately from employee attachments."
            )
        if output_path.exists():
            raise HrDocumentError("The selected output file already exists.")
        return output_path

    @classmethod
    def _unique_destination(cls, employee_code, document_type, suffix) -> Path:
        employee_code = cls._employee_code(employee_code)
        root = cls.default_output_directory()
        safe_employee_code = "".join(
            character
            for character in employee_code
            if character.isalnum() or character in "-_"
        )
        return root / (
            f"{safe_employee_code}_{document_type.code}_{uuid.uuid4().hex}{suffix}"
        )

    @staticmethod
    def default_output_directory() -> Path:
        return Path.cwd() / "generated" / "hr_documents"
