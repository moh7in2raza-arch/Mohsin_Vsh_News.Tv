CREATE TABLE tax_codes (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code       TEXT NOT NULL UNIQUE,
    name       TEXT NOT NULL,
    tax_type   TEXT NOT NULL CHECK (tax_type IN ('Sales', 'Purchase')),
    rate       NUMERIC(7, 4) NOT NULL CHECK (rate >= 0 AND rate <= 100),
    account_id BIGINT NOT NULL REFERENCES accounts(id),
    is_active  BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE voucher_headers
    ADD COLUMN tax_code_id BIGINT REFERENCES tax_codes(id),
    ADD COLUMN tax_amount NUMERIC(18, 2) NOT NULL DEFAULT 0
        CHECK (tax_amount >= 0);

ALTER TABLE voucher_lines
    ADD COLUMN is_tax_line BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN tax_adjustment NUMERIC(18, 2) NOT NULL DEFAULT 0;

INSERT INTO permissions (code)
VALUES ('tax_code.manage')
ON CONFLICT (code) DO NOTHING;

INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id
FROM roles r
JOIN permissions p ON p.code = 'tax_code.manage'
WHERE r.name IN ('Accountant', 'Admin')
ON CONFLICT DO NOTHING;
