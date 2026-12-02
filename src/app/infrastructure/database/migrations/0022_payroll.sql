CREATE TABLE payroll_salary_structures (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name TEXT NOT NULL UNIQUE CHECK (length(trim(name)) BETWEEN 1 AND 100),
    base_expense_account_id BIGINT NOT NULL REFERENCES accounts(id),
    payable_account_id BIGINT NOT NULL REFERENCES accounts(id),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_by BIGINT NOT NULL REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE payroll_salary_components (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    structure_id BIGINT NOT NULL REFERENCES payroll_salary_structures(id),
    name TEXT NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 100),
    component_type TEXT NOT NULL CHECK (component_type IN ('Allowance', 'Deduction')),
    monthly_amount NUMERIC(18, 2) NOT NULL CHECK (monthly_amount > 0),
    account_id BIGINT NOT NULL REFERENCES accounts(id),
    UNIQUE (structure_id, name)
);

CREATE TABLE employee_payroll_structures (
    employee_id BIGINT PRIMARY KEY REFERENCES employees(id),
    structure_id BIGINT NOT NULL REFERENCES payroll_salary_structures(id),
    assigned_by BIGINT NOT NULL REFERENCES users(id),
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE payroll_runs (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    working_days INTEGER NOT NULL CHECK (working_days BETWEEN 1 AND 31),
    status TEXT NOT NULL DEFAULT 'Draft' CHECK (status IN ('Draft', 'Posted')),
    total_base NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (total_base >= 0),
    total_allowances NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (total_allowances >= 0),
    total_deductions NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (total_deductions >= 0),
    total_net NUMERIC(18, 2) NOT NULL DEFAULT 0 CHECK (total_net >= 0),
    voucher_id BIGINT UNIQUE REFERENCES voucher_headers(id),
    created_by BIGINT NOT NULL REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    posted_at TIMESTAMPTZ,
    CHECK (period_end >= period_start),
    CHECK (
        (status = 'Draft' AND voucher_id IS NULL AND posted_at IS NULL)
        OR (status = 'Posted' AND voucher_id IS NOT NULL AND posted_at IS NOT NULL)
    ),
    CHECK (total_net = total_base + total_allowances - total_deductions),
    UNIQUE (period_start, period_end)
);

CREATE TABLE payroll_run_items (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id BIGINT NOT NULL REFERENCES payroll_runs(id),
    employee_id BIGINT NOT NULL REFERENCES employees(id),
    employee_code TEXT NOT NULL,
    employee_name TEXT NOT NULL,
    department TEXT NOT NULL,
    structure_name TEXT NOT NULL,
    attendance_days INTEGER NOT NULL CHECK (attendance_days >= 0),
    working_days INTEGER NOT NULL CHECK (working_days BETWEEN 1 AND 31),
    monthly_salary NUMERIC(18, 2) NOT NULL CHECK (monthly_salary >= 0),
    base_amount NUMERIC(18, 2) NOT NULL CHECK (base_amount >= 0),
    base_expense_account_id BIGINT NOT NULL REFERENCES accounts(id),
    payable_account_id BIGINT NOT NULL REFERENCES accounts(id),
    allowance_total NUMERIC(18, 2) NOT NULL CHECK (allowance_total >= 0),
    deduction_total NUMERIC(18, 2) NOT NULL CHECK (deduction_total >= 0),
    net_amount NUMERIC(18, 2) NOT NULL CHECK (net_amount >= 0),
    CHECK (net_amount = base_amount + allowance_total - deduction_total),
    UNIQUE (run_id, employee_id)
);

CREATE TABLE payroll_run_item_components (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payroll_run_item_id BIGINT NOT NULL REFERENCES payroll_run_items(id),
    component_name TEXT NOT NULL,
    component_type TEXT NOT NULL CHECK (component_type IN ('Allowance', 'Deduction')),
    account_id BIGINT NOT NULL REFERENCES accounts(id),
    amount NUMERIC(18, 2) NOT NULL CHECK (amount >= 0)
);

CREATE INDEX payroll_run_items_employee_idx
    ON payroll_run_items (employee_id, run_id);
CREATE INDEX payroll_run_components_item_idx
    ON payroll_run_item_components (payroll_run_item_id);

INSERT INTO permissions (code)
VALUES ('payroll.manage')
ON CONFLICT (code) DO NOTHING;

INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id
FROM roles r
JOIN permissions p ON p.code = 'payroll.manage'
WHERE r.name IN ('Admin', 'Accountant')
ON CONFLICT DO NOTHING;
