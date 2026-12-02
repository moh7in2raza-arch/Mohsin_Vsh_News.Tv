from __future__ import annotations

from src.app.application.services.permission_service import PermissionService
from src.app.application.session import Session
from src.app.domain.hr.employee import Employee
from src.app.domain.security import permissions as P
from src.app.infrastructure.database.unit_of_work import UnitOfWork

MASKED_CNIC = "*****-*******-*"
MASKED_SALARY = "***"

class EmployeeService:
    def __init__(self, uow_factory=UnitOfWork):
        self._uow_factory = uow_factory

    def create_employee(self, session: Session, employee: Employee) -> Employee:
        PermissionService.require(session.permissions, P.EMPLOYEE_MANAGE)
        employee.validate()
        with self._uow_factory() as uow:
            employee_id = uow.employees.add(employee)
            uow.audit.record(
                session.user_id, "employee.create", "employee", employee_id
            )
        return employee

    def update_employee(self, session: Session, employee: Employee) -> Employee:
        PermissionService.require(session.permissions, P.EMPLOYEE_MANAGE)
        employee.validate()
        with self._uow_factory() as uow:
            uow.employees.update(employee)
            uow.audit.record(
                session.user_id, "employee.update", "employee", employee.employee_id
            )
        return employee

    def delete_employee(self, session: Session, employee_id: str) -> None:
        PermissionService.require(session.permissions, P.EMPLOYEE_MANAGE)
        with self._uow_factory() as uow:
            uow.employees.delete(employee_id)
            uow.audit.record(
                session.user_id, "employee.delete", "employee", employee_id
            )

    def get_employee(self, session: Session, employee_id: str) -> Employee | None:
        PermissionService.require(session.permissions, P.EMPLOYEE_VIEW)
        PermissionService.require(session.permissions, P.EMPLOYEE_SENSITIVE_VIEW)
        with self._uow_factory() as uow:
            return uow.employees.get(employee_id)

    def list_employees(
        self, session: Session, for_export: bool = False
    ) -> list[dict]:
        PermissionService.require(session.permissions, P.EMPLOYEE_VIEW)
        show_sensitive = session.has(P.EMPLOYEE_SENSITIVE_VIEW) and (
            not for_export or session.has(P.EMPLOYEE_SENSITIVE_EXPORT)
        )
        with self._uow_factory() as uow:
            employees = uow.employees.list_all()
        if show_sensitive:
            return employees
        return [
            {
                **employee,
                "cnic": MASKED_CNIC,
                "salary": MASKED_SALARY,
            }
            for employee in employees
        ]

    def employee_exists(self, session: Session, employee_id: str) -> bool:
        PermissionService.require(session.permissions, P.EMPLOYEE_MANAGE)
        with self._uow_factory() as uow:
            return uow.employees.get(employee_id) is not None
    