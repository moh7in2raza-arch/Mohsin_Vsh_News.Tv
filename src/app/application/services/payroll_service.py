import calendar
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from src.app.application.dto import PayrollRunResult
from src.app.application.services.permission_service import PermissionService
from src.app.application.services.voucher_service import VoucherService
from src.app.application.session import Session
from src.app.domain.hr.payroll import calculate_payroll
from src.app.domain.security import permissions as P
from src.app.infrastructure.database.unit_of_work import UnitOfWork

_CENT = Decimal("0.01")
_MAX_COMPONENT_AMOUNT = Decimal("9999999999999999.99")


class PayrollError(ValueError):
    pass


class PayrollService:
    def __init__(self, uow_factory=UnitOfWork):
        self._uow_factory = uow_factory

    def list_accounts(self, session: Session) -> list[dict]:
        PermissionService.require(session.permissions, P.PAYROLL_MANAGE)
        with self._uow_factory() as uow:
            return [
                {
                    "id": account["id"],
                    "code": account["code"],
                    "name": account["name"],
                    "type": account["type"],
                }
                for account in uow.accounts.list_all(active_only=True)
                if account["type"] in {"Expense", "Liability"}
            ]

    def list_salary_structures(self, session: Session) -> list[dict]:
        PermissionService.require(session.permissions, P.PAYROLL_MANAGE)
        with self._uow_factory() as uow:
            structures = uow.payroll.list_structures()
            for structure in structures:
                structure["components"] = uow.payroll.list_structure_components(
                    structure["id"]
                )
            return structures

    def list_active_employees(self, session: Session) -> list[dict]:
        PermissionService.require(session.permissions, P.PAYROLL_MANAGE)
        with self._uow_factory() as uow:
            return uow.payroll.list_active_employees()

    def create_salary_structure(
        self,
        session: Session,
        name: str,
        base_expense_account_id: int,
        payable_account_id: int,
        components: list[dict],
    ) -> int:
        PermissionService.require(session.permissions, P.PAYROLL_MANAGE)
        if not isinstance(name, str) or not name.strip():
            raise PayrollError("Salary structure name is required.")
        name = name.strip()
        if len(name) > 100:
            raise PayrollError("Salary structure name must be at most 100 characters.")
        self._validate_account_id(base_expense_account_id, "base salary expense")
        self._validate_account_id(payable_account_id, "salary payable")
        clean_components = self._normalize_components(components)
        account_ids = {
            base_expense_account_id,
            payable_account_id,
            *(component["account_id"] for component in clean_components),
        }
        with self._uow_factory() as uow:
            details = uow.accounts.posting_details(account_ids)
            if (
                details.get(base_expense_account_id, {}).get("type") != "Expense"
                or details.get(payable_account_id, {}).get("type") != "Liability"
            ):
                raise PayrollError(
                    "Base salary must use an active expense account and net pay "
                    "must use an active liability account."
                )
            for component in clean_components:
                expected_type = (
                    "Expense"
                    if component["component_type"] == "Allowance"
                    else "Liability"
                )
                if details.get(component["account_id"], {}).get("type") != expected_type:
                    raise PayrollError(
                        f"{component['component_type']} '{component['name']}' "
                        f"must use an active {expected_type.lower()} account."
                    )

            structure_id = uow.payroll.create_structure(
                name,
                base_expense_account_id,
                payable_account_id,
                session.user_id,
            )
            for component in clean_components:
                uow.payroll.add_structure_component(
                    structure_id,
                    component["name"],
                    component["component_type"],
                    component["amount"],
                    component["account_id"],
                )
            uow.audit.record(
                session.user_id,
                "payroll.structure.create",
                "payroll_salary_structure",
                structure_id,
            )
        return structure_id

    def assign_employee(
        self, session: Session, employee_code: str, structure_id: int
    ) -> None:
        PermissionService.require(session.permissions, P.PAYROLL_MANAGE)
        if not isinstance(employee_code, str) or not employee_code.strip():
            raise PayrollError("Choose an active employee.")
        self._validate_account_id(structure_id, "salary structure")
        employee_code = employee_code.strip()
        with self._uow_factory() as uow:
            if not uow.payroll.active_employee_exists(employee_code):
                raise PayrollError("Choose an active employee.")
            if not uow.payroll.active_structure_exists(structure_id):
                raise PayrollError("Choose an active salary structure.")
            uow.payroll.assign_structure(
                employee_code, structure_id, session.user_id
            )
            uow.audit.record(
                session.user_id,
                "payroll.employee.assign_structure",
                "employee",
                uow.employees.database_id(employee_code),
            )

    def create_monthly_run(
        self, session: Session, month: date, working_days: int
    ) -> PayrollRunResult:
        PermissionService.require(session.permissions, P.PAYROLL_MANAGE)
        if not isinstance(month, date) or isinstance(month, datetime):
            raise PayrollError("Choose a valid payroll month.")
        if (
            not isinstance(working_days, int)
            or isinstance(working_days, bool)
            or working_days < 1
        ):
            raise PayrollError("Working days must be a positive whole number.")
        period_start = date(month.year, month.month, 1)
        period_end = date(
            month.year, month.month, calendar.monthrange(month.year, month.month)[1]
        )
        period_days = (period_end - period_start).days + 1
        if working_days > period_days:
            raise PayrollError(
                "Working days cannot exceed the number of days in the month."
            )

        with self._uow_factory() as uow:
            if uow.payroll.run_exists(period_start, period_end):
                raise PayrollError(
                    f"A payroll run already exists for {period_start:%B %Y}."
                )
            unassigned = uow.payroll.list_unassigned_active_employees()
            if unassigned:
                sample = ", ".join(unassigned[:5])
                more = f" and {len(unassigned) - 5} more" if len(unassigned) > 5 else ""
                raise PayrollError(
                    "Assign every active employee to a salary structure before "
                    f"generating payroll: {sample}{more}."
                )
            candidates = uow.payroll.payroll_candidates(period_start, period_end)
            if not candidates:
                raise PayrollError(
                    "Assign an active employee to a salary structure before "
                    "generating payroll."
                )
            run_id = uow.payroll.create_run(
                period_start, period_end, working_days, session.user_id
            )
            totals = {
                "base": Decimal("0.00"),
                "allowances": Decimal("0.00"),
                "deductions": Decimal("0.00"),
                "net": Decimal("0.00"),
            }
            component_cache = {}
            for candidate in candidates:
                structure_id = candidate["structure_id"]
                if structure_id not in component_cache:
                    component_cache[structure_id] = (
                        uow.payroll.list_structure_components(structure_id)
                    )
                components = [
                    {
                        "name": component["name"],
                        "component_type": component["component_type"],
                        "amount": Decimal(str(component["monthly_amount"])),
                        "account_id": component["account_id"],
                    }
                    for component in component_cache[structure_id]
                ]
                try:
                    calculation = calculate_payroll(
                        Decimal(str(candidate["salary"])),
                        candidate["attendance_days"],
                        working_days,
                        components,
                    )
                except ValueError as error:
                    raise PayrollError(
                        f"Payroll calculation failed for "
                        f"{candidate['employee_code']}: {error}"
                    ) from error
                item_id = uow.payroll.add_run_item(
                    run_id,
                    {
                        **candidate,
                        "working_days": working_days,
                        "monthly_salary": calculation.monthly_salary,
                        "base_amount": calculation.base_amount,
                        "allowance_total": calculation.allowance_total,
                        "deduction_total": calculation.deduction_total,
                        "net_amount": calculation.net_amount,
                    },
                )
                for component in calculation.components:
                    uow.payroll.add_run_item_component(item_id, component)
                totals["base"] += calculation.base_amount
                totals["allowances"] += calculation.allowance_total
                totals["deductions"] += calculation.deduction_total
                totals["net"] += calculation.net_amount
            uow.payroll.complete_run(
                run_id,
                totals["base"],
                totals["allowances"],
                totals["deductions"],
                totals["net"],
            )
            uow.audit.record(
                session.user_id, "payroll.run.create", "payroll_run", run_id
            )
        return PayrollRunResult(
            run_id,
            period_start,
            period_end,
            working_days,
            len(candidates),
            totals["base"],
            totals["allowances"],
            totals["deductions"],
            totals["net"],
            "Draft",
        )

    def list_runs(self, session: Session) -> list[dict]:
        PermissionService.require(session.permissions, P.PAYROLL_MANAGE)
        with self._uow_factory() as uow:
            return uow.payroll.list_runs()

    def list_run_items(self, session: Session, run_id: int) -> list[dict]:
        PermissionService.require(session.permissions, P.PAYROLL_MANAGE)
        with self._uow_factory() as uow:
            return uow.payroll.list_run_items(run_id)

    def get_payslip(self, session: Session, item_id: int) -> dict:
        PermissionService.require(session.permissions, P.PAYROLL_MANAGE)
        with self._uow_factory() as uow:
            payslip = uow.payroll.get_payslip(item_id)
            if payslip is None:
                raise PayrollError("Payslip not found.")
            payslip["components"] = uow.payroll.list_run_item_components(item_id)
            return payslip

    def post_run(self, session: Session, run_id: int) -> int:
        PermissionService.require(session.permissions, P.PAYROLL_MANAGE)
        self._validate_account_id(run_id, "payroll run")
        with self._uow_factory() as uow:
            run = uow.payroll.get_run(run_id, lock=True)
            if run is None:
                raise PayrollError("Payroll run not found.")
            if run["status"] != "Draft":
                raise PayrollError("Only a draft payroll run can be posted.")

            debits = defaultdict(lambda: Decimal("0.00"))
            credits = defaultdict(lambda: Decimal("0.00"))
            for item in uow.payroll.list_run_items(run_id):
                debits[item["base_expense_account_id"]] += item["base_amount"]
                credits[item["payable_account_id"]] += item["net_amount"]
                for component in uow.payroll.list_run_item_components(item["id"]):
                    target = (
                        debits
                        if component["component_type"] == "Allowance"
                        else credits
                    )
                    target[component["account_id"]] += component["amount"]

            total_debit = sum(debits.values(), Decimal("0.00"))
            total_credit = sum(credits.values(), Decimal("0.00"))
            if total_debit <= 0 or total_debit != total_credit:
                raise PayrollError(
                    "Payroll must contain a positive, balanced amount before posting."
                )
            lines = [
                {
                    "account_id": account_id,
                    "debit": amount,
                    "credit": Decimal("0.00"),
                    "description": "Payroll salary and allowances",
                }
                for account_id, amount in sorted(debits.items())
                if amount > 0
            ] + [
                {
                    "account_id": account_id,
                    "debit": Decimal("0.00"),
                    "credit": amount,
                    "description": "Payroll deductions and net payable",
                }
                for account_id, amount in sorted(credits.items())
                if amount > 0
            ]
            voucher_service = VoucherService(
                lambda: UnitOfWork(connection=uow.connection)
            )
            voucher_id = voucher_service.create_draft(
                session,
                run["period_end"],
                f"Payroll for {run['period_start']:%B %Y}",
                lines,
                voucher_type="Journal",
                reference_no=f"PAYROLL-{run_id}",
            )
            voucher_service.submit(session, voucher_id)
            voucher_service.approve(session, voucher_id)
            voucher_service.post(session, voucher_id)
            uow.payroll.mark_posted(run_id, voucher_id)
            uow.audit.record(
                session.user_id, "payroll.run.post", "payroll_run", run_id
            )
        return voucher_id

    @staticmethod
    def _validate_account_id(value, label: str) -> None:
        if (
            not isinstance(value, int)
            or isinstance(value, bool)
            or value < 1
        ):
            raise PayrollError(f"Choose a valid {label}.")

    @classmethod
    def _normalize_components(cls, components: list[dict]) -> list[dict]:
        if not isinstance(components, list):
            raise PayrollError("Salary components must be a list.")
        if len(components) > 50:
            raise PayrollError("A salary structure can contain at most 50 components.")
        normalized = []
        names = set()
        for component in components:
            if not isinstance(component, dict):
                raise PayrollError("A salary component is invalid.")
            name = component.get("name")
            component_type = component.get("component_type")
            if not isinstance(name, str) or not name.strip() or len(name.strip()) > 100:
                raise PayrollError("Each salary component needs a name of at most 100 characters.")
            key = name.strip().casefold()
            if key in names:
                raise PayrollError("Salary component names must be unique.")
            if component_type not in {"Allowance", "Deduction"}:
                raise PayrollError("Choose Allowance or Deduction for each component.")
            try:
                amount = Decimal(str(component.get("amount")))
            except (InvalidOperation, TypeError, ValueError):
                raise PayrollError("Salary component amount must be a valid decimal.") from None
            if not amount.is_finite() or amount <= 0:
                raise PayrollError("Salary component amount must be finite and positive.")
            if amount > _MAX_COMPONENT_AMOUNT:
                raise PayrollError("Salary component amount exceeds the supported maximum.")
            try:
                precise_amount = amount.quantize(_CENT)
            except InvalidOperation:
                raise PayrollError("Salary component amount exceeds the supported precision.") from None
            if precise_amount != amount:
                raise PayrollError("Salary component amounts support two decimals.")
            account_id = component.get("account_id")
            cls._validate_account_id(account_id, "component account")
            normalized.append(
                {
                    "name": name.strip(),
                    "component_type": component_type,
                    "amount": amount,
                    "account_id": account_id,
                }
            )
            names.add(key)
        return normalized
