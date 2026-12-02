from PySide6.QtWidgets import (
    QFormLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from src.app.ui.support import call_service, fill_table


class PartyMasterView(QWidget):
    def __init__(self, services, session, party_type: str):
        super().__init__()
        self._service = services.parties
        self._session = session
        self._party_type = party_type
        title = party_type.capitalize()

        self.code = QLineEdit()
        self.name = QLineEdit()
        self.phone = QLineEdit()
        self.email = QLineEdit()
        form = QFormLayout()
        form.addRow(f"{title} code", self.code)
        form.addRow("Name", self.name)
        form.addRow("Phone", self.phone)
        form.addRow("Email", self.email)
        save = QPushButton(f"Add {title.lower()}")
        save.setObjectName("primary")
        save.clicked.connect(self._create)
        form.addRow("", save)

        self.table = QTableWidget()
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(QLabel(f"Active {title.lower()}"))
        layout.addWidget(self.table)

    def refresh(self) -> None:
        list_method = getattr(self._service, f"list_{self._party_type}s")
        ok, rows = call_service(self, list_method, self._session)
        if ok:
            fill_table(
                self.table,
                ("Code", "Name", "Phone", "Email", "Active"),
                [
                    (
                        row["code"],
                        row["name"],
                        row["phone"],
                        row["email"],
                        "Yes",
                    )
                    for row in rows
                ],
            )

    def _create(self) -> None:
        create_method = getattr(self._service, f"create_{self._party_type}")
        ok, _ = call_service(
            self,
            create_method,
            self._session,
            self.code.text(),
            self.name.text(),
            self.phone.text(),
            self.email.text(),
        )
        if ok:
            self.code.clear()
            self.name.clear()
            self.phone.clear()
            self.email.clear()
            self.refresh()


class CustomersView(PartyMasterView):
    def __init__(self, services, session):
        super().__init__(services, session, "customer")


class SuppliersView(PartyMasterView):
    def __init__(self, services, session):
        super().__init__(services, session, "supplier")
