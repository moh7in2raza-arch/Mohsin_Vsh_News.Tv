import csv
from datetime import datetime

import openpyxl
import pytest

from src.app.application.services.attendance_import_service import (
    AttendanceImportError,
    AttendanceImportService,
)
from src.app.application.services.permission_service import PermissionDenied
from src.app.application.session import Session
from src.app.domain.security import permissions as P


def _session():
    return Session(1, "attendance", frozenset({P.ATTENDANCE_IMPORT}))


def test_preview_csv_detects_headers_and_preserves_original_row_numbers(tmp_path):
    source = tmp_path / "ivms.csv"
    with source.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(["Employee ID", "Date", "Time", "Device"])
        writer.writerow(["E-100", "2026-02-01", "08:05:00", "Gate 1"])
        writer.writerow(["", "", "", ""])
        writer.writerow(["E-100", "2026-02-01", "17:00:00", "Gate 1"])

    data = AttendanceImportService().preview_file(_session(), source)

    assert data["headers"] == ["Employee ID", "Date", "Time", "Device"]
    assert [row["_source_row"] for row in data["rows"]] == [2, 4]


def test_preview_xlsx_returns_excel_dates_as_datetime(tmp_path):
    source = tmp_path / "ivms.xlsx"
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.append(["Employee", "Punch Time"])
    sheet.append(["E-200", datetime(2026, 2, 1, 8, 30)])
    workbook.save(source)

    data = AttendanceImportService().preview_file(_session(), source)

    assert data["rows"][0]["Punch Time"] == datetime(2026, 2, 1, 8, 30)


def test_attendance_import_requires_employee_and_timestamp_mapping():
    with pytest.raises(AttendanceImportError, match="punch date/time"):
        AttendanceImportService().import_rows(
            _session(),
            "ivms.csv",
            [{"Employee": "E-1"}],
            {"employee_code": "Employee", "punch_datetime": None},
        )


def test_attendance_import_rejects_users_without_import_permission():
    with pytest.raises(PermissionDenied, match="attendance.import"):
        AttendanceImportService().import_rows(
            Session(1, "viewer", frozenset()),
            "ivms.csv",
            [{"Employee": "E-1", "Punch": "2026-02-01T08:00:00"}],
            {"employee_code": "Employee", "punch_datetime": "Punch"},
        )


def test_attendance_import_rejects_non_string_column_mappings():
    with pytest.raises(AttendanceImportError, match="source column headings"):
        AttendanceImportService().import_rows(
            _session(),
            "ivms.csv",
            [{"Employee": "E-1", "Punch": "2026-02-01T08:00:00"}],
            {"employee_code": "Employee", "punch_datetime": 1},
        )


def test_timezone_aware_device_punches_are_rejected():
    with pytest.raises(AttendanceImportError, match="Timezone-aware"):
        AttendanceImportService._parse_datetime(
            "2026-02-01T08:30:00+05:00"
        )


def test_timezone_aware_separate_punch_time_is_rejected():
    with pytest.raises(AttendanceImportError, match="Timezone-aware"):
        AttendanceImportService._parse_separate_date_time(
            "2026-02-01", "08:30:00+05:00"
        )


def test_separate_date_and_time_columns_are_combined():
    result = AttendanceImportService._parse_separate_date_time(
        "01/02/2026", "08:15:30"
    )

    assert result == datetime(2026, 2, 1, 8, 15, 30)
