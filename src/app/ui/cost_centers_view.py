from PySide6.QtWidgets import (
    QAbstractItemView,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from src.app.ui.support import call_service, fill_table


class CostCentersView(QWidget):
    def __init__(self, services, session):
        super().__init__()
        self._service = services.cost_centers
        self._session = session

        self.code = QLineEdit()
        self.name = QLineEdit()
        form = QFormLayout()
        form.addRow("Code", self.code)
        form.addRow("Name", self.name)
        save = QPushButton("Add cost center")
        save.setObjectName("primary")
        save.clicked.connect(self._create)
        form.addRow("", save)

        self.table = QTableWidget()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(QLabel("Active cost centers"))
        layout.addWidget(self.table)

    def refresh(self) -> None:
        ok, rows = call_service(
            self, self._service.list_active, self._session
        )
        if ok:
            fill_table(
                self.table,
                ("Code", "Name", "Active"),
                [(row["code"], row["name"], "Yes") for row in rows],
            )

    def _create(self) -> None:
        ok, _ = call_service(
            self,
            self._service.create,
            self._session,
            self.code.text(),
            self.name.text(),
        )
        if ok:
            self.code.clear()
            self.name.clear()
            self.refresh()
