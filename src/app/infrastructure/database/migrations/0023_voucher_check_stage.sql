ALTER TABLE voucher_headers
    DROP CONSTRAINT IF EXISTS voucher_status_valid,
    ADD CONSTRAINT voucher_status_valid CHECK (
        status IN (
            'Draft', 'Checked', 'Submitted', 'Approved',
            'Posted', 'Reversed', 'Deleted'
        )
    );

INSERT INTO permissions (code)
VALUES ('voucher.check')
ON CONFLICT (code) DO NOTHING;

INSERT INTO role_permissions (role_id, permission_id)
SELECT existing_grant.role_id, check_permission.id
FROM role_permissions existing_grant
JOIN permissions submit_permission
    ON submit_permission.id = existing_grant.permission_id
   AND submit_permission.code = 'voucher.submit'
JOIN permissions check_permission
    ON check_permission.code = 'voucher.check'
ON CONFLICT DO NOTHING;
