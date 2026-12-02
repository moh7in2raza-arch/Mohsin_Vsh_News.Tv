from datetime import date
from decimal import Decimal, InvalidOperation

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from src.app.domain.security import permissions as P
from src.app.ui.support import call_service, fill_table, print_table

_RUN_HEADINGS = (
    "Run",
    "Period",
    "Employees",
    "Base",
    "Allowances",
    "Deductions",
    "Net Pay",
    "Status",
    "Voucher",
)
_ITEM_HEADINGS = (
    "Employee",
    "Name",
    "Present Days",
    "Working Days",
    "Base Pay",
    "Allowances",
    "Deductions",
    "Net Pay",
)
_COMPONENT_HEADINGS = ("Component", "Type", "Monthly Amount", "Account")


def _as_date(value: QDate) -> date:
    return date(value.year(), value.month(), value.day())


class PayrollView(QWidget):
    def __init__(self, services, session):
        super().__init__()
        self._service = getattr(services, "payroll", None)
        self._session = session
        self._components = []
        self._structures = []
        self._runs = []
        self._items = []

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Payroll, Attendance Calculation & Payslips"))
        layout.addWidget(
            QLabel(
                "Monthly salary and fixed components are prorated by recorded "
                "attendance days over configured working days."
            )
        )
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_structure_tab(), "Salary Structures")
        self.tabs.addTab(self._build_run_tab(), "Payroll Runs")
        layout.addWidget(self.tabs)
        self.refresh()

    def _build_structure_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        self.structure_name = QLineEdit()
        self.base_expense = QComboBox()
        self.net_payable = QComboBox()
        form = QFormLayout()
        form.addRow("Structure name", self.structure_name)
        form.addRow("Base salary expense account", self.base_expense)
        form.addRow("Net salary payable account", self.net_payable)
        layout.addLayout(form)

        self.component_name = QLineEdit()
        self.component_type = QComboBox()
        self.component_type.addItems(["Allowance", "Deduction"])
        self.component_type.currentTextChanged.connect(
            self._filter_component_accounts
        )
        self.component_amount = QLineEdit()
        self.component_account = QComboBox()
        component_form = QFormLayout()
        component_form.addRow("Component name", self.component_name)
        component_form.addRow("Component type", self.component_type)
        component_form.addRow("Monthly amount", self.component_amount)
        component_form.addRow("Posting account", self.component_account)
        layout.addLayout(component_form)

        component_actions = QHBoxLayout()
        self.add_component_button = QPushButton("Add component")
        self.add_component_button.clicked.connect(self._add_component)
        component_actions.addWidget(self.add_component_button)
        component_actions.addStretch()
        layout.addLayout(component_actions)
        self.component_table = QTableWidget()
        self.component_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        layout.addWidget(self.component_table)
        self.remove_component_button = QPushButton("Remove selected component")
        self.remove_component_button.clicked.connect(self._remove_component)
        layout.addWidget(self.remove_component_button)

        structure_actions = QHBoxLayout()
        self.create_structure_button = QPushButton("Create salary structure")
        self.create_structure_button.setObjectName("primary")
        self.create_structure_button.clicked.connect(self._create_structure)
        structure_actions.addWidget(self.create_structure_button)
        self.structure_picker = QComboBox()
        self.employee_picker = QComboBox()
        self.assign_button = QPushButton("Assign to employee")
        self.assign_button.clicked.connect(self._assign_structure)
        structure_actions.addWidget(QLabel("Assign structure"))
        structure_actions.addWidget(self.structure_picker, 1)
        structure_actions.addWidget(self.employee_picker, 1)
        structure_actions.addWidget(self.assign_button)
        layout.addLayout(structure_actions)
        self.structure_table = QTableWidget()
        self.structure_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        layout.addWidget(QLabel("Active salary structures"))
        layout.addWidget(self.structure_table)
        return page

    def _build_run_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        run_form = QHBoxLayout()
        self.month = QDateEdit(QDate.currentDate())
        self.month.setCalendarPopup(True)
        self.month.setDisplayFormat("MMMM yyyy")
        self.working_days = QSpinBox()
        self.working_days.setRange(1, 31)
        self.working_days.setValue(26)
        self.generate_button = QPushButton("Generate monthly payroll")
        self.generate_button.setObjectName("primary")
        self.generate_button.clicked.connect(self._generate_run)
        run_form.addWidget(QLabel("Payroll month"))
        run_form.addWidget(self.month)
        run_form.addWidget(QLabel("Working days"))
        run_form.addWidget(self.working_days)
        run_form.addWidget(self.generate_button)
        run_form.addStretch()
        layout.addLayout(run_form)

        self.run_table = QTableWidget()
        self.run_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.run_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.run_table.itemSelectionChanged.connect(self._load_selected_run)
        layout.addWidget(QLabel("Payroll register"))
        layout.addWidget(self.run_table, 1)

        actions = QHBoxLayout()
        self.post_button = QPushButton("Post selected run to accounting")
        self.post_button.clicked.connect(self._post_run)
        self.payslip_button = QPushButton("Save selected payslip as PDF")
        self.payslip_button.clicked.connect(self._save_payslip)
        self.payslip_button.setEnabled(False)
        actions.addWidget(self.post_button)
        actions.addWidget(self.payslip_button)
        actions.addStretch()
        layout.addLayout(actions)
        self.item_table = QTableWidget()
        self.item_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.item_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.item_table.itemSelectionChanged.connect(self._update_payslip_button)
        layout.addWidget(QLabel("Selected run employees"))
        layout.addWidget(self.item_table, 2)
        return page

    def _account_rows(self, expected_type: str) -> list[dict]:
        return [
            account
            for account in getattr(self, "_accounts", [])
            if account["type"] == expected_type
        ]

    def _set_accounts(self, combo, expected_type: str) -> None:
        current = combo.currentData()
        combo.clear()
        for account in self._account_rows(expected_type):
            combo.addItem(
                f'{account["code"]} — {account["name"]}', account["id"]
            )
        index = combo.findData(current)
        if index >= 0:
            combo.setCurrentIndex(index)

    def _filter_component_accounts(self) -> None:
        component_type = self.component_type.currentText()
        account_type = "Expense" if component_type == "Allowance" else "Liability"
        self._set_accounts(self.component_account, account_type)

    def _add_component(self) -> None:
        name = self.component_name.text().strip()
        if not name or not self.component_account.currentData():
            QMessageBox.warning(
                self, "Salary component", "Enter a name and choose an account."
            )
            return
        try:
            amount = Decimal(self.component_amount.text().strip())
            if not amount.is_finite() or amount <= 0 or amount.quantize(Decimal("0.01")) != amount:
                raise InvalidOperation
        except (InvalidOperation, ValueError):
            QMessageBox.warning(
                self,
                "Salary component",
                "Enter a positive amount with at most two decimal places.",
            )
            return
        if any(item["name"].casefold() == name.casefold() for item in self._components):
            QMessageBox.warning(
                self, "Salary component", "Component names must be unique."
            )
            return
        account_id = self.component_account.currentData()
        account = next(
            account for account in self._accounts if account["id"] == account_id
        )
        self._components.append(
            {
                "name": name,
                "component_type": self.component_type.currentText(),
                "amount": amount,
                "account_id": account_id,
                "account_label": f'{account["code"]} — {account["name"]}',
            }
        )
        self._show_components()
        self.component_name.clear()
        self.component_amount.clear()

    def _show_components(self) -> None:
        fill_table(
            self.component_table,
            _COMPONENT_HEADINGS,
            [
                (
                    component["name"],
                    component["component_type"],
                    component["amount"],
                    component["account_label"],
                )
                for component in self._components
            ],
        )

    def _remove_component(self) -> None:
        row = self.component_table.currentRow()
        if 0 <= row < len(self._components):
            self._components.pop(row)
            self._show_components()

    def _create_structure(self) -> None:
        if self._service is None:
            return
        ok, structure_id = call_service(
            self,
            self._service.create_salary_structure,
            self._session,
            self.structure_name.text(),
            self.base_expense.currentData(),
            self.net_payable.currentData(),
            [
                {
                    "name": component["name"],
                    "component_type": component["component_type"],
                    "amount": component["amount"],
                    "account_id": component["account_id"],
                }
                for component in self._components
            ],
        )
        if ok:
            self.structure_name.clear()
            self._components.clear()
            self._show_components()
            self.refresh()
            index = self.structure_picker.findData(structure_id)
            if index >= 0:
                self.structure_picker.setCurrentIndex(index)

    def _assign_structure(self) -> None:
        if self._service is None:
            return
        employee_code = self.employee_picker.currentData()
        structure_id = self.structure_picker.currentData()
        if not employee_code or not structure_id:
            QMessageBox.warning(
                self,
                "Payroll assignment",
                "Choose an employee and salary structure.",
            )
            return
        ok, _ = call_service(
            self,
            self._service.assign_employee,
            self._session,
            employee_code,
            structure_id,
        )
        if ok:
            QMessageBox.information(
                self, "Payroll assignment", "Salary structure assigned."
            )

    def _generate_run(self) -> None:
        if self._service is None:
            return
        ok, result = call_service(
            self,
            self._service.create_monthly_run,
            self._session,
            _as_date(self.month.date()),
            self.working_days.value(),
        )
        if ok:
            self.refresh()
            for row, run in enumerate(self._runs):
                if run["id"] == result.run_id:
                    self.run_table.selectRow(row)
                    break

    def _selected_run(self):
        row = self.run_table.currentRow()
        if row < 0:
            return None
        run_id = self.run_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        return next((run for run in self._runs if run["id"] == run_id), None)

    def _load_selected_run(self) -> None:
        run = self._selected_run()
        if self._service is None or run is None:
            fill_table(self.item_table, _ITEM_HEADINGS, [])
            self.payslip_button.setEnabled(False)
            return
        ok, items = call_service(
            self, self._service.list_run_items, self._session, run["id"]
        )
        if not ok:
            return
        self._items = items
        fill_table(
            self.item_table,
            _ITEM_HEADINGS,
            [
                (
                    item["employee_code"],
                    item["employee_name"],
                    item["attendance_days"],
                    item["working_days"],
                    item["base_amount"],
                    item["allowance_total"],
                    item["deduction_total"],
                    item["net_amount"],
                )
                for item in items
            ],
        )
        for row, item in enumerate(items):
            self.item_table.item(row, 0).setData(
                Qt.ItemDataRole.UserRole, item["id"]
            )
        self.post_button.setEnabled(
            run["status"] == "Draft" and self._can_post()
        )
        self._update_payslip_button()

    def _update_payslip_button(self) -> None:
        self.payslip_button.setEnabled(
            self.item_table.currentRow() >= 0
            and self._session is not None
            and self._session.has(P.PAYROLL_MANAGE)
        )

    def _can_post(self) -> bool:
        required = (
            P.PAYROLL_MANAGE,
            P.VOUCHER_CREATE,
            P.VOUCHER_SUBMIT,
            P.VOUCHER_APPROVE,
            P.VOUCHER_POST,
        )
        return self._session is not None and all(
            self._session.has(permission) for permission in required
        )

    def _post_run(self) -> None:
        run = self._selected_run()
        if self._service is None or run is None:
            return
        answer = QMessageBox.question(
            self,
            "Post payroll",
            "Post this payroll run through the voucher approval workflow?",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        ok, _ = call_service(
            self, self._service.post_run, self._session, run["id"]
        )
        if ok:
            self.refresh()

    def _save_payslip(self) -> None:
        row = self.item_table.currentRow()
        if self._service is None or row < 0:
            return
        item_id = self.item_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        ok, payslip = call_service(
            self, self._service.get_payslip, self._session, item_id
        )
        if not ok:
            return
        rows = [
            ("Employee code", payslip["employee_code"], ""),
            ("Employee name", payslip["employee_name"], ""),
            ("Department", payslip["department"], ""),
            (
                "Payroll period",
                f'{payslip["period_start"]:%d %b %Y} - '
                f'{payslip["period_end"]:%d %b %Y}',
                "",
            ),
            (
                "Attendance",
                f'{payslip["attendance_days"]} of {payslip["working_days"]} working days',
                "",
            ),
            ("Monthly base salary", "", payslip["monthly_salary"]),
            ("Prorated base salary", "", payslip["base_amount"]),
        ]
        for component in payslip["components"]:
            rows.append(
                (
                    component["component_name"],
                    component["component_type"],
                    component["amount"],
                )
            )
        rows.extend(
            [
                ("Total allowances", "", payslip["allowance_total"]),
                ("Total deductions", "", payslip["deduction_total"]),
                ("Net pay", "", payslip["net_amount"]),
            ]
        )
        print_table(
            self,
            f'Payslip - {payslip["employee_code"]}',
            ("Pay item", "Details", "Amount"),
            rows,
            subtitle=(
                f'{payslip["period_start"]:%B %Y} | '
                f'Status: {payslip["status"]}'
            ),
            right_cols=(2,),
            to_pdf=True,
        )

    def refresh(self) -> None:
        if self._service is None or self._session is None:
            return
        ok, accounts = call_service(
            self, self._service.list_accounts, self._session
        )
        if not ok:
            return
        self._accounts = accounts
        self._set_accounts(self.base_expense, "Expense")
        self._set_accounts(self.net_payable, "Liability")
        self._filter_component_accounts()

        ok, structures = call_service(
            self, self._service.list_salary_structures, self._session
        )
        if not ok:
            return
        self._structures = structures
        self.structure_picker.clear()
        for structure in structures:
            self.structure_picker.addItem(structure["name"], structure["id"])
        fill_table(
            self.structure_table,
            ("Structure", "Base Expense", "Net Payable", "Components"),
            [
                (
                    structure["name"],
                    structure["expense_account_name"],
                    structure["payable_account_name"],
                    len(structure["components"]),
                )
                for structure in structures
            ],
        )

        ok, employees = call_service(
            self, self._service.list_active_employees, self._session
        )
        if not ok:
            return
        self.employee_picker.clear()
        for employee in employees:
            self.employee_picker.addItem(
                f'{employee["employee_code"]} — {employee["full_name"]}',
                employee["employee_code"],
            )
        ok, runs = call_service(self, self._service.list_runs, self._session)
        if not ok:
            return
        self._runs = runs
        fill_table(
            self.run_table,
            _RUN_HEADINGS,
            [
                (
                    run["id"],
                    f'{run["period_start"]:%b %Y}',
                    run["employee_count"],
                    run["total_base"],
                    run["total_allowances"],
                    run["total_deductions"],
                    run["total_net"],
                    run["status"],
                    run["voucher_id"] or "",
                )
                for run in runs
            ],
        )
        for row, run in enumerate(runs):
            self.run_table.item(row, 0).setData(
                Qt.ItemDataRole.UserRole, run["id"]
            )
        self.post_button.setEnabled(False)
        self.payslip_button.setEnabled(False)
        self._load_selected_run()
