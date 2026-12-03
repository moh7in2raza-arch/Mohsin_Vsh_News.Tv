"""Chart-of-accounts rules (pure domain, no UI or database)."""

from dataclasses import dataclass

# type -> normal balance side (D = debit, C = credit)
ACCOUNT_TYPES = {
    "Asset": "D",
    "Liability": "C",
    "Equity": "C",
    "Income": "C",
    "Expense": "D",
}


def normal_balance_for(account_type: str) -> str:
    try:
        return ACCOUNT_TYPES[account_type]
    except KeyError:
        raise ValueError(f"Unknown account type: {account_type}") from None


@dataclass(frozen=True)
class AccountGroup:
    id: int
    code: str
    name: str
    account_type: str


@dataclass(frozen=True)
class AccountHead:
    id: int
    code: str
    name: str
    group_id: int