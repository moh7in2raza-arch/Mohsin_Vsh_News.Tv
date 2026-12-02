from decimal import Decimal, InvalidOperation

from src.app.application.services.permission_service import (
    PermissionDenied,
    PermissionService,
)
from src.app.application.session import Session
from src.app.domain.security import permissions as P
from src.app.infrastructure.database.unit_of_work import UnitOfWork


class TaxCodeError(ValueError):
    pass


class TaxCodeService:
    def __init__(self, uow_factory=UnitOfWork):
        self._uow_factory = uow_factory

    def list_active(self, session: Session, tax_type=None) -> list[dict]:
        if not any(
            session.has(permission)
            for permission in (
                P.TAX_CODE_MANAGE, P.VOUCHER_CREATE, P.REPORT_VIEW
            )
        ):
            raise PermissionDenied("Missing permission to view tax codes.")
        if tax_type is not None and tax_type not in {"Sales", "Purchase"}:
            raise TaxCodeError("Choose a valid tax type.")
        with self._uow_factory() as uow:
            return uow.tax_codes.list_active(tax_type)

    def create(
        self, session: Session, code: str, name: str, tax_type: str,
        rate, account_id: int,
    ) -> int:
        PermissionService.require(session.permissions, P.TAX_CODE_MANAGE)
        code = (code or "").strip()
        name = (name or "").strip()
        if not code or not name:
            raise TaxCodeError("Tax code and name are required.")
        if tax_type not in {"Sales", "Purchase"}:
            raise TaxCodeError("Choose Sales or Purchase tax.")
        normalized_rate = self._rate(rate)
        if not isinstance(account_id, int) or isinstance(account_id, bool):
            raise TaxCodeError("Choose an active tax account.")
        with self._uow_factory() as uow:
            if uow.tax_codes.code_exists(code):
                raise TaxCodeError(f"Tax code {code} already exists.")
            account = uow.accounts.posting_details({account_id}).get(account_id)
            expected_type = "Liability" if tax_type == "Sales" else "Asset"
            if account is None or account["type"] != expected_type:
                raise TaxCodeError(
                    f"{tax_type} tax must use an active {expected_type.lower()} account."
                )
            tax_code_id = uow.tax_codes.insert(
                code, name, tax_type, normalized_rate, account_id
            )
            uow.audit.record(
                session.user_id, "tax_code.create", "tax_code", tax_code_id
            )
        return tax_code_id

    @staticmethod
    def _rate(value) -> Decimal:
        if isinstance(value, float):
            raise TaxCodeError("Tax rate must be a finite percentage.")
        try:
            rate = Decimal(value)
        except (TypeError, ValueError, ArithmeticError, InvalidOperation):
            raise TaxCodeError("Tax rate must be a finite percentage.") from None
        if (
            not rate.is_finite()
            or rate < 0
            or rate > 100
            or rate.as_tuple().exponent < -4
        ):
            raise TaxCodeError(
                "Tax rate must be between 0 and 100 with at most four decimals."
            )
        return rate
