CREATE TABLE bank_statement_lines (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    account_id BIGINT NOT NULL REFERENCES accounts(id),
    statement_date DATE NOT NULL,
    reference TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL CHECK (amount <> 0),
    is_reconciled BOOLEAN NOT NULL DEFAULT FALSE,
    matched_journal_line_id BIGINT UNIQUE REFERENCES journal_lines(id),
    created_by BIGINT NOT NULL REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    matched_by BIGINT REFERENCES users(id),
    matched_at TIMESTAMPTZ,
    CONSTRAINT bank_statement_match_state CHECK (
        (NOT is_reconciled AND matched_journal_line_id IS NULL
            AND matched_by IS NULL AND matched_at IS NULL)
        OR
        (is_reconciled AND matched_journal_line_id IS NOT NULL
            AND matched_by IS NOT NULL AND matched_at IS NOT NULL)
    ),
    CONSTRAINT bank_statement_reference_length CHECK (length(reference) <= 100),
    CONSTRAINT bank_statement_description_length CHECK (length(description) <= 255)
);

CREATE INDEX bank_statement_account_date_idx
    ON bank_statement_lines (account_id, statement_date);
CREATE UNIQUE INDEX bank_statement_external_reference_idx
    ON bank_statement_lines (account_id, reference)
    WHERE reference <> '';

INSERT INTO permissions (code)
VALUES ('bank_reconcile.manage')
ON CONFLICT (code) DO NOTHING;

INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id
FROM roles r
JOIN permissions p ON p.code = 'bank_reconcile.manage'
WHERE r.name IN ('Accountant', 'Admin')
ON CONFLICT DO NOTHING;
