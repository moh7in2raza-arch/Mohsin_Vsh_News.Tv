from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QToolButton,
    QFormLayout,
    QVBoxLayout,
    QMessageBox,
    QComboBox,
    QHBoxLayout,
)

from pathlib import Path

from datetime import date
from decimal import Decimal, InvalidOperation

from PySide6.QtCore import QDate, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDateEdit,
    QFileDialog,
)

from src.app.domain.hr.employee import Employee
from src.app.domain.security import permissions as P
from src.app.ui.report_headings import EMPLOYEES_HEADINGS
from src.app.ui.support import (
    call_service,
    create_export_menu,
    export_table,
    fill_table,
)

class EmployeesView(QWidget):
    def __init__(self, services=None, session=None):
        super().__init__()
        self._services = services
        self._session = session
        self._last_employee = None
        self._page = 1
        self._page_size = 50
        self._has_next_page = False
        self._page_employees = []

        self.setWindowTitle("Employee Management")

        layout = QVBoxLayout(self)

        title = QLabel("Employee Management")
        title.setStyleSheet(
            "font-size:18px;"
            "font-weight:bold;"
            "padding:10px;"
        )

        layout.addWidget(title)

        search_row = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search by employee, department, designation, or status")
        self.search_input.returnPressed.connect(self.search_employees)
        search_button = QPushButton("Search")
        search_button.clicked.connect(self.search_employees)
        search_row.addWidget(self.search_input, 1)
        search_row.addWidget(search_button)
        layout.addLayout(search_row)

        form = QFormLayout()

        self.employee_id = QLineEdit()
        self.full_name = QLineEdit()
        self.cnic = QLineEdit()
        self.phone = QLineEdit()
        self.email = QLineEdit()
        self.department = QComboBox()
        self.department.addItem("Select active department", None)
        self.designation = QLineEdit()
        self.joining_date = QDateEdit(QDate.currentDate())
        self.joining_date.setCalendarPopup(True)
        self.joining_date.setDisplayFormat("dd-MMM-yyyy")
        self.salary = QLineEdit()
        self.status = QComboBox()
        self.status.addItems(["Active", "Inactive", "Resigned", "Terminated"])
        if session is None or not session.has(P.EMPLOYEE_SENSITIVE_VIEW):
            self.cnic.setReadOnly(True)
            self.cnic.setPlaceholderText("Restricted")
            self.salary.setReadOnly(True)
            self.salary.setPlaceholderText("Restricted")

        form.addRow("Employee ID", self.employee_id)
        form.addRow("Full Name", self.full_name)
        form.addRow("CNIC", self.cnic)
        form.addRow("Phone", self.phone)
        form.addRow("Email", self.email)
        form.addRow("Department", self.department)
        form.addRow("Designation", self.designation)
        form.addRow("Joining Date", self.joining_date)
        form.addRow("Salary", self.salary)
        form.addRow("Status", self.status)

        layout.addLayout(form)

        self.table = QTableWidget()
        fill_table(self.table, EMPLOYEES_HEADINGS, [])
        self.table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.itemSelectionChanged.connect(self._load_selected_employee)
        export = QToolButton()
        export.setText("Export")
        export.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        export.setMenu(create_export_menu(export, self._export))
        layout.addWidget(export)
        layout.addWidget(self.table)

        pagination = QHBoxLayout()
        self.previous_page_button = QPushButton("Previous")
        self.previous_page_button.clicked.connect(self.previous_page)
        self.page_label = QLabel("Page 1")
        self.page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.next_page_button = QPushButton("Next")
        self.next_page_button.clicked.connect(self.next_page)
        pagination.addWidget(self.previous_page_button)
        pagination.addWidget(self.page_label, 1)
        pagination.addWidget(self.next_page_button)
        layout.addLayout(pagination)

        self.save_button = QPushButton("Save Employee")
        self.save_button.setEnabled(
            session is not None
            and session.has(P.EMPLOYEE_MANAGE)
            and session.has(P.EMPLOYEE_SENSITIVE_VIEW)
        )
        self.save_button.clicked.connect(self.save_employee)

        self.delete_button = QPushButton("Delete Employee")
        self.delete_button.setEnabled(
            session is not None and session.has(P.EMPLOYEE_MANAGE)
        )
        self.delete_button.clicked.connect(self.delete_employee)
        self.clear_button = QPushButton("Clear Form")
        self.clear_button.clicked.connect(self.clear_form)
        employee_actions = QHBoxLayout()
        employee_actions.addWidget(self.save_button)
        employee_actions.addWidget(self.delete_button)
        employee_actions.addWidget(self.clear_button)
        layout.addLayout(employee_actions)

        document_row = QFormLayout()
        preview_button = QPushButton("Preview Official Form")
        preview_button.clicked.connect(self.preview_official_form)
        docx_button = QPushButton("Save DOCX")
        docx_button.clicked.connect(self.save_official_docx)
        pdf_button = QPushButton("Save PDF")
        pdf_button.clicked.connect(self.save_official_pdf)
        print_button = QPushButton("Print Official Form")
        print_button.clicked.connect(self.print_official_form)
        document_row.addRow(preview_button)
        document_row.addRow(docx_button)
        document_row.addRow(pdf_button)
        document_row.addRow(print_button)
        layout.addLayout(document_row)

        attachments = QHBoxLayout()
        self.document_list = QComboBox()
        self.document_list.setPlaceholderText("Select an employee document")
        self.attach_document_button = QPushButton("Attach Document")
        self.attach_document_button.setEnabled(
            session is not None and session.has(P.EMPLOYEE_MANAGE)
        )
        self.attach_document_button.clicked.connect(self.attach_document)
        self.open_document_button = QPushButton("Open Attachment")
        self.open_document_button.setEnabled(
            session is not None and session.has(P.EMPLOYEE_DOCUMENT_VIEW)
        )
        self.open_document_button.clicked.connect(self.open_selected_document)
        attachments.addWidget(self.document_list, 1)
        attachments.addWidget(self.attach_document_button)
        attachments.addWidget(self.open_document_button)
        layout.addLayout(attachments)
    def save_employee(self):
        if (
            self._session is None
            or not self._session.has(P.EMPLOYEE_MANAGE)
            or not self._session.has(P.EMPLOYEE_SENSITIVE_VIEW)
        ):
            QMessageBox.warning(
                self,
                "Access Denied",
                "Employee management and sensitive-data permissions are required.",
            )
            return
        employee = self._employee_from_form()
        if employee is None:
            return
        if self._services is None or not hasattr(self._services, "employees"):
            QMessageBox.critical(
                self, "Employee", "Employee service is not configured."
            )
            return
        try:
            if self._services.employees.employee_exists(
                self._session, employee.employee_id
            ):
                ok, saved = call_service(
                    self,
                    self._services.employees.update_employee,
                    self._session,
                    employee,
                )
            else:
                ok, saved = call_service(
                    self,
                    self._services.employees.create_employee,
                    self._session,
                    employee,
                )
        except Exception as ex:
            QMessageBox.critical(self, "Employee", str(ex))
            return
        if ok:
            self._last_employee = saved
            QMessageBox.information(self, "Employee", "Employee saved successfully.")
            self.refresh()

    def delete_employee(self):
        if self._session is None or not self._session.has(P.EMPLOYEE_MANAGE):
            QMessageBox.warning(self, "Access Denied", "Employee management permission is required.")
            return
        if self._services is None or not hasattr(self._services, "employees"):
            QMessageBox.critical(
                self, "Employee", "Employee service is not configured."
            )
            return
        employee_id = self.employee_id.text().strip()
        if not employee_id:
            QMessageBox.warning(self, "Employee", "Select an employee to delete.")
            return
        answer = QMessageBox.question(
            self,
            "Delete Employee",
            f"Delete employee {employee_id}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        ok, _ = call_service(
            self,
            self._services.employees.delete_employee,
            self._session,
            employee_id,
        )
        if ok:
            self.clear_form()
            self.refresh()

    def clear_form(self):
        self.employee_id.clear()
        self.full_name.clear()
        self.cnic.clear()
        self.phone.clear()
        self.email.clear()
        self.department.setCurrentIndex(0)
        self.designation.clear()
        self.joining_date.setDate(QDate.currentDate())
        self.salary.clear()
        self.status.setCurrentText("Active")
        self.save_button.setText("Save Employee")
        self._last_employee = None
        self.document_list.clear()

    def _employee_from_form(self):
        joining = self.joining_date.date()
        try:
            salary = Decimal(self.salary.text().strip() or "0")
        except InvalidOperation:
            QMessageBox.warning(self, "Validation Error", "Enter a valid salary.")
            return None
        employee = Employee(
            employee_id=self.employee_id.text().strip(),
            full_name=self.full_name.text().strip(),
            cnic=self.cnic.text().strip(),
            phone=self.phone.text().strip(),
            email=self.email.text().strip(),
            department=self.department.currentData() or "",
            designation=self.designation.text().strip(),
            joining_date=date(joining.year(), joining.month(), joining.day()),
            salary=salary,
            status=self.status.currentText(),
        )
        try:
            employee.validate()
        except ValueError as ex:
            QMessageBox.warning(self, "Validation Error", str(ex))
            return None
        return employee

    def _last_saved_employee(self):
        if (
            self._session is None
            or not self._session.has(P.EMPLOYEE_MANAGE)
            or not self._session.has(P.EMPLOYEE_SENSITIVE_EXPORT)
        ):
            QMessageBox.warning(
                self,
                "Access Denied",
                "Employee management and sensitive-data export permissions are required.",
            )
            return None
        employee = getattr(self, "_last_employee", None)
        current_form = self._employee_from_form()
        if current_form is None:
            return None
        if employee is None or employee != current_form:
            QMessageBox.warning(
                self,
                "Employee",
                "Save the selected employee before generating its document.",
            )
            return None
        return employee

    def preview_official_form(self):
        employee = self._last_saved_employee()
        if employee is None:
            return
        service = self._hr_document_service()
        if service is None:
            return
        ok, pdf_path = call_service(
            self,
            service.preview_pdf,
            self._session,
            employee.employee_id,
            "employee_application_form",
        )
        if ok and not QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(pdf_path))
        ):
            QMessageBox.critical(
                self,
                "Official Employee Form",
                "The generated PDF could not be opened for preview.",
            )

    def save_official_docx(self):
        employee = self._last_saved_employee()
        if employee is None:
            return
        service = self._hr_document_service()
        if service is None:
            return
        initial_path = self._hr_document_default_path(
            service, employee.employee_id, ".docx"
        )
        if initial_path is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Employee Application Form",
            str(initial_path),
            "Word Document (*.docx)",
        )
        if not path:
            return
        ok, output = call_service(
            self,
            service.generate_docx,
            self._session,
            employee.employee_id,
            "employee_application_form",
            Path(path),
        )
        if ok:
            QMessageBox.information(
                self, "Saved", f"Employee application form saved to:\n{output}"
            )

    def save_official_pdf(self):
        employee = self._last_saved_employee()
        if employee is None:
            return
        service = self._hr_document_service()
        if service is None:
            return
        initial_path = self._hr_document_default_path(
            service, employee.employee_id, ".pdf"
        )
        if initial_path is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Employee Application Form PDF",
            str(initial_path),
            "PDF (*.pdf)",
        )
        if not path:
            return
        ok, output = call_service(
            self,
            service.generate_pdf,
            self._session,
            employee.employee_id,
            "employee_application_form",
            Path(path),
        )
        if ok:
            QMessageBox.information(
                self, "Saved", f"Employee application form PDF saved to:\n{output}"
            )

    def print_official_form(self):
        employee = self._last_saved_employee()
        if employee is None:
            return
        service = self._hr_document_service()
        if service is None:
            return
        ok, _ = call_service(
            self,
            service.print_document,
            self._session,
            employee.employee_id,
            "employee_application_form",
        )
        if ok:
            QMessageBox.information(
                self,
                "Official Employee Form",
                "Document sent to Microsoft Word for printing.",
            )

    def _hr_document_service(self):
        service = getattr(self._services, "hr_documents", None)
        if service is None:
            QMessageBox.critical(
                self,
                "HR Document Center",
                "HR document service is not configured.",
            )
        return service

    def _hr_document_default_path(self, service, employee_code, suffix):
        output_directory = service.default_output_directory()
        try:
            output_directory.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            QMessageBox.critical(
                self,
                "Official Employee Form",
                f"Unable to create the default output folder: {error}",
            )
            return None
        return (
            output_directory
            / f"{employee_code}_Employee_Application_Form{suffix}"
        )

    def refresh(self):
        if self._services is None or not hasattr(self._services, "employees"):
            fill_table(self.table, EMPLOYEES_HEADINGS, [])
            return
        selected_employee_id = self.employee_id.text().strip()
        department_loader = getattr(
            self._services.employees, "list_active_departments", None
        )
        if callable(department_loader):
            ok, departments = call_service(
                self, department_loader, self._session
            )
            if ok:
                selected_department = self.department.currentData()
                self.department.clear()
                self.department.addItem("Select active department", None)
                for department in departments:
                    self.department.addItem(department, department)
                selected_index = self.department.findData(selected_department)
                self.department.setCurrentIndex(max(selected_index, 0))
        ok, employees = call_service(
            self,
            self._services.employees.list_employees,
            self._session,
            query=self.search_input.text(),
            page=self._page,
            page_size=self._page_size,
        )
        if not ok:
            return
        self._has_next_page = len(employees) > self._page_size
        self._page_employees = employees[:self._page_size]
        self.page_label.setText(f"Page {self._page}")
        self.previous_page_button.setEnabled(self._page > 1)
        self.next_page_button.setEnabled(self._has_next_page)
        rows = [
            (
                self._employee_value(employee, "employee_code", "employee_id"),
                self._employee_value(employee, "full_name"),
                self._employee_value(employee, "department"),
                self._employee_value(employee, "designation"),
                self._employee_value(employee, "cnic"),
                self._employee_value(employee, "phone"),
                self._employee_value(employee, "joining_date"),
                self._employee_value(employee, "salary"),
                self._employee_value(employee, "status"),
            )
            for employee in self._page_employees
        ]
        fill_table(self.table, EMPLOYEES_HEADINGS, rows, right_cols=(7,))
        if selected_employee_id:
            found = False
            for row, employee in enumerate(self._page_employees):
                if self._employee_value(
                    employee, "employee_code", "employee_id"
                ) == selected_employee_id:
                    self.table.selectRow(row)
                    found = True
                    break
            if not found:
                self.clear_form()

    def search_employees(self):
        self._page = 1
        self.refresh()

    def previous_page(self):
        if self._page > 1:
            self._page -= 1
            self.refresh()

    def next_page(self):
        if self._has_next_page:
            self._page += 1
            self.refresh()

    def _load_selected_employee(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self._page_employees):
            return
        employee = self._page_employees[row]
        self.employee_id.setText(
            str(self._employee_value(employee, "employee_code", "employee_id"))
        )
        self.full_name.setText(str(self._employee_value(employee, "full_name")))
        self.cnic.setText(str(self._employee_value(employee, "cnic")))
        self.phone.setText(str(self._employee_value(employee, "phone")))
        self.email.setText(str(self._employee_value(employee, "email")))
        department = self._employee_value(employee, "department")
        self.department.setCurrentIndex(
            max(self.department.findData(department), 0)
        )
        self.designation.setText(str(self._employee_value(employee, "designation")))
        joining = self._employee_value(employee, "joining_date")
        if isinstance(joining, date):
            self.joining_date.setDate(QDate(joining.year, joining.month, joining.day))
        salary = self._employee_value(employee, "salary")
        self.salary.setText(str(salary))
        self.status.setCurrentText(str(self._employee_value(employee, "status")))
        self.save_button.setText("Update Employee")
        self._last_employee = None
        if (
            self._session is not None
            and self._session.has(P.EMPLOYEE_SENSITIVE_VIEW)
            and isinstance(salary, Decimal)
            and isinstance(joining, date)
        ):
            self._last_employee = Employee(
                employee_id=self.employee_id.text(),
                full_name=self.full_name.text(),
                cnic=self.cnic.text(),
                phone=self.phone.text(),
                email=self.email.text(),
                department=self.department.currentData() or "",
                designation=self.designation.text(),
                joining_date=joining,
                salary=salary,
                status=self.status.currentText(),
            )
        self._load_employee_documents()

    def _load_employee_documents(self):
        self.document_list.clear()
        if (
            self._session is None
            or not self._session.has(P.EMPLOYEE_DOCUMENT_VIEW)
            or self.employee_id.text().strip() == ""
        ):
            return
        ok, documents = call_service(
            self,
            self._services.employees.list_employee_documents,
            self._session,
            self.employee_id.text().strip(),
        )
        if not ok:
            return
        for document in documents:
            self.document_list.addItem(
                document["original_filename"], document["id"]
            )

    def attach_document(self):
        if self._session is None or not self._session.has(P.EMPLOYEE_MANAGE):
            QMessageBox.warning(self, "Access Denied", "Employee management permission is required.")
            return
        if self._services is None or not hasattr(self._services, "employees"):
            QMessageBox.critical(
                self, "Employee", "Employee service is not configured."
            )
            return
        employee_id = self.employee_id.text().strip()
        if not employee_id:
            QMessageBox.warning(self, "Employee", "Select an employee first.")
            return
        source_path, _ = QFileDialog.getOpenFileName(
            self,
            "Attach Employee Document",
            "",
            "Supported documents (*.pdf *.docx *.jpg *.jpeg *.png)",
        )
        if not source_path:
            return
        ok, _ = call_service(
            self,
            self._services.employees.attach_document,
            self._session,
            employee_id,
            source_path,
        )
        if ok:
            self._load_employee_documents()
            QMessageBox.information(self, "Employee", "Document attached successfully.")

    def open_selected_document(self):
        document_id = self.document_list.currentData()
        if document_id is None:
            QMessageBox.warning(self, "Employee", "Select an attachment first.")
            return
        if self._services is None or not hasattr(self._services, "employees"):
            QMessageBox.critical(
                self, "Employee", "Employee service is not configured."
            )
            return
        ok, path = call_service(
            self,
            self._services.employees.employee_document_path,
            self._session,
            document_id,
        )
        if ok and not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            QMessageBox.warning(
                self, "Employee", "No application is available to open this document."
            )

    @staticmethod
    def _employee_value(employee, key, fallback=None):
        if isinstance(employee, dict):
            return employee.get(key, employee.get(fallback, "") if fallback else "")
        return getattr(employee, key, getattr(employee, fallback, "") if fallback else "")

    def _export(self, file_format: str) -> None:
        if self._services is None or not hasattr(self._services, "employees"):
            QMessageBox.critical(
                self, "Employee", "Employee service is not configured."
            )
            return
        ok, employees = call_service(
            self,
            self._services.employees.list_employees,
            self._session,
            for_export=True,
            query=self.search_input.text(),
        )
        if not ok:
            return
        rows = [
            (
                self._employee_value(employee, "employee_code", "employee_id"),
                self._employee_value(employee, "full_name"),
                self._employee_value(employee, "department"),
                self._employee_value(employee, "designation"),
                self._employee_value(employee, "cnic"),
                self._employee_value(employee, "phone"),
                self._employee_value(employee, "joining_date"),
                self._employee_value(employee, "salary"),
                self._employee_value(employee, "status"),
            )
            for employee in employees
        ]
        export_table(self, "Employees", EMPLOYEES_HEADINGS, rows, file_format)
    