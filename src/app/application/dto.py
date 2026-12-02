"""Plain data handed to the UI. The UI never sees repositories or SQL rows."""
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class CompanyProfile:
    company_name: str
    address: str
    phone: str
    email: str = ""
    website: str = ""
    logo_path: str | None = None
    tax_number: str | None = None


@dataclass(frozen=True)
class VoucherRow:
    id: int
    voucher_no: str
    voucher_date: date
    narration: str | None
    status: str
    debit: Decimal
    credit: Decimal
    party_name: str = ""
    cheque_no: str = ""
    cheque_date: date | None = None
    voucher_type: str = "Journal"
    reference_no: str = ""
    customer_id: int | None = None
    supplier_id: int | None = None
    tax_code_id: int | None = None
    tax_amount: Decimal = Decimal("0.00")


@dataclass(frozen=True)
class VoucherLineRow:
    account_id: int
    account_code: str
    account_name: str
    debit: Decimal
    credit: Decimal
    description: str = ""
    cost_center_id: int | None = None
    cost_center_label: str = ""
    is_tax_line: bool = False
    tax_adjustment: Decimal = Decimal("0.00")
    quantity: Decimal | None = None
    rate: Decimal | None = None
    line_amount: Decimal = Decimal("0.00")


@dataclass(frozen=True)
class VoucherDetail:
    header: VoucherRow
    lines: list = field(default_factory=list)


@dataclass(frozen=True)
class AccountRow:
    id: int
    code: str
    name: str
    type: str
    normal_balance: str
    is_active: bool
    header_name: str | None = None
    opening_balance: Decimal = Decimal("0.00")
    opening_balance_date: date | None = None
    current_balance: Decimal = Decimal("0.00")


@dataclass(frozen=True)
class AccountHeaderRow:
    id: int
    code: str
    name: str
    type: str


@dataclass(frozen=True)
class TrialBalanceRow:
    code: str
    name: str
    debit: Decimal
    credit: Decimal
    total_debit: Decimal = Decimal("0.00")
    total_credit: Decimal = Decimal("0.00")
    opening_balance: Decimal = Decimal("0.00")


@dataclass(frozen=True)
class LedgerRow:
    entry_date: date | None
    voucher_no: str
    narration: str
    debit: Decimal
    credit: Decimal
    balance: Decimal
    cheque_no: str = ""
    cheque_date: date | None = None
    party_name: str = ""


@dataclass(frozen=True)
class PartySubledgerRow:
    code: str
    name: str
    debit: Decimal
    credit: Decimal
    balance: Decimal


@dataclass(frozen=True)
class BalanceSheetItem:
    subgroup: str
    code: str
    name: str
    amount: Decimal


@dataclass(frozen=True)
class BalanceSheetReport:
    as_of: date
    assets: list[BalanceSheetItem]
    liabilities_and_capital: list[BalanceSheetItem]
    current_earnings: Decimal
    total_assets: Decimal
    total_liabilities_and_capital: Decimal


@dataclass(frozen=True)
class BankAccountRow:
    id: int
    code: str
    name: str


@dataclass(frozen=True)
class BankStatementRow:
    id: int
    statement_date: date
    reference: str
    description: str
    amount: Decimal
    is_reconciled: bool
    voucher_no: str = ""


@dataclass(frozen=True)
class BankBookLineRow:
    id: int
    entry_date: date
    voucher_no: str
    narration: str
    debit: Decimal
    credit: Decimal
    signed_amount: Decimal


@dataclass(frozen=True)
class BankReconciliationRow:
    statement_date: date
    reference: str
    description: str
    statement_amount: Decimal | None
    voucher_no: str
    voucher_date: date | None
    book_amount: Decimal | None
    status: str


@dataclass(frozen=True)
class AttendanceImportResult:
    batch_id: int
    imported_count: int
    duplicate_count: int
    rejected_count: int
    status: str


@dataclass(frozen=True)
class PayrollRunResult:
    run_id: int
    period_start: date
    period_end: date
    working_days: int
    employee_count: int
    total_base: Decimal
    total_allowances: Decimal
    total_deductions: Decimal
    total_net: Decimal
    status: str
    voucher_id: int | None = None
