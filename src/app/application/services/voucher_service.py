from datetime import date
from decimal import Decimal, InvalidOperation
from types import SimpleNamespace

from src.app.application.dto import VoucherDetail, VoucherLineRow, VoucherRow
from src.app.application.services.permission_service import PermissionService
from src.app.application.services.posting_service import PostingError, PostingService
from src.app.application.session import Session
from src.app.domain.accounting.journal import (
    JournalError,
    JournalLine,
    make_line,
    reverse_lines,
    totals,
    validate_balanced,
)
from src.app.domain.accounting.money import to_decimal
from src.app.domain.accounting.voucher_types import VOUCHER_TYPES
from src.app.domain.security import permissions as P
from src.app.domain.workflow import can_transition
from src.app.infrastructure.database.unit_of_work import UnitOfWork


class VoucherError(Exception):
    pass


class VoucherService:
    """Enforces permissions and coordinates voucher workflows. Every operation
    runs in ONE transaction together with its audit record (ADR-0001 s.4)."""

    def __init__(self, uow_factory=UnitOfWork):
        self._uow_factory = uow_factory

    # ---- pure rule (kept: used by tests and by the UI via can_transition) ----
    def transition(self, current_status: str, new_status: str):
        if not can_transition(current_status, new_status):
            raise VoucherError(f"Cannot move from {current_status} to {new_status}")
        return new_status

    # ---- queries ----
    def list_vouchers(
        self, session: Session, status: str | None = None,
        query: str | None = None,
    ) -> list[VoucherRow]:
        PermissionService.require(session.permissions, P.VOUCHER_VIEW)
        with self._uow_factory() as uow:
            normalized_query = (query or "").strip() or None
            return [
                VoucherRow(**r)
                for r in uow.vouchers.list_headers(status, normalized_query)
            ]

    def get_voucher(self, session: Session, voucher_id: int) -> VoucherDetail:
        PermissionService.require(session.permissions, P.VOUCHER_VIEW)
        with self._uow_factory() as uow:
            header = uow.vouchers.get_header(voucher_id)
            if header is None:
                raise VoucherError("Voucher not found")
            lines = [VoucherLineRow(**r) for r in uow.vouchers.get_lines(voucher_id)]
        return VoucherDetail(VoucherRow(**header), lines)

    # ---- commands ----
    def create_draft(self, session: Session, voucher_date: date,
                     narration: str, lines: list[dict], party_name: str = "",
                     cheque_no: str = "", cheque_date: date | None = None,
                     voucher_type: str = "Journal", reference_no: str = "",
                     customer_id: int | None = None,
                     supplier_id: int | None = None,
                     tax_code_id: int | None = None) -> int:
        PermissionService.require(session.permissions, P.VOUCHER_CREATE)
        if not isinstance(voucher_date, date):
            raise VoucherError("Voucher date is required")
        if cheque_date is not None and not isinstance(cheque_date, date):
            raise VoucherError("Cheque date must be a valid date")
        if voucher_type not in VOUCHER_TYPES:
            raise VoucherError("Choose a valid voucher type")
        try:
            journal_lines, persisted_lines = self._prepare_lines(lines)
            validate_balanced(journal_lines)
        except JournalError as ex:
            raise VoucherError(str(ex)) from None
        except (TypeError, ValueError, KeyError, ArithmeticError):
            raise VoucherError("Invalid account or amount on a voucher line") from None

        with self._uow_factory() as uow:
            if not uow.vouchers.is_period_open(voucher_date, lock=True):
                raise VoucherError("Voucher date is outside an open financial year")
            usable = uow.accounts.usable_ids({l.account_id for l in journal_lines})
            if any(l.account_id not in usable for l in journal_lines):
                raise VoucherError("A voucher line uses an unknown or inactive account")
            cost_center_ids = {
                line.cost_center_id
                for line in journal_lines
                if line.cost_center_id is not None
            }
            if cost_center_ids and (
                uow.cost_centers.active_ids(cost_center_ids) != cost_center_ids
            ):
                raise VoucherError("A voucher line uses an unknown or inactive cost center")
            account_details = uow.accounts.posting_details(
                {line.account_id for line in journal_lines}
            )
            party_name = self._resolve_party(
                uow, voucher_type, customer_id, supplier_id, party_name
            )
            self._validate_quantity_lines(
                voucher_type, journal_lines, persisted_lines, account_details
            )
            self._validate_voucher_type(
                voucher_type, journal_lines, account_details, party_name,
                reference_no,
            )
            tax_amount = self._apply_tax(
                uow, voucher_type, tax_code_id, journal_lines,
                persisted_lines, account_details,
            )
            try:
                validate_balanced(journal_lines)
            except JournalError as ex:
                raise VoucherError(str(ex)) from None
            number = uow.vouchers.next_voucher_no(voucher_date.year, voucher_type)
            voucher_id = uow.vouchers.insert_header(
                number,
                voucher_date,
                (narration or "").strip() or None,
                session.user_id,
                (party_name or "").strip(),
                (cheque_no or "").strip(),
                cheque_date,
                voucher_type,
                (reference_no or "").strip(),
                customer_id,
                supplier_id,
                tax_code_id,
                tax_amount,
            )
            uow.vouchers.insert_lines(voucher_id, persisted_lines)
            uow.audit.record(session.user_id, "voucher.create", "voucher", voucher_id)
        return voucher_id

    def update_draft(
        self, session: Session, voucher_id: int, voucher_date: date,
        narration: str, lines: list[dict], party_name: str = "",
        cheque_no: str = "", cheque_date: date | None = None,
        voucher_type: str | None = None, reference_no: str = "",
        customer_id: int | None = None, supplier_id: int | None = None,
        tax_code_id: int | None = None,
    ) -> None:
        PermissionService.require(session.permissions, P.VOUCHER_EDIT_DRAFT)
        if not isinstance(voucher_date, date):
            raise VoucherError("Voucher date is required")
        if cheque_date is not None and not isinstance(cheque_date, date):
            raise VoucherError("Cheque date must be a valid date")
        if voucher_type is not None and voucher_type not in VOUCHER_TYPES:
            raise VoucherError("Choose a valid voucher type")
        try:
            journal_lines, persisted_lines = self._prepare_lines(lines)
            validate_balanced(journal_lines)
        except JournalError as ex:
            raise VoucherError(str(ex)) from None
        except (TypeError, ValueError, KeyError, ArithmeticError):
            raise VoucherError("Invalid account or amount on a voucher line") from None

        with self._uow_factory() as uow:
            header = uow.vouchers.get_header(voucher_id, lock=True)
            if header is None:
                raise VoucherError("Voucher not found")
            if header["status"] != "Draft":
                raise VoucherError("Only draft vouchers can be edited")
            if voucher_type is not None and voucher_type != header["voucher_type"]:
                raise VoucherError("Voucher type cannot be changed after creation")
            if not uow.vouchers.is_period_open(voucher_date, lock=True):
                raise VoucherError("Voucher date is outside an open financial year")
            usable = uow.accounts.usable_ids({line.account_id for line in journal_lines})
            if any(line.account_id not in usable for line in journal_lines):
                raise VoucherError("A voucher line uses an unknown or inactive account")
            cost_center_ids = {
                line.cost_center_id
                for line in journal_lines
                if line.cost_center_id is not None
            }
            if cost_center_ids and (
                uow.cost_centers.active_ids(cost_center_ids) != cost_center_ids
            ):
                raise VoucherError("A voucher line uses an unknown or inactive cost center")
            account_details = uow.accounts.posting_details(
                {line.account_id for line in journal_lines}
            )
            party_name = self._resolve_party(
                uow,
                header["voucher_type"],
                customer_id,
                supplier_id,
                party_name,
                allow_legacy=True,
            )
            self._validate_quantity_lines(
                header["voucher_type"], journal_lines, persisted_lines,
                account_details,
            )
            self._validate_voucher_type(
                header["voucher_type"], journal_lines, account_details,
                party_name, reference_no,
            )
            tax_amount = self._apply_tax(
                uow, header["voucher_type"], tax_code_id, journal_lines,
                persisted_lines, account_details,
            )
            try:
                validate_balanced(journal_lines)
            except JournalError as ex:
                raise VoucherError(str(ex)) from None
            uow.vouchers.update_draft_header(
                voucher_id,
                voucher_date,
                (narration or "").strip() or None,
                (party_name or "").strip(),
                (cheque_no or "").strip(),
                cheque_date,
                (reference_no or "").strip(),
                customer_id,
                supplier_id,
                tax_code_id,
                tax_amount,
            )
            uow.vouchers.replace_lines(voucher_id, persisted_lines)
            uow.audit.record(
                session.user_id, "voucher.update_draft", "voucher", voucher_id
            )

    @staticmethod
    def _prepare_lines(lines):
        journal_lines = []
        persisted_lines = []
        for line in lines:
            cost_center_id = line.get("cost_center_id")
            quantity, rate, line_amount = VoucherService._quantity_values(line)
            journal_line = make_line(
                line["account_id"],
                line.get("debit", "0"),
                line.get("credit", "0"),
                cost_center_id,
            )
            journal_line = JournalLine(
                journal_line.account_id,
                journal_line.debit,
                journal_line.credit,
                journal_line.cost_center_id,
                quantity,
                rate,
                line_amount,
            )
            journal_lines.append(journal_line)
            persisted_lines.append(
                {
                    "account_id": journal_line.account_id,
                    "debit": journal_line.debit,
                    "credit": journal_line.credit,
                    "description": str(line.get("description") or "").strip() or None,
                    "cost_center_id": journal_line.cost_center_id,
                    "is_tax_line": False,
                    "tax_adjustment": Decimal("0.00"),
                    "quantity": quantity,
                    "rate": rate,
                    "line_amount": line_amount,
                }
            )
        return journal_lines, persisted_lines

    @staticmethod
    def _quantity_values(line):
        raw_quantity = line.get("quantity")
        raw_rate = line.get("rate")
        if raw_quantity in (None, "") and raw_rate in (None, ""):
            return None, None, Decimal("0.00")
        if raw_quantity in (None, "") or raw_rate in (None, ""):
            raise JournalError("Enter both quantity and rate")
        try:
            quantity = Decimal(str(raw_quantity))
            rate = Decimal(str(raw_rate))
        except (InvalidOperation, ValueError, TypeError):
            raise JournalError("Quantity and rate must be valid numbers") from None
        if (
            not quantity.is_finite()
            or not rate.is_finite()
            or quantity <= 0
            or rate < 0
            or max(-quantity.as_tuple().exponent, 0) > 4
            or max(-rate.as_tuple().exponent, 0) > 4
            or len(quantity.as_tuple().digits) + quantity.as_tuple().exponent > 14
            or len(rate.as_tuple().digits) + rate.as_tuple().exponent > 14
        ):
            raise JournalError(
                "Quantity must be positive and quantity/rate support at most four decimals"
            )
        amount = to_decimal(quantity * rate)
        if amount and amount.adjusted() >= 16:
            raise JournalError("Calculated line amount exceeds supported precision")
        supplied_amount = line.get("line_amount")
        if supplied_amount not in (None, "") and to_decimal(supplied_amount) != amount:
            raise JournalError("Line amount must equal quantity multiplied by rate")
        return quantity, rate, amount

    @staticmethod
    def _validate_quantity_lines(
        voucher_type, journal_lines, persisted_lines, account_details
    ) -> None:
        if voucher_type not in {"Sales", "Purchase"}:
            if any(line.quantity is not None for line in journal_lines):
                raise VoucherError(
                    "Quantity and rate fields are only available on Sales and Purchase"
                )
            return
        for line, persisted in zip(journal_lines, persisted_lines):
            account = account_details[line.account_id]
            is_item_line = (
                voucher_type == "Sales" and account["type"] == "Income"
            ) or (
                voucher_type == "Purchase"
                and account["type"] in {"Asset", "Expense"}
                and account["header_code"] != "LIABILITY_PAYABLES"
            )
            if is_item_line and line.quantity is None:
                raise VoucherError(
                    "Sales and Purchase item lines require quantity and rate"
                )
            if line.quantity is not None:
                posted_amount = line.debit + line.credit
                if persisted["line_amount"] != posted_amount:
                    raise VoucherError(
                        "Line amount must equal the line's debit or credit"
                    )

    @staticmethod
    def _validate_voucher_type(
        voucher_type, lines, account_details, party_name, reference_no
    ) -> None:
        cash_lines = [
            line for line in lines
            if account_details[line.account_id]["header_code"] == "ASSET_CASH"
        ]
        if voucher_type == "Payment" and not any(
            line.credit > 0 for line in cash_lines
        ):
            raise VoucherError("A payment voucher must credit a cash or bank account")
        if voucher_type == "Receipt" and not any(
            line.debit > 0 for line in cash_lines
        ):
            raise VoucherError("A receipt voucher must debit a cash or bank account")
        if voucher_type == "Contra":
            VoucherService._validate_contra(lines, account_details)
        if voucher_type == "Sales":
            if not (party_name or "").strip() or not (reference_no or "").strip():
                raise VoucherError(
                    "Sales vouchers require a customer and invoice reference"
                )
            has_receivable = any(
                line.debit > 0
                and account_details[line.account_id]["header_code"]
                == "ASSET_RECEIVABLES"
                for line in lines
            )
            has_revenue = any(
                line.credit > 0
                and account_details[line.account_id]["type"] == "Income"
                for line in lines
            )
            if not has_receivable or not has_revenue:
                raise VoucherError(
                    "Sales vouchers must debit accounts receivable and credit revenue"
                )
        if voucher_type == "Purchase":
            if not (party_name or "").strip() or not (reference_no or "").strip():
                raise VoucherError(
                    "Purchase vouchers require a supplier and invoice reference"
                )
            has_purchase = any(
                line.debit > 0
                and account_details[line.account_id]["type"] in {"Asset", "Expense"}
                for line in lines
            )
            has_settlement = any(
                line.credit > 0
                and account_details[line.account_id]["header_code"]
                == "LIABILITY_PAYABLES"
                for line in lines
            )
            if not has_purchase or not has_settlement:
                raise VoucherError(
                    "Purchase vouchers must debit an asset/expense and "
                    "credit an accounts-payable control account"
                )

    @staticmethod
    def _resolve_party(
        uow, voucher_type, customer_id, supplier_id, party_name,
        allow_legacy=False,
    ):
        if customer_id is not None and supplier_id is not None:
            raise VoucherError("A voucher cannot link both a customer and supplier")
        if voucher_type in {"Sales", "Receipt"}:
            if supplier_id is not None:
                raise VoucherError("Choose a customer for this voucher")
            if customer_id is not None:
                party = uow.parties.get_active("customer", customer_id)
                if party is None:
                    raise VoucherError("Choose an active customer")
                return party["name"]
            if voucher_type == "Sales" and not allow_legacy:
                raise VoucherError("Sales vouchers require an active customer")
        elif voucher_type in {"Purchase", "Payment"}:
            if customer_id is not None:
                raise VoucherError("Choose a supplier for this voucher")
            if supplier_id is not None:
                party = uow.parties.get_active("supplier", supplier_id)
                if party is None:
                    raise VoucherError("Choose an active supplier")
                return party["name"]
            if voucher_type == "Purchase" and not allow_legacy:
                raise VoucherError("Purchase vouchers require an active supplier")
        elif customer_id is not None or supplier_id is not None:
            raise VoucherError(
                "Only Sales/Receipt vouchers can link customers and "
                "Purchase/Payment vouchers can link suppliers"
            )
        return (party_name or "").strip()

    @staticmethod
    def _apply_tax(
        uow, voucher_type, tax_code_id, journal_lines,
        persisted_lines, account_details,
    ) -> Decimal:
        if tax_code_id is None:
            return Decimal("0.00")
        if voucher_type not in {"Sales", "Purchase"}:
            raise VoucherError("Tax codes are only available on Sales and Purchase")
        tax_code = uow.tax_codes.get_active(tax_code_id)
        if tax_code is None or tax_code["tax_type"] != voucher_type:
            raise VoucherError("Choose an active tax code for this voucher type")
        tax_account_id = tax_code["account_id"]
        tax_account = uow.accounts.posting_details({tax_account_id}).get(
            tax_account_id
        )
        expected_account_type = "Liability" if voucher_type == "Sales" else "Asset"
        if tax_account is None or tax_account["type"] != expected_account_type:
            raise VoucherError("Tax code uses an inactive or invalid tax account")

        if voucher_type == "Sales":
            base = sum(
                (
                    line.credit
                    for line in journal_lines
                    if account_details[line.account_id]["type"] == "Income"
                ),
                Decimal("0.00"),
            )
            control_header = "ASSET_RECEIVABLES"
            control_side = "debit"
            tax_side = "credit"
        else:
            base = sum(
                (
                    line.debit
                    for line in journal_lines
                    if account_details[line.account_id]["type"]
                    in {"Asset", "Expense"}
                    and account_details[line.account_id]["header_code"]
                    != "LIABILITY_PAYABLES"
                ),
                Decimal("0.00"),
            )
            control_header = "LIABILITY_PAYABLES"
            control_side = "credit"
            tax_side = "debit"

        control_indexes = [
            index
            for index, line in enumerate(journal_lines)
            if account_details[line.account_id]["header_code"] == control_header
            and getattr(line, control_side) > 0
        ]
        if len(control_indexes) != 1:
            raise VoucherError(
                "Tax calculation requires exactly one receivable/payable control line"
            )
        tax_amount = to_decimal(base * tax_code["rate"] / Decimal("100"))
        if tax_amount == 0:
            return tax_amount

        control_index = control_indexes[0]
        control_line = journal_lines[control_index]
        if control_side == "debit":
            journal_lines[control_index] = JournalLine(
                control_line.account_id,
                control_line.debit + tax_amount,
                control_line.credit,
                control_line.cost_center_id,
                control_line.quantity,
                control_line.rate,
                control_line.line_amount,
            )
            persisted_lines[control_index]["debit"] += tax_amount
            persisted_lines[control_index]["tax_adjustment"] = tax_amount
        else:
            journal_lines[control_index] = JournalLine(
                control_line.account_id,
                control_line.debit,
                control_line.credit + tax_amount,
                control_line.cost_center_id,
                control_line.quantity,
                control_line.rate,
                control_line.line_amount,
            )
            persisted_lines[control_index]["credit"] += tax_amount
            persisted_lines[control_index]["tax_adjustment"] = tax_amount

        tax_line = JournalLine(
            tax_account_id,
            tax_amount if tax_side == "debit" else Decimal("0.00"),
            tax_amount if tax_side == "credit" else Decimal("0.00"),
            control_line.cost_center_id,
            None,
            None,
            Decimal("0.00"),
        )
        journal_lines.append(tax_line)
        persisted_lines.append(
            {
                "account_id": tax_account_id,
                "debit": tax_line.debit,
                "credit": tax_line.credit,
                "description": f'{voucher_type} tax: {tax_code["code"]}',
                "cost_center_id": control_line.cost_center_id,
                "is_tax_line": True,
                "tax_adjustment": Decimal("0.00"),
                "quantity": None,
                "rate": None,
                "line_amount": Decimal("0.00"),
            }
        )
        return tax_amount

    @staticmethod
    def _validate_contra(lines, account_details) -> None:
        cash_debits = {
            line.account_id
            for line in lines
            if line.debit > 0
            and account_details[line.account_id]["header_code"] == "ASSET_CASH"
        }
        cash_credits = {
            line.account_id
            for line in lines
            if line.credit > 0
            and account_details[line.account_id]["header_code"] == "ASSET_CASH"
        }
        if not any(
            debit_id != credit_id
            for debit_id in cash_debits
            for credit_id in cash_credits
        ):
            raise VoucherError(
                "A contra voucher must debit one cash/bank account "
                "and credit a different cash/bank account"
            )

    def check(self, session: Session, voucher_id: int) -> None:
        self._move(session, voucher_id, "Checked", P.VOUCHER_CHECK, "voucher.check")

    def submit(self, session: Session, voucher_id: int) -> None:
        self._move(session, voucher_id, "Checked", P.VOUCHER_SUBMIT, "voucher.check")

    def approve(self, session: Session, voucher_id: int) -> None:
        self._move(session, voucher_id, "Approved", P.VOUCHER_APPROVE, "voucher.approve")

    def return_to_draft(self, session: Session, voucher_id: int) -> None:
        self._move(session, voucher_id, "Draft", P.VOUCHER_APPROVE, "voucher.return_to_draft")

    def post(self, session: Session, voucher_id: int) -> None:
        PermissionService.require(session.permissions, P.VOUCHER_POST)
        with self._uow_factory() as uow:
            header = self._locked(uow, voucher_id)
            lines = [JournalLine(
                r["account_id"], r["debit"], r["credit"],
                r.get("cost_center_id"), r.get("quantity"), r.get("rate"),
                r.get("line_amount", Decimal("0.00")),
            )
                     for r in uow.vouchers.get_lines(voucher_id)]
            try:
                validate_balanced(lines)
            except JournalError as ex:
                raise VoucherError(str(ex)) from None
            debits, credits = totals(lines)
            period_open = uow.vouchers.is_period_open(
                header["voucher_date"], lock=True
            ) if header["status"] == "Approved" else True
            # PostingService holds the posting rules (status, balance, period)
            try:
                PostingService.post_voucher(
                    SimpleNamespace(status=header["status"], period_closed=not period_open,
                                    debits=debits, credits=credits),
                    session.permissions,
                )
            except PostingError as ex:
                raise VoucherError(str(ex)) from ex
            self.transition(header["status"], "Posted")
            entry_id = uow.vouchers.create_journal_entry(voucher_id, session.user_id)
            uow.vouchers.insert_journal_lines(entry_id, lines)
            uow.vouchers.set_status(voucher_id, "Posted")
            uow.audit.record(session.user_id, "voucher.post", "voucher", voucher_id)

    def reverse(self, session: Session, voucher_id: int) -> None:
        PermissionService.require(session.permissions, P.VOUCHER_REVERSE)
        with self._uow_factory() as uow:
            header = self._locked(uow, voucher_id)
            self.transition(header["status"], "Reversed")
            original = uow.vouchers.find_posting_entry(voucher_id)
            if original is None:
                raise VoucherError("Posted entry not found for this voucher")
            lines = [JournalLine(
                r["account_id"], r["debit"], r["credit"],
                r.get("cost_center_id"), r.get("quantity"), r.get("rate"),
                r.get("line_amount", Decimal("0.00")),
            )
                     for r in uow.vouchers.get_journal_lines(original)]
            entry_id = uow.vouchers.create_journal_entry(
                voucher_id, session.user_id, kind="Reversal", reverses_entry_id=original
            )
            uow.vouchers.insert_journal_lines(entry_id, reverse_lines(lines))
            uow.vouchers.set_status(voucher_id, "Reversed")
            uow.audit.record(session.user_id, "voucher.reverse", "voucher", voucher_id)

    def delete_draft(self, session: Session, voucher_id: int) -> None:
        PermissionService.require(session.permissions, P.VOUCHER_DELETE_DRAFT)
        with self._uow_factory() as uow:
            header = self._locked(uow, voucher_id)
            if header["status"] != "Draft":
                raise VoucherError("Only draft vouchers can be deleted")
            uow.vouchers.delete_draft(voucher_id)
            uow.audit.record(
                session.user_id, "voucher.delete_draft", "voucher", voucher_id
            )

    # ---- helpers ----
    def _locked(self, uow, voucher_id) -> dict:
        header = uow.vouchers.get_header(voucher_id, lock=True)
        if header is None:
            raise VoucherError("Voucher not found")
        return header

    def _move(self, session, voucher_id, new_status, permission, action) -> None:
        PermissionService.require(session.permissions, permission)
        with self._uow_factory() as uow:
            header = self._locked(uow, voucher_id)
            self.transition(header["status"], new_status)
            uow.vouchers.set_status(voucher_id, new_status)
            uow.audit.record(session.user_id, action, "voucher", voucher_id)
