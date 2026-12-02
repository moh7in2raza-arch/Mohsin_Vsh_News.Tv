import csv
from datetime import date, datetime, time
from pathlib import Path

import openpyxl
import xlrd

from src.app.application.dto import AttendanceImportResult
from src.app.application.services.permission_service import PermissionService
from src.app.application.session import Session
from src.app.domain.security import permissions as P
from src.app.infrastructure.database.unit_of_work import UnitOfWork

MAX_IMPORT_FILE_SIZE = 20 * 1024 * 1024
MAX_IMPORT_ROWS = 50_000
_DATE_FORMATS = (
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%Y/%m/%d %H:%M:%S",
    "%Y/%m/%d %H:%M",
    "%d-%m-%Y %H:%M:%S",
    "%d-%m-%Y %H:%M",
)


class AttendanceImportError(ValueError):
    pass


class AttendanceImportService:
    def __init__(self, uow_factory=UnitOfWork):
        self._uow_factory = uow_factory

    def preview_file(self, session: Session, source_path: str | Path) -> dict:
        PermissionService.require(session.permissions, P.ATTENDANCE_IMPORT)
        path = Path(source_path)
        if not path.is_file():
            raise AttendanceImportError("Select an existing attendance file.")
        if path.stat().st_size > MAX_IMPORT_FILE_SIZE:
            raise AttendanceImportError("Attendance file must not exceed 20 MiB.")
        extension = path.suffix.lower()
        if extension == ".csv":
            matrix = self._read_csv(path)
        elif extension == ".xlsx":
            matrix = self._read_xlsx(path)
        elif extension == ".xls":
            matrix = self._read_xls(path)
        else:
            raise AttendanceImportError(
                "Choose a CSV, XLS, or XLSX attendance file."
            )
        if not matrix:
            raise AttendanceImportError("Attendance file is empty.")
        headers = [str(value or "").strip() for value in matrix[0]]
        while headers and not headers[-1]:
            headers.pop()
        if not headers or any(not heading for heading in headers):
            raise AttendanceImportError(
                "Every source column must have a heading."
            )
        if len({heading.casefold() for heading in headers}) != len(headers):
            raise AttendanceImportError("Source column headings must be unique.")

        rows = []
        for source_row, values in enumerate(matrix[1:], start=2):
            cells = list(values[: len(headers)])
            cells.extend([None] * (len(headers) - len(cells)))
            if all(value is None or str(value).strip() == "" for value in cells):
                continue
            row = dict(zip(headers, cells))
            row["_source_row"] = source_row
            rows.append(row)
            if len(rows) > MAX_IMPORT_ROWS:
                raise AttendanceImportError(
                    f"Attendance files are limited to {MAX_IMPORT_ROWS:,} rows."
                )
        return {"headers": headers, "rows": rows}

    def import_rows(
        self,
        session: Session,
        source_filename: str,
        rows: list[dict],
        mapping: dict[str, str | None],
    ) -> AttendanceImportResult:
        PermissionService.require(session.permissions, P.ATTENDANCE_IMPORT)
        if not isinstance(rows, list) or not rows:
            raise AttendanceImportError("The attendance file contains no data rows.")
        if len(rows) > MAX_IMPORT_ROWS:
            raise AttendanceImportError(
                f"Attendance files are limited to {MAX_IMPORT_ROWS:,} rows."
            )
        if not isinstance(mapping, dict):
            raise AttendanceImportError("Map employee code and punch date/time.")
        if set(mapping) - {
            "employee_code", "punch_datetime", "punch_date", "punch_time",
            "device_id",
        }:
            raise AttendanceImportError("The column mapping contains unsupported fields.")
        if any(
            value is not None
            and (not isinstance(value, str) or not value.strip())
            for value in mapping.values()
        ):
            raise AttendanceImportError("Choose valid source column headings.")
        if not isinstance(mapping.get("employee_code"), str):
            raise AttendanceImportError(
                "Map an employee code column."
            )
        has_datetime = isinstance(mapping.get("punch_datetime"), str)
        has_separate_date_time = (
            isinstance(mapping.get("punch_date"), str)
            and isinstance(mapping.get("punch_time"), str)
        )
        if not has_datetime and not has_separate_date_time:
            raise AttendanceImportError(
                "Map punch date/time, or map both a punch date and punch time."
            )
        mapped_columns = [
            column for column in mapping.values() if column is not None
        ]
        if any(
            not isinstance(row, dict)
            or any(column not in row for column in mapped_columns)
            for row in rows
        ):
            raise AttendanceImportError(
                "The column mapping does not match the previewed file."
            )
        if not isinstance(source_filename, str):
            raise AttendanceImportError("Source filename is required.")
        filename = Path(source_filename).name.strip()
        if not filename:
            raise AttendanceImportError("Source filename is required.")
        source_row_numbers = [
            row.get("_source_row", row_index)
            for row_index, row in enumerate(rows, start=2)
        ]
        if any(
            not isinstance(source_row, int)
            or isinstance(source_row, bool)
            or source_row < 1
            for source_row in source_row_numbers
        ) or len(set(source_row_numbers)) != len(source_row_numbers):
            raise AttendanceImportError(
                "Each attendance record must have a unique source row number."
            )

        imported_count = duplicate_count = rejected_count = 0
        with self._uow_factory() as uow:
            repository = uow.attendance
            batch_id = repository.create_import_batch(
                filename, mapping, session.user_id
            )
            for row_index, row in enumerate(rows, start=2):
                source_row = row.get("_source_row", row_index)
                raw_data = {key: value for key, value in row.items() if key != "_source_row"}
                try:
                    employee_value = row.get(mapping["employee_code"])
                    employee_code = self._text_value(employee_value)
                    if not employee_code:
                        raise AttendanceImportError("Employee code is required.")
                    punch_at = (
                        self._parse_datetime(row.get(mapping["punch_datetime"]))
                        if has_datetime
                        else self._parse_separate_date_time(
                            row.get(mapping["punch_date"]),
                            row.get(mapping["punch_time"]),
                        )
                    )
                    device_column = mapping.get("device_id")
                    device_id = (
                        self._text_value(row.get(device_column))
                        if device_column
                        else ""
                    )
                    if len(device_id) > 100:
                        raise AttendanceImportError(
                            "Device ID must be at most 100 characters."
                        )
                    employee_id = repository.employee_id(employee_code)
                    if employee_id is None:
                        raise AttendanceImportError(
                            f"Unknown employee code: {employee_code}."
                        )
                    punch_id = repository.insert_punch(
                        employee_id,
                        punch_at,
                        device_id,
                        batch_id,
                        source_row,
                    )
                    if punch_id is None:
                        status, message = "Duplicate", "Punch already imported."
                        duplicate_count += 1
                    else:
                        status, message = "Imported", ""
                        imported_count += 1
                    repository.log_import_row(
                        batch_id, source_row, raw_data, status, message, punch_id
                    )
                except AttendanceImportError as error:
                    rejected_count += 1
                    repository.log_import_row(
                        batch_id,
                        source_row,
                        raw_data,
                        "Rejected",
                        str(error),
                    )

            repository.complete_import_batch(
                batch_id,
                len(rows),
                imported_count,
                duplicate_count,
                rejected_count,
            )
            uow.audit.record(
                session.user_id,
                "attendance.import",
                "attendance_import_batch",
                batch_id,
            )
        return AttendanceImportResult(
            batch_id,
            imported_count,
            duplicate_count,
            rejected_count,
            "CompletedWithErrors" if rejected_count else "Completed",
        )

    def list_import_batches(self, session: Session) -> list[dict]:
        PermissionService.require(session.permissions, P.ATTENDANCE_IMPORT)
        with self._uow_factory() as uow:
            return uow.attendance.list_import_batches()

    def list_import_rows(self, session: Session, batch_id: int) -> list[dict]:
        PermissionService.require(session.permissions, P.ATTENDANCE_IMPORT)
        with self._uow_factory() as uow:
            return uow.attendance.list_import_rows(batch_id)

    @staticmethod
    def _parse_datetime(value) -> datetime:
        if isinstance(value, datetime):
            parsed = value
        elif isinstance(value, date):
            parsed = datetime.combine(value, time.min)
        elif isinstance(value, str):
            text = value.strip()
            try:
                parsed = datetime.fromisoformat(text)
            except ValueError:
                parsed = None
                for date_format in _DATE_FORMATS:
                    try:
                        parsed = datetime.strptime(text, date_format)
                        break
                    except ValueError:
                        continue
                if parsed is None:
                    raise AttendanceImportError(
                        "Punch date/time must be a valid date and time."
                    ) from None
        else:
            raise AttendanceImportError(
                "Punch date/time must be a valid date and time."
            )
        if parsed.tzinfo is not None:
            raise AttendanceImportError(
                "Timezone-aware punches are not supported; use local device time."
            )
        return parsed

    @staticmethod
    def _parse_separate_date_time(date_value, time_value) -> datetime:
        if isinstance(date_value, datetime):
            day = date_value.date()
        elif isinstance(date_value, date):
            day = date_value
        elif isinstance(date_value, str):
            text = date_value.strip()
            day = None
            for date_format in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y"):
                try:
                    day = datetime.strptime(text, date_format).date()
                    break
                except ValueError:
                    continue
            if day is None:
                raise AttendanceImportError("Punch date must be a valid date.")
        else:
            raise AttendanceImportError("Punch date must be a valid date.")

        if isinstance(time_value, datetime):
            punch_time = time_value.time()
        elif isinstance(time_value, time):
            punch_time = time_value
        elif isinstance(time_value, str):
            try:
                punch_time = time.fromisoformat(time_value.strip())
            except ValueError:
                raise AttendanceImportError("Punch time must be a valid time.") from None
        else:
            raise AttendanceImportError("Punch time must be a valid time.")
        parsed = datetime.combine(day, punch_time)
        if parsed.tzinfo is not None:
            raise AttendanceImportError(
                "Timezone-aware punches are not supported; use local device time."
            )
        return parsed

    @staticmethod
    def _text_value(value) -> str:
        if value is None:
            return ""
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value).strip()

    @staticmethod
    def _read_csv(path: Path) -> list[list]:
        try:
            with path.open("r", encoding="utf-8-sig", newline="") as source:
                sample = source.read(4096)
                source.seek(0)
                try:
                    dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
                except csv.Error:
                    dialect = csv.excel
                return list(csv.reader(source, dialect))
        except (OSError, UnicodeError, csv.Error) as error:
            raise AttendanceImportError(
                f"Could not read the CSV attendance file: {error}"
            ) from error

    @staticmethod
    def _read_xlsx(path: Path) -> list[list]:
        workbook = None
        try:
            workbook = openpyxl.load_workbook(
                path, read_only=True, data_only=True
            )
            worksheet = workbook.active
            return [list(row) for row in worksheet.iter_rows(values_only=True)]
        except (
            OSError,
            ValueError,
            openpyxl.utils.exceptions.InvalidFileException,
        ) as error:
            raise AttendanceImportError(
                f"Could not read the XLSX attendance file: {error}"
            ) from error
        finally:
            if workbook is not None:
                workbook.close()

    @staticmethod
    def _read_xls(path: Path) -> list[list]:
        try:
            workbook = xlrd.open_workbook(filename=str(path), on_demand=True)
            sheet = workbook.sheet_by_index(0)
            rows = []
            for row_index in range(sheet.nrows):
                values = []
                for cell in sheet.row(row_index):
                    if cell.ctype == xlrd.XL_CELL_DATE:
                        values.append(
                            xlrd.xldate_as_datetime(cell.value, workbook.datemode)
                        )
                    else:
                        values.append(cell.value)
                rows.append(values)
            workbook.release_resources()
            return rows
        except (OSError, xlrd.XLRDError, IndexError) as error:
            raise AttendanceImportError(
                f"Could not read the XLS attendance file: {error}"
            ) from error
