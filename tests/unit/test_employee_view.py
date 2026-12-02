import os
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QMessageBox

from src.app.application.session import Session
from src.app.domain.security import permissions as P
from src.app.ui.employees_view import EmployeesView


class _EmployeeService:
    def __init__(self):
        self.calls = []
        self.deleted = []
        self.departments = ["Accounts", "Human Resources"]
        self.rows = [
            {
                "employee_code": "EMP-1",
                "full_name": "First Employee",
                "department": "Accounts",
                "designation": "Clerk",
                "cnic": "12345-1234567-1",
                "phone": "03001234567",
                "email": "first@example.test",
                "joining_date": date(2025, 1, 1),
                "salary": Decimal("50000.00"),
                "status": "Active",
            },
            {
                "employee_code": "EMP-2",
                "full_name": "Second Employee",
                "department": "Human Resources",
                "designation": "Officer",
                "cnic": "12345-1234567-2",
                "phone": "03001234568",
                "email": "second@example.test",
                "joining_date": date(2025, 2, 1),
                "salary": Decimal("60000.00"),
                "status": "Inactive",
            },
            {
                "employee_code": "EMP-3",
                "full_name": "Third Employee",
                "department": "Accounts",
                "designation": "Officer",
                "cnic": "12345-1234567-3",
                "phone": "03001234569",
                "email": "third@example.test",
                "joining_date": date(2025, 3, 1),
                "salary": Decimal("70000.00"),
                "status": "Resigned",
            },
        ]

    def list_active_departments(self, session):
        return self.departments

    def delete_employee(self, session, employee_code):
        self.deleted.append(employee_code)

    def list_employees(self, session, for_export=False, query=None, page=1, page_size=50):
        self.calls.append((query, page, page_size, for_export))
        if for_export:
            return self.rows
        start = (page - 1) * page_size
        return self.rows[start:start + page_size + 1]


def test_employee_view_binds_departments_search_and_row_edit_with_pagination():
    app = QApplication.instance() or QApplication([])
    service = _EmployeeService()
    session = Session(
        1,
        "admin",
        frozenset({
            P.EMPLOYEE_VIEW,
            P.EMPLOYEE_MANAGE,
            P.EMPLOYEE_SENSITIVE_VIEW,
            P.EMPLOYEE_SENSITIVE_EXPORT,
        }),
    )
    view = EmployeesView(SimpleNamespace(employees=service), session)
    view._page_size = 2

    try:
        view.refresh()
        assert view.department.itemText(1) == "Accounts"
        assert view.department.itemData(1) == "Accounts"
        assert view.table.rowCount() == 2
        assert view.next_page_button.isEnabled()

        view.table.selectRow(0)
        assert view.employee_id.text() == "EMP-1"
        assert view.full_name.text() == "First Employee"
        assert view.save_button.text() == "Update Employee"

        view.search_input.setText("Accounts")
        view.search_employees()
        assert service.calls[-1][0] == "Accounts"
        assert service.calls[-1][1] == 1

        view.next_page()
        assert service.calls[-1][1] == 2
        assert view.page_label.text() == "Page 2"
    finally:
        view.close()
        view.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


def test_employee_delete_requires_confirmation(monkeypatch):
    app = QApplication.instance() or QApplication([])
    service = _EmployeeService()
    session = Session(1, "admin", frozenset({P.EMPLOYEE_MANAGE}))
    view = EmployeesView(SimpleNamespace(employees=service), session)
    view.employee_id.setText("EMP-1")

    try:
        monkeypatch.setattr(
            QMessageBox,
            "question",
            lambda *args, **kwargs: QMessageBox.StandardButton.No,
        )
        view.delete_employee()
        assert service.deleted == []

        monkeypatch.setattr(
            QMessageBox,
            "question",
            lambda *args, **kwargs: QMessageBox.StandardButton.Yes,
        )
        view.delete_employee()
        assert service.deleted == ["EMP-1"]
    finally:
        view.close()
        view.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()
