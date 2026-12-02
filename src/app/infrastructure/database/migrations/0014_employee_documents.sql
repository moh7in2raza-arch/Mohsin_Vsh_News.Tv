ALTER TABLE employees
    ADD CONSTRAINT employees_status_allowed
    CHECK (status IN ('Active', 'Inactive', 'Resigned', 'Terminated'));

CREATE TABLE employee_documents (
    id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id       BIGINT NOT NULL REFERENCES employees(id),
    original_filename TEXT NOT NULL CHECK (length(original_filename) > 0),
    stored_path       TEXT NOT NULL UNIQUE,
    mime_type         TEXT NOT NULL,
    size_bytes        BIGINT NOT NULL CHECK (size_bytes BETWEEN 1 AND 10485760),
    uploaded_by       BIGINT REFERENCES users(id) ON DELETE SET NULL,
    uploaded_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX employee_documents_employee_uploaded_idx
    ON employee_documents (employee_id, uploaded_at DESC);

INSERT INTO permissions (code)
VALUES ('employee.document_view')
ON CONFLICT (code) DO NOTHING;

INSERT INTO role_permissions (role_id, permission_id)
SELECT role_with_sensitive_access.role_id, document_permission.id
FROM (
    SELECT rp.role_id
    FROM role_permissions rp
    JOIN permissions sensitive_permission
      ON sensitive_permission.id = rp.permission_id
    WHERE sensitive_permission.code = 'employee.sensitive_view'
) AS role_with_sensitive_access
CROSS JOIN permissions document_permission
WHERE document_permission.code = 'employee.document_view'
ON CONFLICT DO NOTHING;
