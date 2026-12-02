from datetime import date
from decimal import Decimal, InvalidOperation

from PySide6.QtCore import QDate, QRegularExpression, Qt
from PySide6.QtGui import QRegularExpressionValidator
from PySide6.QtWidgets import (
    QComboBox,
    QCheckBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from src.app.domain.accounting.voucher_types import VOUCHER_TYPES
from src.app.domain.accounting.money import to_decimal
from src.app.ui.report_headings import VOUCHER_HEADINGS

_ZERO = Decimal("0")


def _amount(edit: QLineEdit) -> Decimal:
    try:
        return Decimal(edit.text().strip() or "0")
    except InvalidOperation:
        return _ZERO


class VoucherDialog(QDialog):
    """Voucher entry form. Returns plain values; the service validates them."""

    def __init__(
        self, accounts, parent=None, voucher=None, voucher_type=None,
        cost_centers=None, customers=None, suppliers=None, tax_codes=None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Edit draft voucher" if voucher else "New voucher")
        self.resize(760, 480)
        self._accounts = accounts
        self._cost_centers = cost_centers or []
        self._customers = customers or []
        self._suppliers = suppliers or []
        self._tax_codes = tax_codes or []

        self.voucher_type = QComboBox()
        self.voucher_type.addItems(VOUCHER_TYPES)
        if voucher_type is not None:
            if voucher_type not in VOUCHER_TYPES:
                raise ValueError(f"Unknown voucher type: {voucher_type}")
            self.voucher_type.setCurrentText(voucher_type)
            self.voucher_type.setEnabled(False)
        self.date = QDateEdit(QDate.currentDate())
        self.date.setCalendarPopup(True)
        self.date.setDisplayFormat("dd-MMM-yyyy")
        self.narration = QLineEdit()
        self.party_name = QLineEdit()
        self.customer = self._party_combo(self._customers)
        self.supplier = self._party_combo(self._suppliers)
        self.tax_code = QComboBox()
        self.tax_code.addItem("No tax", None)
        for tax_code in self._tax_codes:
            self.tax_code.addItem(
                f'{tax_code["code"]} | {tax_code["name"]} ({tax_code["rate"]}%)',
                tax_code["id"],
            )
        self._customer_names = {
            party["id"]: party["name"] for party in self._customers
        }
        self._supplier_names = {
            party["id"]: party["name"] for party in self._suppliers
        }
        self.customer.currentIndexChanged.connect(
            lambda: self._copy_party_name(self.customer, self._customer_names)
        )
        self.supplier.currentIndexChanged.connect(
            lambda: self._copy_party_name(self.supplier, self._supplier_names)
        )
        self.reference_no = QLineEdit()
        self.cheque_no = QLineEdit()
        self.cheque_date_enabled = QCheckBox("Enter cheque date")
        self.cheque_date = QDateEdit(QDate.currentDate())
        self.cheque_date.setCalendarPopup(True)
        self.cheque_date.setDisplayFormat("dd-MMM-yyyy")
        self.cheque_date.setEnabled(False)
        self.cheque_date_enabled.toggled.connect(self.cheque_date.setEnabled)
        form = QFormLayout()
        form.addRow("Voucher type", self.voucher_type)
        form.addRow("Date", self.date)
        self.party_label = QLabel("Payee")
        self.customer_label = QLabel("Customer")
        self.supplier_label = QLabel("Supplier")
        self.tax_code_label = QLabel("Tax code")
        form.addRow(self.party_label, self.party_name)
        form.addRow(self.customer_label, self.customer)
        form.addRow(self.supplier_label, self.supplier)
        form.addRow(self.tax_code_label, self.tax_code)
        form.addRow("Invoice / reference no.", self.reference_no)
        form.addRow("Narration", self.narration)
        form.addRow("Cheque No", self.cheque_no)
        form.addRow("Cheque Date", self.cheque_date_enabled)
        form.addRow("", self.cheque_date)
        if voucher_type == "Contra":
            form.addRow(
                "Contra rule",
                QLabel(
                    "Debit one cash/bank account and credit a different one."
                ),
            )

        self.table = QTableWidget(0, len(VOUCHER_HEADINGS))
        self.table.setHorizontalHeaderLabels(list(VOUCHER_HEADINGS))
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.currentCellChanged.connect(
            lambda row, *_: self._load_line_metadata(row)
        )
        self.cost_center = QComboBox()
        self.cost_center.addItem("", None)
        for center in self._cost_centers:
            self.cost_center.addItem(
                f'{center["code"]} | {center["name"]}', center["id"]
            )
        self.cost_center.currentIndexChanged.connect(self._assign_cost_center)
        cost_center_row = QHBoxLayout()
        cost_center_row.addWidget(QLabel("Cost center for selected line"))
        cost_center_row.addWidget(self.cost_center)
        cost_center_row.addStretch()
        self.quantity = QLineEdit()
        self.quantity.setValidator(
            QRegularExpressionValidator(
                QRegularExpression(r"^\d{0,14}(\.\d{0,4})?$")
            )
        )
        self.quantity.setPlaceholderText("e.g. 2")
        self.rate = QLineEdit()
        self.rate.setValidator(
            QRegularExpressionValidator(
                QRegularExpression(r"^\d{0,14}(\.\d{0,4})?$")
            )
        )
        self.rate.setPlaceholderText("e.g. 15.50")
        self.line_amount = QLabel("0.00")
        self.quantity.textChanged.connect(self._calculate_selected_line_amount)
        self.rate.textChanged.connect(self._calculate_selected_line_amount)
        quantity_rate_row = QHBoxLayout()
        quantity_rate_row.addWidget(QLabel("Quantity for selected line"))
        quantity_rate_row.addWidget(self.quantity)
        quantity_rate_row.addWidget(QLabel("Rate"))
        quantity_rate_row.addWidget(self.rate)
        quantity_rate_row.addWidget(QLabel("Amount"))
        quantity_rate_row.addWidget(self.line_amount)
        quantity_rate_row.addStretch()
        add = QPushButton("Add line")
        add.clicked.connect(self.add_row)
        remove = QPushButton("Remove selected line")
        remove.clicked.connect(self._remove_row)
        tools = QHBoxLayout()
        tools.addWidget(add)
        tools.addWidget(remove)
        tools.addStretch()

        self.summary = QLabel()
        self.tax_summary = QLabel("Calculated tax: 0.00")
        self.tax_code.currentIndexChanged.connect(lambda *_: self._refresh())
        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addLayout(cost_center_row)
        layout.addLayout(quantity_rate_row)
        layout.addWidget(self.table)
        layout.addLayout(tools)
        layout.addWidget(self.summary)
        layout.addWidget(self.tax_summary)
        layout.addWidget(self.buttons)
        self.voucher_type.currentTextChanged.connect(self._set_party_fields)
        self._set_party_fields(self.voucher_type.currentText())

        if voucher is None:
            self.add_row()
            self.add_row()
        else:
            header = voucher.header
            self.voucher_type.setCurrentText(header.voucher_type)
            self.voucher_type.setEnabled(False)
            self.date.setDate(QDate(
                header.voucher_date.year,
                header.voucher_date.month,
                header.voucher_date.day,
            ))
            self.party_name.setText(header.party_name)
            self._select_party(self.customer, header.customer_id, "customer")
            self._select_party(self.supplier, header.supplier_id, "supplier")
            if header.tax_code_id is not None:
                index = self.tax_code.findData(header.tax_code_id)
                if index < 0:
                    self.tax_code.addItem(
                        f"Unavailable tax code #{header.tax_code_id}",
                        header.tax_code_id,
                    )
                    index = self.tax_code.count() - 1
                self.tax_code.setCurrentIndex(index)
            self.reference_no.setText(header.reference_no)
            self.narration.setText(header.narration or "")
            self.cheque_no.setText(header.cheque_no)
            if header.cheque_date is not None:
                self.cheque_date_enabled.setChecked(True)
                self.cheque_date.setDate(QDate(
                    header.cheque_date.year,
                    header.cheque_date.month,
                    header.cheque_date.day,
                ))
            for line in voucher.lines:
                if not line.is_tax_line:
                    self.add_row(line)
            self.add_row()

    @staticmethod
    def _party_combo(parties):
        combo = QComboBox()
        combo.addItem("", None)
        for party in parties:
            combo.addItem(f'{party["code"]} | {party["name"]}', party["id"])
        return combo

    def _copy_party_name(self, combo, names) -> None:
        party_id = combo.currentData()
        if party_id in names:
            self.party_name.setText(names[party_id])

    def _select_party(self, combo, party_id, party_type) -> None:
        if party_id is None:
            return
        index = combo.findData(party_id)
        if index < 0:
            combo.addItem(f"Unavailable {party_type} #{party_id}", party_id)
            index = combo.count() - 1
        combo.setCurrentIndex(index)

    def _set_party_fields(self, voucher_type: str) -> None:
        is_sale = voucher_type == "Sales"
        is_purchase = voucher_type == "Purchase"
        show_customer = is_sale or voucher_type == "Receipt"
        show_supplier = is_purchase or voucher_type == "Payment"
        self.customer_label.setVisible(show_customer)
        self.customer.setVisible(show_customer)
        self.supplier_label.setVisible(show_supplier)
        self.supplier.setVisible(show_supplier)
        show_tax = voucher_type in {"Sales", "Purchase"}
        self.tax_code_label.setVisible(show_tax)
        self.tax_code.setVisible(show_tax)
        self.quantity.setVisible(show_tax)
        self.rate.setVisible(show_tax)
        self.line_amount.setVisible(show_tax)
        self.party_label.setVisible(not (is_sale or is_purchase))
        self.party_name.setVisible(not (is_sale or is_purchase))
        self._refresh()

    def add_row(self, line=None) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        combo = QComboBox()
        combo.setEditable(True)
        combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        combo.addItem("", None)
        account_names = {}
        for a in self._accounts:
            combo.addItem(f"{a.code} | {a.name}", a.id)
            account_names[a.id] = str(a.name)
        completer = combo.completer()
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.table.setCellWidget(row, 0, combo)
        account_title = QTableWidgetItem()
        account_title.setFlags(account_title.flags() & ~Qt.ItemFlag.ItemIsEditable)
        self.table.setItem(row, 1, account_title)
        self.table.setItem(row, 2, QTableWidgetItem())
        combo.currentIndexChanged.connect(
            lambda index, box=combo, title=account_title, names=account_names:
                title.setText(names.get(box.itemData(index), ""))
        )
        validator = QRegularExpressionValidator(QRegularExpression(r"^\d{0,12}(\.\d{0,2})?$"))
        for col in (3, 4):
            edit = QLineEdit()
            edit.setValidator(validator)
            edit.setPlaceholderText("0.00")
            edit.textChanged.connect(self._refresh)
            self.table.setCellWidget(row, col, edit)
        self.table.setItem(row, 2, QTableWidgetItem())
        self.table.item(row, 2).setData(
            Qt.ItemDataRole.UserRole,
            getattr(line, "cost_center_id", None) if line is not None else None,
        )
        self.table.item(row, 2).setData(
            Qt.ItemDataRole.UserRole + 1,
            str(line.quantity) if line is not None and line.quantity is not None else "",
        )
        self.table.item(row, 2).setData(
            Qt.ItemDataRole.UserRole + 2,
            str(line.rate) if line is not None and line.rate is not None else "",
        )
        if line is not None:
            combo.setCurrentIndex(combo.findData(line.account_id))
            self.table.item(row, 2).setText(line.description)
            self.table.cellWidget(row, 3).setText(
                str(
                    line.debit - line.tax_adjustment
                    if line.debit > 0 else line.debit
                )
            )
            self.table.cellWidget(row, 4).setText(
                str(
                    line.credit - line.tax_adjustment
                    if line.credit > 0 else line.credit
                )
            )
        self.table.setCurrentCell(row, 0)
        self._load_line_metadata(row)
        self._refresh()

    def _load_cost_center(self, row: int) -> None:
        if row < 0:
            return
        item = self.table.item(row, 2)
        center_id = item.data(Qt.ItemDataRole.UserRole) if item else None
        index = self.cost_center.findData(center_id)
        if center_id is not None and index < 0:
            self.cost_center.addItem(
                f"Unavailable cost center #{center_id}", center_id
            )
            index = self.cost_center.count() - 1
        self.cost_center.blockSignals(True)
        self.cost_center.setCurrentIndex(index if index >= 0 else 0)
        self.cost_center.blockSignals(False)

    def _load_line_metadata(self, row: int) -> None:
        self._load_cost_center(row)
        if row < 0:
            return
        item = self.table.item(row, 2)
        for edit, role in (
            (self.quantity, Qt.ItemDataRole.UserRole + 1),
            (self.rate, Qt.ItemDataRole.UserRole + 2),
        ):
            edit.blockSignals(True)
            edit.setText(str(item.data(role) or ""))
            edit.blockSignals(False)
        self._calculate_selected_line_amount()

    def _calculate_selected_line_amount(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            return
        quantity_text = self.quantity.text().strip()
        rate_text = self.rate.text().strip()
        item = self.table.item(row, 2)
        item.setData(Qt.ItemDataRole.UserRole + 1, quantity_text)
        item.setData(Qt.ItemDataRole.UserRole + 2, rate_text)
        if not quantity_text or not rate_text:
            self.line_amount.setText("0.00" if not quantity_text and not rate_text else "Enter both")
            self._refresh()
            return
        try:
            quantity = Decimal(quantity_text)
            rate = Decimal(rate_text)
        except InvalidOperation:
            self.line_amount.setText("Invalid")
            self._refresh()
            return
        if not quantity.is_finite() or not rate.is_finite() or quantity <= 0 or rate < 0:
            self.line_amount.setText("Invalid")
            self._refresh()
            return
        amount = to_decimal(quantity * rate)
        self.line_amount.setText(f"{amount:,.2f}")
        debit_edit = self.table.cellWidget(row, 3)
        credit_edit = self.table.cellWidget(row, 4)
        if _amount(debit_edit) > 0:
            debit_edit.setText(str(amount))
        elif _amount(credit_edit) > 0:
            credit_edit.setText(str(amount))
        self._refresh()

    def _assign_cost_center(self) -> None:
        row = self.table.currentRow()
        if row >= 0:
            self.table.item(row, 2).setData(
                Qt.ItemDataRole.UserRole, self.cost_center.currentData()
            )

    def _remove_row(self) -> None:
        row = self.table.currentRow()
        if row >= 0:
            self.table.removeRow(row)
            if self.table.rowCount():
                self.table.setCurrentCell(min(row, self.table.rowCount() - 1), 0)
            self._refresh()

    def _read(self):
        lines, ok = [], True
        voucher_type = self.voucher_type.currentText()
        account_types = {
            account.id: getattr(account, "type", None)
            for account in self._accounts
        }
        for r in range(self.table.rowCount()):
            account_combo = self.table.cellWidget(r, 0)
            account_id = account_combo.currentData()
            debit = _amount(self.table.cellWidget(r, 3))
            credit = _amount(self.table.cellWidget(r, 4))
            item = self.table.item(r, 2)
            quantity_text = str(item.data(Qt.ItemDataRole.UserRole + 1) or "").strip()
            rate_text = str(item.data(Qt.ItemDataRole.UserRole + 2) or "").strip()
            if r == self.table.currentRow():
                quantity_text = self.quantity.text().strip()
                rate_text = self.rate.text().strip()
            quantity = rate = None
            line_amount = _ZERO
            if quantity_text or rate_text:
                try:
                    quantity = Decimal(quantity_text)
                    rate = Decimal(rate_text)
                    if (
                        not quantity.is_finite()
                        or not rate.is_finite()
                        or quantity <= 0
                        or rate < 0
                        or max(-quantity.as_tuple().exponent, 0) > 4
                        or max(-rate.as_tuple().exponent, 0) > 4
                    ):
                        ok = False
                    else:
                        line_amount = to_decimal(quantity * rate)
                except (InvalidOperation, ValueError):
                    ok = False
            account_type = account_types.get(account_id)
            is_item_line = (
                voucher_type == "Sales" and account_type == "Income"
            ) or (
                voucher_type == "Purchase" and account_type in {"Asset", "Expense"}
            )
            if debit == 0 and credit == 0:
                if account_id is not None and (
                    quantity_text or rate_text or is_item_line
                ):
                    ok = False
                continue
            if account_id is None or (debit > 0) == (credit > 0):
                ok = False
            if is_item_line and (quantity is None or rate is None):
                ok = False
            if quantity is not None and line_amount != debit + credit:
                ok = False
            lines.append(
                {
                    "account_id": account_id,
                    "debit": debit,
                    "credit": credit,
                    "description": item.text().strip(),
                    "cost_center_id": item.data(
                        Qt.ItemDataRole.UserRole
                    ),
                    "quantity": quantity,
                    "rate": rate,
                    "line_amount": line_amount,
                }
            )
        return lines, ok

    def _refresh(self) -> None:
        lines, ok = self._read()
        debit = sum((l["debit"] for l in lines), _ZERO)
        credit = sum((l["credit"] for l in lines), _ZERO)
        balanced = ok and len(lines) >= 2 and debit == credit and debit > 0
        self.summary.setText(
            f"Debit {debit:,.2f}   Credit {credit:,.2f}   Difference {debit - credit:,.2f}"
        )
        self.summary.setObjectName("ok" if balanced else "bad")
        self.summary.style().unpolish(self.summary)
        self.summary.style().polish(self.summary)
        self.tax_summary.setText(
            f"Calculated tax: {self._calculated_tax(lines):,.2f}"
        )
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(balanced)

    def _calculated_tax(self, lines) -> Decimal:
        selected_id = self.tax_code.currentData()
        tax_code = next(
            (
                item for item in self._tax_codes
                if item["id"] == selected_id
            ),
            None,
        )
        if tax_code is None:
            return _ZERO
        account_types = {
            account.id: getattr(account, "type", None)
            for account in self._accounts
        }
        if tax_code["tax_type"] == "Sales":
            base = sum(
                (
                    line["credit"]
                    for line in lines
                    if account_types.get(line["account_id"]) == "Income"
                ),
                _ZERO,
            )
        else:
            base = sum(
                (
                    line["debit"]
                    for line in lines
                    if account_types.get(line["account_id"]) in {"Asset", "Expense"}
                ),
                _ZERO,
            )
        return to_decimal(base * Decimal(tax_code["rate"]) / Decimal("100"))

    def values(self) -> dict:
        lines, _ = self._read()
        d = self.date.date()
        return {
            "voucher_type": self.voucher_type.currentText(),
            "voucher_date": date(d.year(), d.month(), d.day()),
            "party_name": self.party_name.text().strip(),
            "reference_no": self.reference_no.text().strip(),
            "narration": self.narration.text().strip(),
            "cheque_no": self.cheque_no.text().strip(),
            "cheque_date": (
                date(
                    self.cheque_date.date().year(),
                    self.cheque_date.date().month(),
                    self.cheque_date.date().day(),
                )
                if self.cheque_date_enabled.isChecked()
                else None
            ),
            "lines": lines,
            "customer_id": (
                self.customer.currentData()
                if self.voucher_type.currentText() in {"Sales", "Receipt"}
                else None
            ),
            "supplier_id": (
                self.supplier.currentData()
                if self.voucher_type.currentText() in {"Purchase", "Payment"}
                else None
            ),
            "tax_code_id": (
                self.tax_code.currentData()
                if self.voucher_type.currentText() in {"Sales", "Purchase"}
                else None
            ),
        }
    