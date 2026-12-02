ALTER TABLE accounts
    ADD COLUMN opening_balance NUMERIC(18, 2) NOT NULL DEFAULT 0;

ALTER TABLE accounts
    ADD COLUMN opening_balance_date DATE;

UPDATE accounts a
SET opening_balance_date = COALESCE(
    (
        SELECT MIN(vh.voucher_date)
        FROM journal_lines jl
        JOIN journal_entries je ON je.id = jl.entry_id
        JOIN voucher_headers vh ON vh.id = je.voucher_id
        WHERE jl.account_id = a.id
    ),
    CURRENT_DATE
);

ALTER TABLE accounts
    ALTER COLUMN opening_balance_date SET DEFAULT CURRENT_DATE,
    ALTER COLUMN opening_balance_date SET NOT NULL;
