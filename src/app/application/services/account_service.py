from datetime import date
from decimal import Decimal, InvalidOperation

from src.app.application.dto import AccountHeaderRow, AccountRow
from src.app.application.services.permission_service import (
    PermissionDenied,
    PermissionService,
)
from src.app.application.session import Session
from src.app.domain.accounting.chart import ACCOUNT_TYPES, normal_balance_for
from src.app.domain.accounting.money import to_decimal
from src.app.domain.security import permissions as P
from src.app.infrastructure.database.unit_of_work import UnitOfWork


class AccountError(Exception):
    pass


class AccountService:

    def __init__(self, uow_factory=UnitOfWork):
        self._uow_factory = uow_factory

    def list_accounts(self, session: Session, active_only: bool = True) -> list[AccountRow]:
        # Voucher entry and reporting also need the list, not only chart admins
        if not any(session.has(c) for c in (P.ACCOUNT_VIEW, P.REPORT_VIEW, P.VOUCHER_CREATE)):
            raise PermissionDenied(f"Missing permission: {P.ACCOUNT_VIEW}")
        with self._uow_factory() as uow:
            return [AccountRow(**r) for r in uow.accounts.list_all(active_only)]

    def list_headers(self, session: Session) -> list[AccountHeaderRow]:
        if not any(
            session.has(c) for c in (P.ACCOUNT_VIEW, P.ACCOUNT_MANAGE)
        ):
            raise PermissionDenied(f"Missing permission: {P.ACCOUNT_VIEW}")
        with self._uow_factory() as uow:
            return [AccountHeaderRow(**r) for r in uow.accounts.list_headers()]

    def create_account(
        self, session: Session, code: str, name: str, account_type: str,
        header_id: int | None = None,
        opening_balance=Decimal("0.00"),
        opening_balance_date: date | None = None,
    ) -> int:
        PermissionService.require(session.permissions, P.ACCOUNT_MANAGE)
        code, name = (code or "").strip(), (name or "").strip()
        if not code or not name:
            raise AccountError("Account code and name are required")
        if account_type not in ACCOUNT_TYPES:
            raise AccountError("Choose a valid account type")
        amount = self._opening_amount(opening_balance)
        if opening_balance_date is not None and not isinstance(
            opening_balance_date, date
        ):
            raise AccountError("Opening balance date must be a valid date")
        with self._uow_factory() as uow:
            if uow.accounts.code_exists(code):
                raise AccountError(f"Account code {code} already exists")
            selected_header = (
                header_id
                if header_id is not None
                else uow.accounts.default_header_id(account_type)
            )
            if selected_header is None:
                raise AccountError("Choose a valid account header")
            if uow.accounts.header_type(selected_header) != account_type:
                raise AccountError("Account header must match the account type")
            account_id = uow.accounts.insert(code, name, account_type,
                                             normal_balance_for(account_type),
                                             selected_header, amount,
                                             opening_balance_date or date.today())
            uow.audit.record(session.user_id, "account.create", "account", account_id)
        return account_id

    def set_opening_balance(
        self,
        session: Session,
        account_id: int,
        opening_balance,
        effective_date: date,
    ) -> None:
        PermissionService.require(session.permissions, P.ACCOUNT_MANAGE)
        if not isinstance(effective_date, date):
            raise AccountError("Opening balance date must be a valid date")
        amount = self._opening_amount(opening_balance)
        with self._uow_factory() as uow:
            if not uow.accounts.update_opening_balance(
                account_id, amount, effective_date
            ):
                raise AccountError("Account not found")
            uow.audit.record(
                session.user_id,
                "account.opening_balance.update",
                "account",
                account_id,
            )

    @staticmethod
    def _opening_amount(value) -> Decimal:
        try:
            amount = to_decimal(value)
        except (TypeError, ValueError, ArithmeticError, InvalidOperation):
            raise AccountError(
                "Opening balance must be a finite amount with at most two decimals"
            ) from None
        if not amount.is_finite():
            raise AccountError("Opening balance must be a finite amount")
        return amount
    