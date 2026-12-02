from decimal import Decimal
from contextlib import contextmanager

from src.app.domain.hr.employee import Employee
from src.app.infrastructure.database.connection import get_connection
from src.app.infrastructure.repositories._sql import (
    fetch_all,
    fetch_one,
)


class EmployeeRepository:
    def __init__(self, conn=None):
        self._external_conn = conn

    @contextmanager
    def _connection(self):
        if self._external_conn is not None:
            yield self._external_conn
        else:
            with get_connection() as conn:
                yield conn

    def add(self, employee: Employee) -> int:
        with self._connection() as conn:
            department_id = self._department_id(conn, employee.department)
            row = conn.execute(
                """
                INSERT INTO employees (
                    employee_code,
                    full_name,
                    email,
                    phone,
                    department_id,
                    joining_date,
                    status,
                    cnic,
                    designation,
                    salary
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
                RETURNING id
                """,
                (
                    employee.employee_id,
                    employee.full_name,
                    employee.email,
                    employee.phone,
                    department_id,
                    employee.joining_date,
                    employee.status,
                    employee.cnic,
                    employee.designation,
                    employee.salary,
                ),
            ).fetchone()
            return row[0]

    def update(self, employee: Employee) -> None:
        with self._connection() as conn:
            department_id = self._department_id(conn, employee.department)
            cursor = conn.execute(
                """
                UPDATE employees
                SET
                    full_name = %s,
                    email = %s,
                    phone = %s,
                    department_id = %s,
                    joining_date = %s,
                    status = %s,
                    cnic = %s,
                    designation = %s,
                    salary = %s
                WHERE employee_code = %s
                """,
                (
                    employee.full_name,
                    employee.email,
                    employee.phone,
                    department_id,
                    employee.joining_date,
                    employee.status,
                    employee.cnic,
                    employee.designation,
                    employee.salary,
                    employee.employee_id,
                ),
            )
        if cursor.rowcount != 1:
            raise ValueError("Employee not found.")

    def database_id(self, employee_code: str) -> int | None:
        with self._connection() as conn:
            row = conn.execute(
                "SELECT id FROM employees WHERE employee_code = %s",
                (employee_code,),
            ).fetchone()
        return row[0] if row is not None else None

    def _department_id(self, conn, department_name: str) -> int:
        name = (department_name or "").strip()
        row = conn.execute(
            "SELECT id FROM departments WHERE name = %s AND is_active = TRUE",
            (name,),
        ).fetchone()
        if row is None:
            raise ValueError("Choose an active department.")
        return row[0]

    def delete(self, employee_id: str) -> None:
        with self._connection() as conn:
            cursor = conn.execute(
                """
                DELETE FROM employees
                WHERE employee_code = %s
                """,
                (employee_id,),
            )
        if cursor.rowcount != 1:
            raise ValueError("Employee not found.")

    def get(self, employee_id: str) -> Employee | None:
        with self._connection() as conn:
            row = fetch_one(
                conn,
                """
                SELECT
                    e.employee_code,
                    e.full_name,
                    e.cnic,
                    e.phone,
                    e.email,
                    d.name AS department,
                    e.designation,
                    e.joining_date,
                    e.salary,
                    e.status
                FROM employees e
                LEFT JOIN departments d ON d.id = e.department_id
                WHERE e.employee_code = %s
                """,
                (employee_id,),
            )

        if row is None:
            return None

        return Employee(
            employee_id=row["employee_code"],
            full_name=row["full_name"],
            cnic=row["cnic"] or "",
            phone=row["phone"] or "",
            email=row["email"] or "",
            department=row["department"] or "",
            designation=row["designation"] or "",
            joining_date=row["joining_date"],
            salary=Decimal(str(row["salary"] or 0)),
            status=row["status"] or "Active",
        )

    def list_active_departments(self) -> list[str]:
        with self._connection() as conn:
            rows = fetch_all(
                conn,
                "SELECT name FROM departments WHERE is_active = TRUE ORDER BY name",
            )
        return [row["name"] for row in rows]

    def list_document_candidates(self) -> list[dict]:
        with self._connection() as conn:
            return fetch_all(
                conn,
                """SELECT e.employee_code, e.full_name,
                          COALESCE(d.name, '') AS department
                   FROM employees e
                   LEFT JOIN departments d ON d.id = e.department_id
                   ORDER BY e.full_name, e.employee_code""",
            )

    def list_all(
        self, query: str | None = None, limit: int | None = None, offset: int = 0
    ) -> list[dict]:
        with self._connection() as conn:
            where = ""
            params = []
            if query:
                where = """
                    WHERE e.employee_code ILIKE %s
                       OR e.full_name ILIKE %s
                       OR d.name ILIKE %s
                       OR e.designation ILIKE %s
                       OR e.status ILIKE %s
                """
                pattern = f"%{query}%"
                params.extend([pattern] * 5)
            paging = ""
            if limit is not None:
                paging = " LIMIT %s OFFSET %s"
                params.extend((limit, offset))
            return fetch_all(
                conn,
                """
                SELECT
                    e.employee_code,
                    e.full_name,
                    d.name AS department,
                    e.designation,
                    e.cnic,
                    e.phone,
                    e.joining_date,
                    e.salary,
                    e.status
                FROM employees e
                LEFT JOIN departments d ON d.id = e.department_id
                """ + where + " ORDER BY e.full_name, e.employee_code" + paging,
                params,
            )

    def add_document(
        self,
        employee_code: str,
        original_filename: str,
        stored_path: str,
        mime_type: str,
        size_bytes: int,
        uploaded_by: int,
    ) -> int:
        with self._connection() as conn:
            row = conn.execute(
                """
                INSERT INTO employee_documents (
                    employee_id, original_filename, stored_path, mime_type,
                    size_bytes, uploaded_by
                )
                SELECT id, %s, %s, %s, %s, %s
                FROM employees
                WHERE employee_code = %s
                RETURNING id
                """,
                (
                    original_filename,
                    stored_path,
                    mime_type,
                    size_bytes,
                    uploaded_by,
                    employee_code,
                ),
            ).fetchone()
        if row is None:
            raise ValueError("Employee not found.")
        return row[0]

    def list_documents(self, employee_code: str) -> list[dict]:
        with self._connection() as conn:
            return fetch_all(
                conn,
                """
                SELECT d.id, d.original_filename, d.mime_type, d.size_bytes,
                       d.uploaded_at
                FROM employee_documents d
                JOIN employees e ON e.id = d.employee_id
                WHERE e.employee_code = %s
                ORDER BY d.uploaded_at DESC, d.id DESC
                """,
                (employee_code,),
            )

    def get_document(self, document_id: int) -> dict | None:
        with self._connection() as conn:
            return fetch_one(
                conn,
                """
                SELECT d.id, d.original_filename, d.stored_path, d.mime_type,
                       d.size_bytes, e.employee_code
                FROM employee_documents d
                JOIN employees e ON e.id = d.employee_id
                WHERE d.id = %s
                """,
                (document_id,),
            )
    