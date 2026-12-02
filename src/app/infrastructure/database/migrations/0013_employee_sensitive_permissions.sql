INSERT INTO permissions (code)
VALUES ('employee.sensitive_view'), ('employee.sensitive_export')
ON CONFLICT (code) DO NOTHING;

INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id
FROM roles r
JOIN permissions p
  ON p.code IN ('employee.sensitive_view', 'employee.sensitive_export')
WHERE r.name = 'Admin'
ON CONFLICT DO NOTHING;
