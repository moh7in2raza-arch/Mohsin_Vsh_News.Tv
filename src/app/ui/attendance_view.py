from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from src.app.domain.security import permissions as P
from src.app.ui.support import call_service, fill_table

_BATCH_HEADINGS = (
    "Batch",
    "Source File",
    "Source Rows",
    "Imported",
    "Duplicates",
    "Rejected",
    "Status",
    "Imported At",
)
_ROW_HEADINGS = ("Source Row", "Status", "Details")


class AttendanceView(QWidget):
    def __init__(self, services, session):
        super().__init__()
        self._service = getattr(services, "attendance", None)
        self._session = session
        self._source_path = None
        self._source_rows = []
        self._columns = []

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("iVMS Attendance Import"))
        layout.addWidget(
            QLabel(
                "Import one employee punch per source row. Duplicate punches are "
                "logged and skipped; invalid rows remain visible in the import log."
            )
        )
        choose_row = QHBoxLayout()
        self.file_label = QLabel("No file selected")
        choose_file = QPushButton("Choose CSV / XLS / XLSX")
        choose_file.clicked.connect(self.choose_file)
        choose_row.addWidget(self.file_label, 1)
        choose_row.addWidget(choose_file)
        layout.addLayout(choose_row)

        self.employee_column = QComboBox()
        self.punch_column = QComboBox()
        self.date_column = QComboBox()
        self.time_column = QComboBox()
        self.device_column = QComboBox()
        mapping = QFormLayout()
        mapping.addRow("Employee code column", self.employee_column)
        mapping.addRow("Combined punch date/time column", self.punch_column)
        mapping.addRow("Punch date column (if separate)", self.date_column)
        mapping.addRow("Punch time column (if separate)", self.time_column)
        mapping.addRow("Device ID column (optional)", self.device_column)
        layout.addLayout(mapping)

        self.preview = QTableWidget()
        self.preview.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.preview_button = QPushButton("Preview file")
        self.preview_button.clicked.connect(self._show_preview)
        self.import_button = QPushButton("Import attendance")
        self.import_button.setObjectName("primary")
        self.import_button.clicked.connect(self.import_attendance)
        self.import_button.setEnabled(
            self._service is not None
            and session is not None
            and session.has(P.ATTENDANCE_IMPORT)
        )
        actions = QHBoxLayout()
        actions.addWidget(self.preview_button)
        actions.addWidget(self.import_button)
        actions.addStretch()
        layout.addLayout(actions)
        layout.addWidget(QLabel("Preview (first 100 rows)"))
        layout.addWidget(self.preview, 2)

        self.batches = QTableWidget()
        self.batches.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.batches.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.batches.itemSelectionChanged.connect(self._load_selected_batch)
        self.import_rows = QTableWidget()
        self.import_rows.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(QLabel("Recent import batches"))
        layout.addWidget(self.batches, 2)
        layout.addWidget(QLabel("Selected batch row log"))
        layout.addWidget(self.import_rows, 1)

        for widget in (
            choose_file, self.employee_column, self.punch_column,
            self.date_column, self.time_column, self.device_column,
            self.preview_button,
        ):
            widget.setEnabled(
                self._service is not None
                and session is not None
                and session.has(P.ATTENDANCE_IMPORT)
            )

    def choose_file(self) -> None:
        if self._service is None:
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select iVMS attendance file",
            "",
            "Attendance files (*.csv *.xls *.xlsx)",
        )
        if not path:
            return
        ok, data = call_service(
            self, self._service.preview_file, self._session, path
        )
        if not ok:
            return
        self._source_path = Path(path)
        self._source_rows = data["rows"]
        self._columns = data["headers"]
        self.file_label.setText(self._source_path.name)
        self._set_mapping_choices()
        self._show_preview()

    def _set_mapping_choices(self) -> None:
        for combo, optional in (
            (self.employee_column, False),
            (self.punch_column, True),
            (self.date_column, True),
            (self.time_column, True),
            (self.device_column, True),
        ):
            combo.clear()
            if optional:
                combo.addItem("Not mapped", None)
            for column in self._columns:
                combo.addItem(column, column)
            preferred = next(
                (
                    index
                    for index, column in enumerate(self._columns)
                    if (
                        any(
                            hint in column.casefold()
                            for hint in (
                                ("employee", "person id", "user id", "emp code")
                                if combo is self.employee_column
                                else ("device", "terminal")
                                if combo is self.device_column
                                else ()
                            )
                        )
                        or (
                            combo is self.punch_column
                            and (
                                "timestamp" in column.casefold()
                                or "datetime" in column.casefold()
                                or (
                                    "date" in column.casefold()
                                    and "time" in column.casefold()
                                )
                            )
                        )
                        or (
                            combo is self.date_column
                            and "date" in column.casefold()
                            and "time" not in column.casefold()
                        )
                        or (
                            combo is self.time_column
                            and "time" in column.casefold()
                            and "date" not in column.casefold()
                        )
                    )
                ),
                -1,
            )
            if preferred >= 0:
                combo.setCurrentIndex(preferred + (1 if optional else 0))

    def _show_preview(self) -> None:
        fill_table(
            self.preview,
            self._columns,
            [
                tuple(row.get(column) for column in self._columns)
                for row in self._source_rows[:100]
            ],
        )

    def import_attendance(self) -> None:
        if self._service is None or self._source_path is None:
            QMessageBox.warning(
                self, "Attendance import", "Choose a file to import."
            )
            return
        mapping = {
            "employee_code": self.employee_column.currentData(),
            "punch_datetime": self.punch_column.currentData(),
            "punch_date": self.date_column.currentData(),
            "punch_time": self.time_column.currentData(),
            "device_id": self.device_column.currentData(),
        }
        ok, result = call_service(
            self,
            self._service.import_rows,
            self._session,
            self._source_path.name,
            self._source_rows,
            mapping,
        )
        if ok:
            QMessageBox.information(
                self,
                "Attendance import",
                f"Imported: {result.imported_count}\n"
                f"Duplicates: {result.duplicate_count}\n"
                f"Rejected: {result.rejected_count}",
            )
            self.refresh()
            self._select_batch(result.batch_id)

    def _select_batch(self, batch_id: int) -> None:
        for row in range(self.batches.rowCount()):
            if self.batches.item(row, 0).data(Qt.ItemDataRole.UserRole) == batch_id:
                self.batches.selectRow(row)
                return

    def _load_selected_batch(self) -> None:
        if self._service is None:
            return
        row = self.batches.currentRow()
        if row < 0:
            return
        batch_id = self.batches.item(row, 0).data(Qt.ItemDataRole.UserRole)
        ok, rows = call_service(
            self, self._service.list_import_rows, self._session, batch_id
        )
        if ok:
            fill_table(
                self.import_rows,
                _ROW_HEADINGS,
                [
                    (item["source_row"], item["status"], item["message"])
                    for item in rows
                ],
            )

    def refresh(self) -> None:
        if self._service is None:
            return
        ok, batches = call_service(
            self, self._service.list_import_batches, self._session
        )
        if not ok:
            return
        fill_table(
            self.batches,
            _BATCH_HEADINGS,
            [
                (
                    batch["id"], batch["source_filename"],
                    batch["source_row_count"], batch["imported_count"],
                    batch["duplicate_count"], batch["rejected_count"],
                    batch["status"], batch["created_at"],
                )
                for batch in batches
            ],
        )
        for index, batch in enumerate(batches):
            self.batches.item(index, 0).setData(
                Qt.ItemDataRole.UserRole, batch["id"]
            )
