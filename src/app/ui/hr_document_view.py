from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.app.domain.security import permissions as P
from src.app.ui.support import call_service


class HrDocumentCenterView(QWidget):
    def __init__(self, services, session):
        super().__init__()
        self._service = getattr(services, "hr_documents", None)
        self._session = session
        self._document_types = {}
        self._employees = []

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("HR Document Center"))
        layout.addWidget(
            QLabel(
                "Generated HR documents are separate from employee attachments. "
                "Only approved masters can be generated."
            )
        )

        self.employee_picker = QComboBox()
        self.document_type_picker = QComboBox()
        form = QFormLayout()
        form.addRow("Employee", self.employee_picker)
        form.addRow("Document type", self.document_type_picker)
        layout.addLayout(form)

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        actions = QHBoxLayout()
        self.generate_docx_button = QPushButton("Save DOCX")
        self.generate_pdf_button = QPushButton("Save PDF")
        self.preview_button = QPushButton("Preview PDF")
        self.print_button = QPushButton("Print")
        self.refresh_button = QPushButton("Refresh")
        self.generate_docx_button.clicked.connect(self._save_docx)
        self.generate_pdf_button.clicked.connect(self._save_pdf)
        self.preview_button.clicked.connect(self._preview)
        self.print_button.clicked.connect(self._print)
        self.refresh_button.clicked.connect(self.refresh)
        for button in (
            self.generate_docx_button,
            self.generate_pdf_button,
            self.preview_button,
            self.print_button,
            self.refresh_button,
        ):
            actions.addWidget(button)
        actions.addStretch()
        layout.addLayout(actions)

        self.document_type_picker.currentIndexChanged.connect(
            self._update_controls
        )
        self.employee_picker.currentIndexChanged.connect(self._update_controls)
        self.refresh()

    def refresh(self) -> None:
        if self._service is None or self._session is None:
            self.status_label.setText("HR document service is unavailable.")
            self._update_controls()
            return

        types_ok, document_types = call_service(
            self, self._service.list_document_types, self._session
        )
        employees_ok, employees = call_service(
            self, self._service.list_employees, self._session
        )
        if not (types_ok and employees_ok):
            self._update_controls()
            return

        self._document_types = {
            document_type["code"]: document_type
            for document_type in document_types
        }
        selected_code = self.document_type_picker.currentData()
        self.document_type_picker.blockSignals(True)
        self.document_type_picker.clear()
        for document_type in document_types:
            status = (
                "Available"
                if document_type["enabled"]
                else "Pending approved master"
            )
            self.document_type_picker.addItem(
                f'{document_type["title"]} — {status}',
                document_type["code"],
            )
            index = self.document_type_picker.count() - 1
            if not document_type["enabled"]:
                item = self.document_type_picker.model().item(index)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEnabled)
                item.setToolTip(document_type["message"])
        selected_index = self.document_type_picker.findData(selected_code)
        if selected_index >= 0:
            self.document_type_picker.setCurrentIndex(selected_index)
        self.document_type_picker.blockSignals(False)

        self._employees = employees
        selected_employee = self.employee_picker.currentData()
        self.employee_picker.blockSignals(True)
        self.employee_picker.clear()
        for employee in employees:
            self.employee_picker.addItem(
                f'{employee["employee_code"]} — {employee["full_name"]}'
                + (
                    f' ({employee["department"]})'
                    if employee["department"]
                    else ""
                ),
                employee["employee_code"],
            )
        employee_index = self.employee_picker.findData(selected_employee)
        if employee_index >= 0:
            self.employee_picker.setCurrentIndex(employee_index)
        self.employee_picker.blockSignals(False)
        self._update_controls()

    def _selected_type(self) -> dict | None:
        return self._document_types.get(self.document_type_picker.currentData())

    def _update_controls(self, *_) -> None:
        document_type = self._selected_type()
        can_export = (
            self._service is not None
            and self._session is not None
            and self._session.has(P.EMPLOYEE_MANAGE)
            and self._session.has(P.EMPLOYEE_SENSITIVE_EXPORT)
            and bool(self.employee_picker.currentData())
            and document_type is not None
            and document_type["enabled"]
        )
        for button in (
            self.generate_docx_button,
            self.generate_pdf_button,
            self.preview_button,
            self.print_button,
        ):
            button.setEnabled(can_export)

        if document_type is None:
            self.status_label.setText("No document type is available.")
        elif not document_type["enabled"]:
            self.status_label.setText(document_type["message"])
        else:
            self.status_label.setText(
                "Available. Generation and export require employee.manage "
                "and employee.sensitive_export."
            )

    def _save_dialog(self, suffix: str) -> Path | None:
        employee_code = self.employee_picker.currentData()
        if not employee_code:
            return None
        document_type = self._selected_type()
        if document_type is None or not document_type["enabled"]:
            return None
        output_directory = self._service.default_output_directory()
        try:
            output_directory.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            QMessageBox.critical(
                self,
                "HR Document Center",
                f"Unable to create the default output folder: {error}",
            )
            return None
        filename = f"{employee_code}_Employee_Application_Form{suffix}"
        initial_path = output_directory / filename
        dialog = QFileDialog.getSaveFileName(
            self,
            f"Save HR document as {suffix.upper()}",
            str(initial_path),
            f"{suffix[1:].upper()} (*{suffix})",
        )
        return Path(dialog[0]) if dialog[0] else None

    def _save_docx(self) -> None:
        if self._service is None:
            return
        path = self._save_dialog(".docx")
        if path is None:
            return
        ok, output = call_service(
            self,
            self._service.generate_docx,
            self._session,
            self.employee_picker.currentData(),
            self.document_type_picker.currentData(),
            path,
        )
        if ok:
            QMessageBox.information(
                self, "HR Document Center", f"DOCX saved to:\n{output}"
            )

    def _save_pdf(self) -> None:
        if self._service is None:
            return
        path = self._save_dialog(".pdf")
        if path is None:
            return
        ok, output = call_service(
            self,
            self._service.generate_pdf,
            self._session,
            self.employee_picker.currentData(),
            self.document_type_picker.currentData(),
            path,
        )
        if ok:
            QMessageBox.information(
                self, "HR Document Center", f"PDF saved to:\n{output}"
            )

    def _preview(self) -> None:
        if self._service is None:
            return
        ok, output = call_service(
            self,
            self._service.preview_pdf,
            self._session,
            self.employee_picker.currentData(),
            self.document_type_picker.currentData(),
        )
        if not ok:
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(output))):
            QMessageBox.critical(
                self,
                "HR Document Center",
                "The generated PDF could not be opened for preview.",
            )

    def _print(self) -> None:
        if self._service is None:
            return
        ok, _ = call_service(
            self,
            self._service.print_document,
            self._session,
            self.employee_picker.currentData(),
            self.document_type_picker.currentData(),
        )
        if ok:
            QMessageBox.information(
                self,
                "HR Document Center",
                "Document sent to Microsoft Word for printing.",
            )
