from decimal import Decimal

import pytest

from src.app.application.services.posting_service import PostingError
from src.app.application.services.permission_service import PermissionDenied
from src.app.application.services.voucher_service import VoucherError, VoucherService
from src.app.application.session import Session
from src.app.domain.accounting.journal import JournalError, JournalLine
from src.app.domain.security import permissions as P


class _VoucherRepository:
    def get_header(self, voucher_id, lock=False):
        return {"status": "Draft"}

    def get_lines(self, voucher_id):
        return [
            {"account_id": 1, "debit": Decimal("10"), "credit": Decimal("0")},
            {"account_id": 2, "debit": Decimal("0"), "credit": Decimal("10")},
        ]


class _UnitOfWork:
    def __init__(self):
        self.vouchers = _VoucherRepository()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_post_translates_posting_error_to_voucher_error():
    service = VoucherService(_UnitOfWork)
    session = Session(1, "tester", frozenset({P.VOUCHER_POST}))

    with pytest.raises(VoucherError, match="Only approved vouchers can be posted") as error:
        service.post(session, 1)

    assert isinstance(error.value.__cause__, PostingError)


def test_check_requires_check_permission():
    service = VoucherService(lambda: pytest.fail("unauthorized check opened a UOW"))
    session = Session(1, "tester", frozenset({P.VOUCHER_SUBMIT}))

    with pytest.raises(PermissionDenied):
        service.check(session, 1)


def test_contra_requires_different_cash_accounts_on_debit_and_credit():
    lines = [
        JournalLine(1, Decimal("10"), Decimal("0")),
        JournalLine(2, Decimal("0"), Decimal("10")),
    ]
    account_details = {
        1: {"header_code": "ASSET_CASH", "type": "Asset"},
        2: {"header_code": "ASSET_CASH", "type": "Asset"},
    }

    VoucherService._validate_voucher_type(
        "Contra", lines, account_details, "", ""
    )


@pytest.mark.parametrize(
    ("lines", "account_details"),
    [
        (
            [
                JournalLine(1, Decimal("10"), Decimal("0")),
                JournalLine(1, Decimal("0"), Decimal("10")),
            ],
            {1: {"header_code": "ASSET_CASH", "type": "Asset"}},
        ),
        (
            [
                JournalLine(1, Decimal("10"), Decimal("0")),
                JournalLine(2, Decimal("0"), Decimal("10")),
            ],
            {
                1: {"header_code": "ASSET_CASH", "type": "Asset"},
                2: {"header_code": "EXPENSE_OTHER", "type": "Expense"},
            },
        ),
    ],
)
def test_contra_rejects_same_account_or_non_cash_transfer(lines, account_details):
    with pytest.raises(VoucherError, match="different"):
        VoucherService._validate_voucher_type(
            "Contra", lines, account_details, "", ""
        )


def test_quantity_rate_are_validated_and_line_amount_is_rounded():
    lines, persisted = VoucherService._prepare_lines(
        [{
            "account_id": 1,
            "debit": "0",
            "credit": "10.01",
            "quantity": "3",
            "rate": "3.335",
        }]
    )
    assert lines[0].line_amount == Decimal("10.01")
    assert persisted[0]["line_amount"] == Decimal("10.01")

    with pytest.raises(JournalError, match="Enter both quantity and rate"):
        VoucherService._prepare_lines(
            [{"account_id": 1, "credit": "10", "quantity": "1"}]
        )
    with pytest.raises(JournalError, match="Line amount must equal"):
        VoucherService._prepare_lines(
            [{
                "account_id": 1, "credit": "10", "quantity": "1",
                "rate": "10", "line_amount": "9",
            }]
        )


def test_sales_and_purchase_item_lines_require_matching_quantity_rate():
    account_details = {
        1: {"type": "Income", "header_code": "INCOME_SALES"},
        2: {"type": "Expense", "header_code": "EXPENSE_GENERAL"},
    }
    lines, persisted = VoucherService._prepare_lines(
        [{"account_id": 1, "credit": "10"}]
    )
    with pytest.raises(VoucherError, match="item lines require quantity and rate"):
        VoucherService._validate_quantity_lines(
            "Sales", lines, persisted, account_details
        )

    lines, persisted = VoucherService._prepare_lines(
        [{"account_id": 2, "debit": "10", "quantity": "2", "rate": "5"}]
    )
    VoucherService._validate_quantity_lines(
        "Purchase", lines, persisted, account_details
    )
