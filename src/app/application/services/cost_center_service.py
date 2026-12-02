from src.app.application.services.permission_service import (
    PermissionDenied,
    PermissionService,
)
from src.app.application.session import Session
from src.app.domain.security import permissions as P
from src.app.infrastructure.database.unit_of_work import UnitOfWork


class CostCenterError(ValueError):
    pass


class CostCenterService:
    def __init__(self, uow_factory=UnitOfWork):
        self._uow_factory = uow_factory

    def list_active(self, session: Session) -> list[dict]:
        if not any(
            session.has(permission)
            for permission in (
                P.ACCOUNT_VIEW,
                P.REPORT_VIEW,
                P.VOUCHER_CREATE,
                P.COST_CENTER_MANAGE,
            )
        ):
            raise PermissionDenied("Missing permission to view cost centers.")
        with self._uow_factory() as uow:
            return uow.cost_centers.list_active()

    def create(self, session: Session, code: str, name: str) -> int:
        PermissionService.require(session.permissions, P.COST_CENTER_MANAGE)
        code = (code or "").strip()
        name = (name or "").strip()
        if not code or not name:
            raise CostCenterError("Cost center code and name are required.")
        with self._uow_factory() as uow:
            cost_center_id = uow.cost_centers.insert(code, name)
            uow.audit.record(
                session.user_id,
                "cost_center.create",
                "cost_center",
                cost_center_id,
            )
        return cost_center_id
