from datetime import date
from decimal import Decimal

from src.app.application.dto import (
    BalanceSheetItem,
    BalanceSheetReport,
    LedgerRow,
    PartySubledgerRow,
    TrialBalanceRow,
)
from src.app.application.services.permission_service import PermissionService
from src.app.application.session import Session
from src.app.domain.security import permissions as P
from src.app.infrastructure.database.unit_of_work import UnitOfWork


class ReportService:

    def __init__(self, uow_factory=UnitOfWork):
        self._uow_factory = uow_factory

    def trial_balance(
        self, session: Session, as_of: date, cost_center_id: int | None = None
    ) -> list[TrialBalanceRow]:
        PermissionService.require(session.permissions, P.REPORT_VIEW)
        with self._uow_factory() as uow:
            return [
                TrialBalanceRow(**r)
                for r in uow.reports.trial_balance(as_of, cost_center_id)
            ]

    def balance_sheet(self, session: Session, as_of: date) -> BalanceSheetReport:
        PermissionService.require(session.permissions, P.REPORT_VIEW)
        with self._uow_factory() as uow:
            accounts = uow.reports.balance_sheet_accounts(as_of)

        assets = []
        liabilities = []
        capital = []
        current_earnings = Decimal("0.00")
        for account in accounts:
            net_balance = Decimal(account["net_balance"])
            if net_balance == 0:
                continue
            account_type = account["type"]
            if account_type == "Asset":
                subgroup = (
                    "NON-CURRENT / FIXED ASSETS"
                    if account["header_code"] == "ASSET_FIXED"
                    else "CURRENT ASSETS (CASH & BANK)"
                )
                assets.append(
                    BalanceSheetItem(
                        subgroup, account["code"], account["name"], net_balance
                    )
                )
            elif account_type == "Liability":
                liabilities.append(
                    BalanceSheetItem(
                        "NON-CURRENT / CURRENT LIABILITIES",
                        account["code"],
                        account["name"],
                        -net_balance,
                    )
                )
            elif account_type == "Equity":
                capital.append(
                    BalanceSheetItem(
                        "CAPITAL & RESERVES",
                        account["code"],
                        account["name"],
                        -net_balance,
                    )
                )
            elif account_type in {"Income", "Expense"}:
                current_earnings -= net_balance

        total_assets = sum(
            (item.amount for item in assets), Decimal("0.00")
        )
        total_liabilities_and_capital = (
            sum((item.amount for item in liabilities), Decimal("0.00"))
            + sum((item.amount for item in capital), Decimal("0.00"))
            + current_earnings
        )
        return BalanceSheetReport(
            as_of,
            assets,
            capital + liabilities,
            current_earnings,
            total_assets,
            total_liabilities_and_capital,
        )

    def account_ledger(self, session: Session, account_id: int,
                       date_from: date, date_to: date,
                       cost_center_id: int | None = None) -> list[LedgerRow]:
        PermissionService.require(session.permissions, P.REPORT_VIEW)
        with self._uow_factory() as uow:
            opening = uow.reports.ledger_opening(
                account_id, date_from, cost_center_id
            )
            rows = uow.reports.ledger_rows(
                account_id, date_from, date_to, cost_center_id
            )
        balance = Decimal(opening)
        result = [
            LedgerRow(
                entry_date=None,
                voucher_no="",
                narration="Opening balance",
                debit=Decimal("0.00"),
                credit=Decimal("0.00"),
                balance=balance,
                cheque_no="",
                cheque_date=None,
                party_name="",
            )
        ]
        for r in rows:
            balance += r["debit"] - r["credit"]
            prefix = "Reversal of: " if r["kind"] == "Reversal" else ""
            result.append(
                LedgerRow(
                    entry_date=r["entry_date"],
                    voucher_no=r["voucher_no"],
                    narration=prefix + (r["narration"] or ""),
                    debit=r["debit"],
                    credit=r["credit"],
                    balance=balance,
                    cheque_no=r.get("cheque_no") or "",
                    cheque_date=r.get("cheque_date"),
                    party_name=r.get("party_name") or "",
                )
            )
        return result

    def customer_subledger(
        self, session: Session, as_of: date
    ) -> list[PartySubledgerRow]:
        PermissionService.require(session.permissions, P.REPORT_VIEW)
        with self._uow_factory() as uow:
            return [
                PartySubledgerRow(**row)
                for row in uow.reports.customer_subledger(as_of)
            ]

    def supplier_subledger(
        self, session: Session, as_of: date
    ) -> list[PartySubledgerRow]:
        PermissionService.require(session.permissions, P.REPORT_VIEW)
        with self._uow_factory() as uow:
            return [
                PartySubledgerRow(**row)
                for row in uow.reports.supplier_subledger(as_of)
            ]
