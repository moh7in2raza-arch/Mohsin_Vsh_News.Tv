import os
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.app.application.session import Session
from src.app.domain.security import permissions as P
from src.app.ui import payroll_view
from src.app.ui.payroll_view import PayrollView


def test_selected_payslip_uses_shared_pdf_print_flow(monkeypatch):
    app = QApplication.instance() or QApplication([])
    item = {
        "id": 9,
        "employee_code": "PAY-9",
        "employee_name": "Payroll User",
        "department": "Production",
        "attendance_days": 20,
        "working_days": 26,
        "monthly_salary": Decimal("2600.00"),
        "base_amount": Decimal("2000.00"),
        "allowance_total": Decimal("100.00"),
        "deduction_total": Decimal("50.00"),
        "net_amount": Decimal("2050.00"),
    }

    class PayrollStub:
        def list_accounts(self, session):
            return []

        def list_salary_structures(self, session):
            return []

        def list_active_employees(self, session):
            return []

        def list_runs(self, session):
            return [
                {
                    "id": 3,
                    "period_start": date(2026, 3, 1),
                    "period_end": date(2026, 3, 31),
                    "working_days": 26,
                    "employee_count": 1,
                    "total_base": Decimal("2000.00"),
                    "total_allowances": Decimal("100.00"),
                    "total_deductions": Decimal("50.00"),
                    "total_net": Decimal("2050.00"),
                    "status": "Draft",
                    "voucher_id": None,
                }
            ]

        def list_run_items(self, session, run_id):
            return [item]

        def get_payslip(self, session, item_id):
            return {
                **item,
                "period_start": date(2026, 3, 1),
                "period_end": date(2026, 3, 31),
                "status": "Draft",
                "components": [
                    {
                        "component_name": "Housing",
                        "component_type": "Allowance",
                        "amount": Decimal("100.00"),
                    }
                ],
            }

    view = PayrollView(
        SimpleNamespace(payroll=PayrollStub()),
        Session(1, "payroll-test", frozenset({P.PAYROLL_MANAGE})),
    )
    captured = {}
    monkeypatch.setattr(
        payroll_view,
        "print_table",
        lambda *args, **kwargs: captured.update(args=args, kwargs=kwargs),
    )
    try:
        view.run_table.selectRow(0)
        view.item_table.selectRow(0)
        view._save_payslip()

        assert captured["kwargs"]["to_pdf"] is True
        assert captured["kwargs"]["right_cols"] == (2,)
        assert captured["args"][1] == "Payslip - PAY-9"
        assert captured["args"][3][-1] == (
            "Net pay", "", Decimal("2050.00")
        )
    finally:
        view.close()
        app.processEvents()
