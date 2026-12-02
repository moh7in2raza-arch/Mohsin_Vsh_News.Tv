from datetime import date
from decimal import Decimal

import pytest

from src.app.domain.hr.employee import Employee


def _employee(**overrides):
    values = {
        "employee_id": "EMP-1",
        "full_name": "Test Employee",
        "cnic": "12345-1234567-1",
        "phone": "0300-1234567",
        "email": "employee@example.test",
        "department": "Accounts",
        "designation": "Clerk",
        "joining_date": date(2026, 1, 1),
        "salary": Decimal("50000.00"),
        "status": "Active",
    }
    values.update(overrides)
    return Employee(**values)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("cnic", "1234512345671", "CNIC"),
        ("phone", "not a phone", "phone"),
        ("email", "not-an-email", "email"),
        ("status", "On Leave", "status"),
    ],
)
def test_employee_rejects_invalid_contact_identity_and_status(field, value, message):
    with pytest.raises(ValueError, match=message):
        _employee(**{field: value}).validate()


@pytest.mark.parametrize(
    ("salary", "message"),
    [
        (Decimal("NaN"), "finite"),
        (Decimal("Infinity"), "finite"),
        (Decimal("1.001"), "two decimal places"),
        (Decimal("-0.01"), "negative"),
        (Decimal("1000000000000.00"), "maximum"),
    ],
)
def test_employee_rejects_invalid_salary_values(salary, message):
    with pytest.raises(ValueError, match=message):
        _employee(salary=salary).validate()


def test_employee_accepts_cents_and_trailing_zero_precision():
    _employee(salary=Decimal("123.4500")).validate()
