from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
import re


EMPLOYEE_STATUSES = frozenset({"Active", "Inactive", "Resigned", "Terminated"})
_CNIC = re.compile(r"^\d{5}-\d{7}-\d$")
_PHONE = re.compile(r"^\+?[0-9][0-9 ().-]{5,18}$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_MAX_SALARY = Decimal("999999999999.99")
_SALARY_CENT = Decimal("0.01")


@dataclass(slots=True)
class Employee:
    employee_id: str
    full_name: str
    cnic: str
    phone: str
    email: str

    department: str
    designation: str

    joining_date: date
    salary: Decimal

    status: str

    def validate(self) -> None:
        if not isinstance(self.employee_id, str) or not self.employee_id.strip():
            raise ValueError("Employee ID is required.")

        if not isinstance(self.full_name, str) or not self.full_name.strip():
            raise ValueError("Full name is required.")

        if not isinstance(self.cnic, str) or not _CNIC.fullmatch(self.cnic):
            raise ValueError("CNIC must use the format 12345-1234567-1.")

        if self.phone and (
            not isinstance(self.phone, str)
            or not _PHONE.fullmatch(self.phone)
            or not 7 <= sum(character.isdigit() for character in self.phone) <= 15
        ):
            raise ValueError("Enter a valid phone number.")

        if self.email and (
            not isinstance(self.email, str) or not _EMAIL.fullmatch(self.email)
        ):
            raise ValueError("Enter a valid email address.")

        if not isinstance(self.department, str) or not self.department.strip():
            raise ValueError("Department is required.")

        if not isinstance(self.designation, str) or not self.designation.strip():
            raise ValueError("Designation is required.")

        if not isinstance(self.joining_date, date):
            raise ValueError("Joining date is required.")

        if not isinstance(self.status, str) or self.status not in EMPLOYEE_STATUSES:
            raise ValueError("Choose a valid employee status.")

        if not isinstance(self.salary, Decimal) or not self.salary.is_finite():
            raise ValueError("Salary must be a finite decimal amount.")

        try:
            precise_salary = self.salary.quantize(_SALARY_CENT)
        except InvalidOperation:
            raise ValueError("Salary exceeds the supported precision.") from None
        if self.salary != precise_salary:
            raise ValueError("Salary cannot have more than two decimal places.")

        if self.salary < 0:
            raise ValueError("Salary cannot be negative.")
        if self.salary > _MAX_SALARY:
            raise ValueError("Salary exceeds the supported maximum.")

    @property
    def is_active(self) -> bool:
        return self.status.lower() == "active"
    