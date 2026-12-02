from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

_CENT = Decimal("0.01")


@dataclass(frozen=True)
class PayrollComponent:
    name: str
    component_type: str
    account_id: int
    monthly_amount: Decimal
    amount: Decimal


@dataclass(frozen=True)
class PayrollCalculation:
    attendance_days: int
    working_days: int
    monthly_salary: Decimal
    base_amount: Decimal
    components: tuple[PayrollComponent, ...]
    allowance_total: Decimal
    deduction_total: Decimal
    net_amount: Decimal


def calculate_payroll(
    monthly_salary: Decimal,
    attendance_days: int,
    working_days: int,
    components: list[dict],
) -> PayrollCalculation:
    if (
        not isinstance(monthly_salary, Decimal)
        or not monthly_salary.is_finite()
        or monthly_salary < 0
    ):
        raise ValueError("Monthly salary must be a finite non-negative amount.")
    if (
        not isinstance(attendance_days, int)
        or isinstance(attendance_days, bool)
        or attendance_days < 0
        or not isinstance(working_days, int)
        or isinstance(working_days, bool)
        or working_days < 1
    ):
        raise ValueError("Attendance and working days must be valid whole days.")

    paid_days = min(attendance_days, working_days)
    ratio = Decimal(paid_days) / Decimal(working_days)
    try:
        base_amount = (monthly_salary * ratio).quantize(
            _CENT, rounding=ROUND_HALF_UP
        )
    except InvalidOperation:
        raise ValueError("Monthly salary exceeds the supported precision.") from None
    component_amounts = []
    allowance_total = Decimal("0.00")
    deduction_total = Decimal("0.00")
    names = set()
    for component in components:
        name = component.get("name")
        component_type = component.get("component_type")
        monthly_amount = component.get("amount")
        account_id = component.get("account_id")
        if (
            not isinstance(name, str)
            or not name.strip()
            or name.strip().casefold() in names
            or component_type not in {"Allowance", "Deduction"}
            or not isinstance(account_id, int)
            or isinstance(account_id, bool)
            or account_id < 1
            or not isinstance(monthly_amount, Decimal)
            or not monthly_amount.is_finite()
            or monthly_amount <= 0
        ):
            raise ValueError("A salary component is invalid.")
        try:
            monthly_amount = monthly_amount.quantize(_CENT)
        except InvalidOperation:
            raise ValueError("A salary component amount is invalid.") from None
        if monthly_amount != component["amount"]:
            raise ValueError("Salary component amounts support two decimals.")
        amount = (monthly_amount * ratio).quantize(
            _CENT, rounding=ROUND_HALF_UP
        )
        component_amounts.append(
            PayrollComponent(
                name.strip(),
                component_type,
                account_id,
                monthly_amount,
                amount,
            )
        )
        names.add(name.strip().casefold())
        if component_type == "Allowance":
            allowance_total += amount
        else:
            deduction_total += amount

    net_amount = base_amount + allowance_total - deduction_total
    if net_amount < 0:
        raise ValueError("Deductions cannot exceed the employee's gross pay.")
    return PayrollCalculation(
        attendance_days,
        working_days,
        monthly_salary,
        base_amount,
        tuple(component_amounts),
        allowance_total,
        deduction_total,
        net_amount,
    )
