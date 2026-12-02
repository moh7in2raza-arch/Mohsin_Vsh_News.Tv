CREATE TABLE attendance_import_batches (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_filename TEXT NOT NULL,
    column_mapping JSONB NOT NULL,
    source_row_count INTEGER NOT NULL CHECK (source_row_count >= 0),
    imported_count INTEGER NOT NULL DEFAULT 0 CHECK (imported_count >= 0),
    duplicate_count INTEGER NOT NULL DEFAULT 0 CHECK (duplicate_count >= 0),
    rejected_count INTEGER NOT NULL DEFAULT 0 CHECK (rejected_count >= 0),
    status TEXT NOT NULL CHECK (status IN ('Completed', 'CompletedWithErrors')),
    imported_by BIGINT NOT NULL REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (
        source_row_count = imported_count + duplicate_count + rejected_count
    )
);

CREATE TABLE attendance_punches (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id BIGINT NOT NULL REFERENCES employees(id),
    punch_at TIMESTAMP NOT NULL,
    device_id TEXT NOT NULL DEFAULT '',
    import_batch_id BIGINT NOT NULL REFERENCES attendance_import_batches(id),
    source_row INTEGER NOT NULL CHECK (source_row >= 1),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (employee_id, punch_at, device_id)
);

CREATE TABLE attendance_import_rows (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_id BIGINT NOT NULL REFERENCES attendance_import_batches(id),
    source_row INTEGER NOT NULL CHECK (source_row >= 1),
    raw_data JSONB NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('Imported', 'Duplicate', 'Rejected')),
    message TEXT NOT NULL DEFAULT '',
    punch_id BIGINT REFERENCES attendance_punches(id),
    UNIQUE (batch_id, source_row),
    CHECK (
        (status = 'Imported' AND punch_id IS NOT NULL)
        OR (status <> 'Imported' AND punch_id IS NULL)
    )
);

CREATE INDEX attendance_punches_employee_date_idx
    ON attendance_punches (employee_id, punch_at);
CREATE INDEX attendance_import_batches_created_idx
    ON attendance_import_batches (created_at DESC);

INSERT INTO permissions (code)
VALUES ('attendance.import')
ON CONFLICT (code) DO NOTHING;

INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id
FROM roles r
JOIN permissions p ON p.code = 'attendance.import'
WHERE r.name = 'Admin'
ON CONFLICT DO NOTHING;
