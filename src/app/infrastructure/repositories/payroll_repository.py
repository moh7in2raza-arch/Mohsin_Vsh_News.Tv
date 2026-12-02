from src.app.infrastructure.repositories._sql import fetch_all, fetch_one


class PayrollRepository:
    def __init__(self, conn):
        self.conn = conn

    def list_structures(self) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT s.id, s.name, s.is_active,
                      expense.code AS expense_account_code,
                      expense.name AS expense_account_name,
                      payable.code AS payable_account_code,
                      payable.name AS payable_account_name
               FROM payroll_salary_structures s
               JOIN accounts expense ON expense.id = s.base_expense_account_id
               JOIN accounts payable ON payable.id = s.payable_account_id
               WHERE s.is_active
               ORDER BY s.name, s.id""",
        )

    def list_structure_components(self, structure_id: int) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT c.id, c.name, c.component_type, c.monthly_amount,
                      c.account_id, a.code AS account_code, a.name AS account_name
               FROM payroll_salary_components c
               JOIN accounts a ON a.id = c.account_id
               WHERE c.structure_id = %s
               ORDER BY c.id""",
            (structure_id,),
        )

    def create_structure(
        self, name: str, expense_account_id: int, payable_account_id: int,
        created_by: int,
    ) -> int:
        row = self.conn.execute(
            """INSERT INTO payroll_salary_structures
                   (name, base_expense_account_id, payable_account_id, created_by)
               VALUES (%s, %s, %s, %s) RETURNING id""",
            (name, expense_account_id, payable_account_id, created_by),
        ).fetchone()
        return row[0]

    def add_structure_component(
        self, structure_id: int, name: str, component_type: str,
        monthly_amount, account_id: int,
    ) -> None:
        self.conn.execute(
            """INSERT INTO payroll_salary_components
                   (structure_id, name, component_type, monthly_amount, account_id)
               VALUES (%s, %s, %s, %s, %s)""",
            (structure_id, name, component_type, monthly_amount, account_id),
        )

    def active_employee_exists(self, employee_id: str) -> bool:
        return self.conn.execute(
            """SELECT 1 FROM employees
               WHERE employee_code = %s AND status = 'Active'""",
            (employee_id,),
        ).fetchone() is not None

    def active_structure_exists(self, structure_id: int) -> bool:
        return self.conn.execute(
            "SELECT 1 FROM payroll_salary_structures WHERE id = %s AND is_active",
            (structure_id,),
        ).fetchone() is not None

    def list_active_employees(self) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT employee_code, full_name
               FROM employees WHERE status = 'Active'
               ORDER BY full_name, employee_code""",
        )

    def list_unassigned_active_employees(self) -> list[str]:
        rows = self.conn.execute(
               """SELECT e.employee_code
                  FROM employees e
                  WHERE e.status = 'Active'
                    AND NOT EXISTS (
                        SELECT 1 FROM employee_payroll_structures assignment
                        WHERE assignment.employee_id = e.id
                    )
                  ORDER BY e.employee_code"""
        ).fetchall()
        return [row[0] for row in rows]

    def assign_structure(
        self, employee_id: str, structure_id: int, assigned_by: int
    ) -> None:
        self.conn.execute(
            """INSERT INTO employee_payroll_structures
                   (employee_id, structure_id, assigned_by)
               SELECT e.id, %s, %s
               FROM employees e
               WHERE e.employee_code = %s AND e.status = 'Active'
               ON CONFLICT (employee_id) DO UPDATE
                   SET structure_id = EXCLUDED.structure_id,
                       assigned_by = EXCLUDED.assigned_by,
                       assigned_at = now()""",
            (structure_id, assigned_by, employee_id),
        )

    def payroll_candidates(self, period_start, period_end) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT e.id AS employee_id, e.employee_code, e.full_name,
                      COALESCE(d.name, '') AS department, e.salary,
                      s.id AS structure_id, s.name AS structure_name,
                      s.base_expense_account_id, s.payable_account_id,
                      (SELECT COUNT(DISTINCT punch.punch_at::date)
                       FROM attendance_punches punch
                       WHERE punch.employee_id = e.id
                         AND punch.punch_at::date BETWEEN %s AND %s)
                          AS attendance_days
               FROM employees e
               JOIN employee_payroll_structures assignment
                 ON assignment.employee_id = e.id
               JOIN payroll_salary_structures s
                 ON s.id = assignment.structure_id AND s.is_active
               LEFT JOIN departments d ON d.id = e.department_id
               WHERE e.status = 'Active'
               ORDER BY e.full_name, e.employee_code""",
            (period_start, period_end),
        )

    def create_run(self, period_start, period_end, working_days, created_by) -> int:
        row = self.conn.execute(
            """INSERT INTO payroll_runs
                   (period_start, period_end, working_days, created_by)
               VALUES (%s, %s, %s, %s) RETURNING id""",
            (period_start, period_end, working_days, created_by),
        ).fetchone()
        return row[0]

    def run_exists(self, period_start, period_end) -> bool:
        return self.conn.execute(
            """SELECT 1 FROM payroll_runs
               WHERE period_start = %s AND period_end = %s""",
            (period_start, period_end),
        ).fetchone() is not None

    def add_run_item(self, run_id: int, item: dict) -> int:
        row = self.conn.execute(
            """INSERT INTO payroll_run_items
                   (run_id, employee_id, employee_code, employee_name, department,
                    structure_name, attendance_days, working_days, monthly_salary,
                    base_amount, base_expense_account_id, payable_account_id,
                    allowance_total, deduction_total, net_amount)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
               RETURNING id""",
            (
                run_id, item["employee_id"], item["employee_code"],
                item["full_name"], item["department"], item["structure_name"],
                item["attendance_days"], item["working_days"],
                item["monthly_salary"], item["base_amount"],
                item["base_expense_account_id"], item["payable_account_id"],
                item["allowance_total"], item["deduction_total"],
                item["net_amount"],
            ),
        ).fetchone()
        return row[0]

    def add_run_item_component(self, item_id: int, component) -> None:
        self.conn.execute(
            """INSERT INTO payroll_run_item_components
                   (payroll_run_item_id, component_name, component_type,
                    account_id, amount)
               VALUES (%s, %s, %s, %s, %s)""",
            (
                item_id, component.name, component.component_type,
                component.account_id, component.amount,
            ),
        )

    def complete_run(
        self, run_id: int, total_base, total_allowances,
        total_deductions, total_net,
    ) -> None:
        self.conn.execute(
            """UPDATE payroll_runs
               SET total_base = %s, total_allowances = %s,
                   total_deductions = %s, total_net = %s
               WHERE id = %s""",
            (
                total_base, total_allowances, total_deductions, total_net, run_id,
            ),
        )

    def list_runs(self) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT r.id, r.period_start, r.period_end, r.working_days,
                      r.status, r.total_base, r.total_allowances,
                      r.total_deductions, r.total_net, r.voucher_id,
                      r.created_at, COUNT(i.id)::INTEGER AS employee_count
               FROM payroll_runs r
               LEFT JOIN payroll_run_items i ON i.run_id = r.id
               GROUP BY r.id
               ORDER BY r.period_start DESC, r.id DESC
               LIMIT 100""",
        )

    def get_run(self, run_id: int, lock: bool = False) -> dict | None:
        return fetch_one(
            self.conn,
            """SELECT id, period_start, period_end, working_days, status,
                      total_base, total_allowances, total_deductions, total_net,
                      voucher_id
               FROM payroll_runs WHERE id = %s"""
            + (" FOR UPDATE" if lock else ""),
            (run_id,),
        )

    def list_run_items(self, run_id: int) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT id, employee_id, employee_code, employee_name, department,
                      attendance_days, working_days, monthly_salary, base_amount,
                      base_expense_account_id, payable_account_id,
                      allowance_total, deduction_total, net_amount
               FROM payroll_run_items
               WHERE run_id = %s
               ORDER BY employee_name, employee_code""",
            (run_id,),
        )

    def list_run_item_components(self, item_id: int) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT component_name, component_type, account_id, amount
               FROM payroll_run_item_components
               WHERE payroll_run_item_id = %s
               ORDER BY id""",
            (item_id,),
        )

    def get_payslip(self, item_id: int) -> dict | None:
        return fetch_one(
            self.conn,
            """SELECT i.id, i.employee_code, i.employee_name, i.department,
                      i.structure_name, i.attendance_days, i.working_days,
                      i.monthly_salary, i.base_amount, i.allowance_total,
                      i.deduction_total, i.net_amount,
                      r.period_start, r.period_end, r.status
               FROM payroll_run_items i
               JOIN payroll_runs r ON r.id = i.run_id
               WHERE i.id = %s""",
            (item_id,),
        )

    def mark_posted(self, run_id: int, voucher_id: int) -> None:
        self.conn.execute(
            """UPDATE payroll_runs
               SET status = 'Posted', voucher_id = %s, posted_at = now()
               WHERE id = %s""",
            (voucher_id, run_id),
        )
