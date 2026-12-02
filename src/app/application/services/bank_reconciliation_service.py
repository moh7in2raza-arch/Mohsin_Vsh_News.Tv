from datetime import date
from decimal import Decimal, InvalidOperation

import psycopg

from src.app.application.dto import (
    BankAccountRow,
    BankBookLineRow,
    BankReconciliationRow,
    BankStatementRow,
)
from src.app.application.services.permission_service import PermissionService
from src.app.application.session import Session
from src.app.domain.accounting.money import to_decimal
from src.app.domain.security import permissions as P
from src.app.infrastructure.database.unit_of_work import UnitOfWork


class BankReconciliationError(ValueError):
    pass


class BankReconciliationService:
    def __init__(self, uow_factory=UnitOfWork):
        self._uow_factory = uow_factory

    def list_bank_accounts(self, session: Session) -> list[BankAccountRow]:
        PermissionService.require(session.permissions, P.REPORT_VIEW)
        with self._uow_factory() as uow:
            return [
                BankAccountRow(**row)
                for row in uow.bank_reconciliation.bank_accounts()
            ]

    def add_statement_line(
        self,
        session: Session,
        account_id: int,
        statement_date: date,
        description: str,
        amount,
        reference: str = "",
    ) -> int:
        PermissionService.require(
            session.permissions, P.BANK_RECONCILE_MANAGE
        )
        if not isinstance(account_id, int) or isinstance(account_id, bool):
            raise BankReconciliationError("Choose an active bank account.")
        if type(statement_date) is not date:
            raise BankReconciliationError("Statement date is required.")
        description = (description or "").strip()
        reference = (reference or "").strip()
        if not description or len(description) > 255:
            raise BankReconciliationError(
                "Statement description is required and must be at most 255 characters."
            )
        if len(reference) > 100:
            raise BankReconciliationError(
                "Bank reference must be at most 100 characters."
            )
        normalized_amount = self._amount(amount)
        try:
            with self._uow_factory() as uow:
                if not uow.bank_reconciliation.is_active_bank_account(account_id):
                    raise BankReconciliationError("Choose an active bank account.")
                statement_id = uow.bank_reconciliation.insert_statement_line(
                    account_id,
                    statement_date,
                    reference,
                    description,
                    normalized_amount,
                    session.user_id,
                )
                uow.audit.record(
                    session.user_id,
                    "bank_reconciliation.statement.create",
                    "bank_statement_line",
                    statement_id,
                )
        except psycopg.errors.UniqueViolation:
            raise BankReconciliationError(
                "That bank reference already exists for this account."
            ) from None
        return statement_id

    def match(
        self, session: Session, statement_id: int, journal_line_id: int
    ) -> None:
        PermissionService.require(
            session.permissions, P.BANK_RECONCILE_MANAGE
        )
        if not all(
            isinstance(value, int) and not isinstance(value, bool) and value > 0
            for value in (statement_id, journal_line_id)
        ):
            raise BankReconciliationError("Choose a statement and book line.")
        try:
            with self._uow_factory() as uow:
                repository = uow.bank_reconciliation
                statement = repository.statement_for_match(statement_id)
                if statement is None:
                    raise BankReconciliationError("Statement line not found.")
                if statement["is_reconciled"]:
                    raise BankReconciliationError(
                        "This statement line is already reconciled."
                    )
                book_line = repository.book_line_for_match(journal_line_id)
                if (
                    book_line is None
                    or not book_line["is_active"]
                    or book_line["header_code"] != "ASSET_CASH"
                ):
                    raise BankReconciliationError(
                        "Choose an active bank journal line."
                    )
                if book_line["account_id"] != statement["account_id"]:
                    raise BankReconciliationError(
                        "Statement and journal lines must use the same bank account."
                    )
                if repository.is_journal_line_reconciled(journal_line_id):
                    raise BankReconciliationError(
                        "This journal line is already reconciled."
                    )
                book_amount = book_line["debit"] - book_line["credit"]
                if book_amount != statement["amount"]:
                    raise BankReconciliationError(
                        "Statement amount must equal the signed bank journal amount."
                    )
                repository.match_statement_line(
                    statement_id, journal_line_id, session.user_id
                )
                uow.audit.record(
                    session.user_id,
                    "bank_reconciliation.match",
                    "bank_statement_line",
                    statement_id,
                )
        except psycopg.errors.UniqueViolation:
            raise BankReconciliationError(
                "This journal line has already been reconciled."
            ) from None

    def unmatch(self, session: Session, statement_id: int) -> None:
        PermissionService.require(
            session.permissions, P.BANK_RECONCILE_MANAGE
        )
        if not isinstance(statement_id, int) or isinstance(statement_id, bool):
            raise BankReconciliationError("Choose a statement line.")
        with self._uow_factory() as uow:
            repository = uow.bank_reconciliation
            statement = repository.statement_for_match(statement_id)
            if statement is None:
                raise BankReconciliationError("Statement line not found.")
            if not statement["is_reconciled"]:
                raise BankReconciliationError(
                    "This statement line is not reconciled."
                )
            repository.unmatch_statement_line(statement_id)
            uow.audit.record(
                session.user_id,
                "bank_reconciliation.unmatch",
                "bank_statement_line",
                statement_id,
            )

    def statement_lines(
        self, session: Session, account_id: int, date_from: date, date_to: date
    ) -> list[BankStatementRow]:
        self._validate_query(session, account_id, date_from, date_to)
        with self._uow_factory() as uow:
            self._require_bank_account(uow, account_id)
            return [
                BankStatementRow(**row)
                for row in uow.bank_reconciliation.list_statement_lines(
                    account_id, date_from, date_to
                )
            ]

    def unmatched_book_lines(
        self, session: Session, account_id: int, date_from: date, date_to: date
    ) -> list[BankBookLineRow]:
        self._validate_query(session, account_id, date_from, date_to)
        with self._uow_factory() as uow:
            self._require_bank_account(uow, account_id)
            return [
                BankBookLineRow(**row)
                for row in uow.bank_reconciliation.unmatched_book_lines(
                    account_id, date_from, date_to
                )
            ]

    def report(
        self, session: Session, account_id: int, date_from: date, date_to: date
    ) -> list[BankReconciliationRow]:
        self._validate_query(session, account_id, date_from, date_to)
        with self._uow_factory() as uow:
            self._require_bank_account(uow, account_id)
            return [
                BankReconciliationRow(**row)
                for row in uow.bank_reconciliation.report_rows(
                    account_id, date_from, date_to
                )
            ]

    @staticmethod
    def _validate_query(session, account_id, date_from, date_to) -> None:
        PermissionService.require(session.permissions, P.REPORT_VIEW)
        if not isinstance(account_id, int) or isinstance(account_id, bool):
            raise BankReconciliationError("Choose an active bank account.")
        if type(date_from) is not date or type(date_to) is not date:
            raise BankReconciliationError("Choose a valid date range.")
        if date_from > date_to:
            raise BankReconciliationError("Start date must not be after end date.")

    @staticmethod
    def _require_bank_account(uow, account_id) -> None:
        if not uow.bank_reconciliation.is_active_bank_account(account_id):
            raise BankReconciliationError("Choose an active bank account.")

    @staticmethod
    def _amount(value) -> Decimal:
        if isinstance(value, float):
            raise BankReconciliationError(
                "Statement amount must be a finite nonzero amount."
            )
        try:
            amount = Decimal(str(value))
            if (
                not amount.is_finite()
                or amount == 0
                or amount.quantize(Decimal("0.01")) != amount
            ):
                raise BankReconciliationError(
                    "Statement amount must be a finite nonzero amount with at most two decimals."
                )
            amount = to_decimal(amount)
        except (TypeError, ArithmeticError, InvalidOperation):
            raise BankReconciliationError(
                "Statement amount must be a finite nonzero amount."
            ) from None
        if amount.copy_abs().adjusted() >= 16:
            raise BankReconciliationError(
                "Statement amount exceeds supported precision."
            )
        return amount
