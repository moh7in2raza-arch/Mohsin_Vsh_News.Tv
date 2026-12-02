import json

from psycopg.types.json import Jsonb

from src.app.infrastructure.repositories._sql import fetch_all


def _jsonb(value):
    return Jsonb(value, dumps=lambda item: json.dumps(item, default=str))


class AttendanceRepository:
    def __init__(self, conn):
        self.conn = conn

    def employee_id(self, employee_code: str) -> int | None:
        row = self.conn.execute(
            "SELECT id FROM employees WHERE employee_code = %s",
            (employee_code,),
        ).fetchone()
        return row[0] if row is not None else None

    def create_import_batch(self, filename, mapping, imported_by) -> int:
        row = self.conn.execute(
            """INSERT INTO attendance_import_batches
                   (source_filename, column_mapping, source_row_count, status, imported_by)
               VALUES (%s, %s, 0, 'Completed', %s)
               RETURNING id""",
            (filename, _jsonb(mapping), imported_by),
        ).fetchone()
        return row[0]

    def insert_punch(
        self, employee_id, punch_at, device_id, batch_id, source_row
    ) -> int | None:
        row = self.conn.execute(
            """INSERT INTO attendance_punches
                   (employee_id, punch_at, device_id, import_batch_id, source_row)
               VALUES (%s, %s, %s, %s, %s)
               ON CONFLICT (employee_id, punch_at, device_id) DO NOTHING
               RETURNING id""",
            (employee_id, punch_at, device_id, batch_id, source_row),
        ).fetchone()
        return row[0] if row is not None else None

    def log_import_row(
        self, batch_id, source_row, raw_data, status, message="", punch_id=None
    ) -> None:
        self.conn.execute(
            """INSERT INTO attendance_import_rows
                   (batch_id, source_row, raw_data, status, message, punch_id)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (
                batch_id, source_row, _jsonb(raw_data), status, message, punch_id,
            ),
        )

    def complete_import_batch(
        self, batch_id, source_row_count, imported_count, duplicate_count,
        rejected_count,
    ) -> None:
        status = "CompletedWithErrors" if rejected_count else "Completed"
        self.conn.execute(
            """UPDATE attendance_import_batches
               SET source_row_count = %s, imported_count = %s, duplicate_count = %s,
                   rejected_count = %s, status = %s
               WHERE id = %s""",
            (
                source_row_count, imported_count, duplicate_count,
                rejected_count, status, batch_id,
            ),
        )

    def list_import_batches(self, limit=100) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT id, source_filename, source_row_count, imported_count,
                      duplicate_count, rejected_count, status, created_at
               FROM attendance_import_batches
               ORDER BY id DESC LIMIT %s""",
            (limit,),
        )

    def list_import_rows(self, batch_id: int) -> list[dict]:
        return fetch_all(
            self.conn,
            """SELECT source_row, raw_data, status, message, punch_id
               FROM attendance_import_rows
               WHERE batch_id = %s ORDER BY source_row""",
            (batch_id,),
        )
