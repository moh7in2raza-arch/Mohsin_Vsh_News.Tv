from src.app.application.services.permission_service import (
    PermissionDenied,
    PermissionService,
)
from src.app.application.session import Session
from src.app.domain.security import permissions as P
from src.app.infrastructure.database.unit_of_work import UnitOfWork


class PartyError(ValueError):
    pass


class PartyService:
    def __init__(self, uow_factory=UnitOfWork):
        self._uow_factory = uow_factory

    def list_customers(self, session: Session) -> list[dict]:
        return self._list(session, "customer")

    def list_suppliers(self, session: Session) -> list[dict]:
        return self._list(session, "supplier")

    def create_customer(
        self, session: Session, code: str, name: str,
        phone: str = "", email: str = "",
    ) -> int:
        return self._create(session, "customer", code, name, phone, email)

    def create_supplier(
        self, session: Session, code: str, name: str,
        phone: str = "", email: str = "",
    ) -> int:
        return self._create(session, "supplier", code, name, phone, email)

    def get_active(self, session: Session, party_type: str, party_id: int):
        if party_type not in {"customer", "supplier"}:
            raise PartyError("Choose a valid party type")
        if not any(
            session.has(permission)
            for permission in (
                P.ACCOUNT_VIEW, P.REPORT_VIEW, P.VOUCHER_CREATE, P.ACCOUNT_MANAGE
            )
        ):
            raise PermissionDenied("Missing permission to view parties.")
        with self._uow_factory() as uow:
            party = uow.parties.get_active(party_type, party_id)
        if party is None:
            raise PartyError(f"Unknown or inactive {party_type}")
        return party

    def _list(self, session: Session, party_type: str) -> list[dict]:
        if not any(
            session.has(permission)
            for permission in (
                P.ACCOUNT_VIEW, P.REPORT_VIEW, P.VOUCHER_CREATE, P.ACCOUNT_MANAGE
            )
        ):
            raise PermissionDenied("Missing permission to view parties.")
        with self._uow_factory() as uow:
            return uow.parties.list_active(party_type)

    def _create(
        self, session, party_type, code, name, phone, email
    ) -> int:
        PermissionService.require(session.permissions, P.ACCOUNT_MANAGE)
        code = (code or "").strip()
        name = (name or "").strip()
        phone = (phone or "").strip()
        email = (email or "").strip()
        if not code or not name:
            raise PartyError("Party code and name are required.")
        if email and ("@" not in email or email.startswith("@") or email.endswith("@")):
            raise PartyError("Enter a valid email address.")
        with self._uow_factory() as uow:
            if uow.parties.code_exists(party_type, code):
                raise PartyError(f"{party_type.capitalize()} code {code} already exists.")
            party_id = uow.parties.insert(
                party_type, code, name, phone, email
            )
            uow.audit.record(
                session.user_id,
                f"{party_type}.create",
                party_type,
                party_id,
            )
        return party_id
