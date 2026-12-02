import os
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.app.application.dto import (
    VoucherDetail,
    VoucherLineRow,
    VoucherRow,
)
from src.app.ui.voucher_dialog import VoucherDialog


def test_searchable_account_input_and_draft_edit_preserve_description():
    app = QApplication.instance() or QApplication([])
    accounts = [
        SimpleNamespace(id=1, code="5400000005", name="Salaries"),
        SimpleNamespace(id=2, code="1101010001", name="Petty Cash"),
    ]
    initial = VoucherDetail(
        header=VoucherRow(
            id=3,
            voucher_no="V-2026-000001",
            voucher_date=date(2026, 11, 25),
            narration="November payroll",
            status="Draft",
            debit=Decimal("100.00"),
            credit=Decimal("100.00"),
            party_name="Payroll",
            cheque_no="CHQ-1",
            cheque_date=date(2026, 11, 25),
        ),
        lines=[
            VoucherLineRow(
                account_id=1,
                account_code="5400000005",
                account_name="Salaries",
                debit=Decimal("100.00"),
                credit=Decimal("0.00"),
                description="November salary",
            ),
            VoucherLineRow(
                account_id=2,
                account_code="1101010001",
                account_name="Petty Cash",
                debit=Decimal("0.00"),
                credit=Decimal("100.00"),
                description="Cash payment",
            ),
        ],
    )

    dialog = VoucherDialog(accounts, voucher=initial)
    try:
        combo = dialog.table.cellWidget(0, 0)
        assert combo.isEditable()
        assert combo.itemText(1) == "5400000005 | Salaries"
        assert combo.completer().filterMode().name == "MatchContains"

        payload = dialog.values()
        assert payload["party_name"] == "Payroll"
        assert payload["cheque_no"] == "CHQ-1"
        assert payload["cheque_date"] == date(2026, 11, 25)
        assert payload["lines"][0]["description"] == "November salary"
        assert payload["lines"][1]["description"] == "Cash payment"
    finally:
        dialog.close()
        app.processEvents()


def test_new_voucher_defaults_to_journal_and_captures_reference():
    app = QApplication.instance() or QApplication([])
    accounts = [SimpleNamespace(id=1, code="1000", name="Cash")]
    dialog = VoucherDialog(accounts)
    try:
        assert dialog.voucher_type.currentText() == "Journal"
        dialog.voucher_type.setCurrentText("Purchase")
        dialog.reference_no.setText("SUP-INV-7")
        assert dialog.values()["voucher_type"] == "Purchase"
        assert dialog.values()["reference_no"] == "SUP-INV-7"
    finally:
        dialog.close()
        app.processEvents()


def test_cost_center_is_assigned_to_the_selected_voucher_line():
    app = QApplication.instance() or QApplication([])
    accounts = [
        SimpleNamespace(id=1, code="1000", name="Cash"),
        SimpleNamespace(id=2, code="4000", name="Revenue"),
    ]
    centers = [{"id": 7, "code": "OPS", "name": "Operations"}]
    dialog = VoucherDialog(accounts, cost_centers=centers)
    try:
        dialog.table.cellWidget(0, 0).setCurrentIndex(
            dialog.table.cellWidget(0, 0).findData(1)
        )
        dialog.table.cellWidget(1, 0).setCurrentIndex(
            dialog.table.cellWidget(1, 0).findData(2)
        )
        dialog.table.cellWidget(0, 3).setText("10")
        dialog.table.cellWidget(1, 4).setText("10")
        dialog.quantity.setText("1")
        dialog.rate.setText("10")
        dialog.table.setCurrentCell(0, 0)
        dialog.cost_center.setCurrentIndex(dialog.cost_center.findData(7))
        values = dialog.values()
        assert values["lines"][0]["cost_center_id"] == 7
        assert values["lines"][1]["cost_center_id"] is None
    finally:
        dialog.close()
        app.processEvents()


def test_sales_voucher_uses_selected_customer_master():
    app = QApplication.instance() or QApplication([])
    accounts = [
        SimpleNamespace(id=1, code="1100", name="Receivables", type="Asset"),
        SimpleNamespace(id=2, code="4000", name="Sales", type="Income"),
    ]
    customers = [{"id": 9, "code": "C-9", "name": "Northwind"}]
    tax_codes = [
        {
            "id": 4,
            "code": "GST",
            "name": "Sales tax",
            "rate": Decimal("10.00"),
            "tax_type": "Sales",
        }
    ]
    dialog = VoucherDialog(
        accounts,
        voucher_type="Sales",
        customers=customers,
        tax_codes=tax_codes,
    )
    try:
        dialog.table.cellWidget(0, 0).setCurrentIndex(
            dialog.table.cellWidget(0, 0).findData(1)
        )
        dialog.table.cellWidget(1, 0).setCurrentIndex(
            dialog.table.cellWidget(1, 0).findData(2)
        )
        dialog.table.cellWidget(0, 3).setText("10")
        dialog.table.cellWidget(1, 4).setText("10")
        dialog.reference_no.setText("INV-9")
        dialog.customer.setCurrentIndex(dialog.customer.findData(9))
        dialog.tax_code.setCurrentIndex(dialog.tax_code.findData(4))

        values = dialog.values()
        assert values["customer_id"] == 9
        assert values["supplier_id"] is None
        assert values["party_name"] == "Northwind"
        assert "Calculated tax: 1.00" in dialog.tax_summary.text()
    finally:
        dialog.close()
        app.processEvents()
