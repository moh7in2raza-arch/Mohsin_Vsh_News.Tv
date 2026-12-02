CREATE TABLE cost_centers (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code       TEXT NOT NULL UNIQUE,
    name       TEXT NOT NULL UNIQUE,
    is_active  BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE voucher_lines
    ADD COLUMN cost_center_id BIGINT REFERENCES cost_centers(id);

ALTER TABLE journal_lines
    ADD COLUMN cost_center_id BIGINT REFERENCES cost_centers(id);

CREATE INDEX voucher_lines_cost_center_idx
    ON voucher_lines (cost_center_id);
CREATE INDEX journal_lines_cost_center_idx
    ON journal_lines (cost_center_id);

INSERT INTO permissions (code)
VALUES ('cost_center.manage')
ON CONFLICT (code) DO NOTHING;

INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id
FROM roles r
JOIN permissions p ON p.code = 'cost_center.manage'
WHERE r.name = 'Admin'
ON CONFLICT DO NOTHING;
