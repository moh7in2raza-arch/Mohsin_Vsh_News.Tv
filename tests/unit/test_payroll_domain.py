from decimal import Decimal

import pytest

from src.app.application.services.permission_service import PermissionDenied
from src.app.application.services.payroll_service import PayrollService
from src.app.application.session import Session
from src.app.domain.hr.payroll import calculate_payroll


def test_payroll_prorates_salary_allowances_and_deductions_by_attendance():
    result = calculate_payroll(
        Decimal("3000.00"),
        attendance_days=13,
        working_days=26,
        components=[
            {
                "name": "Housing",
                "component_type": "Allowance",
                "account_id": 10,
                "amount": Decimal("100.00"),
            },
            {
                "name": "Withholding",
                "component_type": "Deduction",
                "account_id": 20,
                "amount": Decimal("50.00"),
            },
        ],
    )

    assert result.base_amount == Decimal("1500.00")
    assert result.allowance_total == Decimal("50.00")
    assert result.deduction_total == Decimal("25.00")
    assert result.net_amount == Decimal("1525.00")


def test_payroll_caps_paid_days_and_rejects_deductions_over_gross():
    result = calculate_payroll(Decimal("100.00"), 30, 20, [])
    assert result.base_amount == Decimal("100.00")

    with pytest.raises(ValueError, match="Deductions cannot exceed"):
        calculate_payroll(
            Decimal("100.00"),
            20,
            20,
            [
                {
                    "name": "Withholding",
                    "component_type": "Deduction",
                    "account_id": 20,
                    "amount": Decimal("120.00"),
                }
            ],
        )


def test_payroll_component_amounts_allow_only_currency_precision():
    with pytest.raises(ValueError, match="two decimals"):
        calculate_payroll(
            Decimal("100.00"),
            20,
            20,
            [
                {
                    "name": "Allowance",
                    "component_type": "Allowance",
                    "account_id": 10,
                    "amount": Decimal("1.001"),
                }
            ],
        )


def test_payroll_queries_require_payroll_permission():
    service = PayrollService()
    viewer = Session(1, "viewer", frozenset())
    with pytest.raises(PermissionDenied, match="payroll.manage"):
        service.list_runs(viewer)
    with pytest.raises(PermissionDenied, match="payroll.manage"):
        service.create_salary_structure(viewer, "Unauthorized", 1, 2, [])
