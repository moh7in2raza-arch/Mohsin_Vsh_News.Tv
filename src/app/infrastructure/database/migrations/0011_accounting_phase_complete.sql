CREATE TABLE IF NOT EXISTS account_groups (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NOT NULL,
    account_type TEXT NOT NULL CHECK (account_type IN ('Asset','Liability','Equity','Income','Expense'))
);

CREATE TABLE IF NOT EXISTS account_heads (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    group_id BIGINT NOT NULL REFERENCES account_groups(id)
);

ALTER TABLE accounts
    ADD COLUMN IF NOT EXISTS group_id BIGINT REFERENCES account_groups(id),
    ADD COLUMN IF NOT EXISTS head_id BIGINT REFERENCES account_heads(id);

CREATE TABLE IF NOT EXISTS account_opening_balances (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    account_id BIGINT NOT NULL REFERENCES accounts(id),
    effective_date DATE NOT NULL,
    debit NUMERIC(14,2) NOT NULL DEFAULT 0 CHECK (debit >= 0),
    credit NUMERIC(14,2) NOT NULL DEFAULT 0 CHECK (credit >= 0),
    CHECK ((debit > 0) <> (credit > 0)),
    UNIQUE (account_id, effective_date)
);

ALTER TABLE voucher_headers
    ADD COLUMN IF NOT EXISTS voucher_type TEXT NOT NULL DEFAULT 'RV'
        CHECK (voucher_type IN ('RV','PV','JV','CV'));

CREATE SEQUENCE IF NOT EXISTS voucher_no_rv_seq;
CREATE SEQUENCE IF NOT EXISTS voucher_no_pv_seq;
CREATE SEQUENCE IF NOT EXISTS voucher_no_jv_seq;
CREATE SEQUENCE IF NOT EXISTS voucher_no_cv_seq;

CREATE INDEX IF NOT EXISTS account_opening_balances_account_date_idx
    ON account_opening_balances (account_id, effective_date);
CREATE INDEX IF NOT EXISTS voucher_headers_type_number_idx
    ON voucher_headers (voucher_type, voucher_no);
CREATE INDEX IF NOT EXISTS voucher_headers_party_idx
    ON voucher_headers (party_name);

INSERT INTO account_groups (code, name, account_type) VALUES
    ('A', 'Assets', 'Asset'),
    ('L', 'Liabilities', 'Liability'),
    ('E', 'Equity', 'Equity'),
    ('I', 'Income', 'Income'),
    ('X', 'Expenses', 'Expense')
ON CONFLICT (code) DO NOTHING;
