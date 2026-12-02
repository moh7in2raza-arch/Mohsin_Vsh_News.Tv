from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from src.app.ui.support import call_service, fill_table


class TaxCodesView(QWidget):
    def __init__(self, services, session):
        super().__init__()
        self._tax_codes = services.tax_codes
        self._accounts = services.accounts
        self._session = session

        self.code = QLineEdit()
        self.name = QLineEdit()
        self.tax_type = QComboBox()
        self.tax_type.addItems(("Sales", "Purchase"))
        self.rate = QLineEdit()
        self.account = QComboBox()
        self.tax_type.currentTextChanged.connect(self._load_accounts)
        form = QFormLayout()
        form.addRow("Code", self.code)
        form.addRow("Name", self.name)
        form.addRow("Tax type", self.tax_type)
        form.addRow("Rate (%)", self.rate)
        form.addRow("Tax account", self.account)
        save = QPushButton("Add tax code")
        save.setObjectName("primary")
        save.clicked.connect(self._create)
        form.addRow("", save)

        self.table = QTableWidget()
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(QLabel("Active tax codes"))
        layout.addWidget(self.table)

    def refresh(self) -> None:
        self._load_accounts(self.tax_type.currentText())
        ok, rows = call_service(
            self, self._tax_codes.list_active, self._session
        )
        if ok:
            fill_table(
                self.table,
                ("Code", "Name", "Type", "Rate (%)", "Tax account"),
                [
                    (
                        row["code"],
                        row["name"],
                        row["tax_type"],
                        row["rate"],
                        f'{row["account_code"]} - {row["account_name"]}',
                    )
                    for row in rows
                ],
            )

    def _load_accounts(self, tax_type: str) -> None:
        account_type = "Liability" if tax_type == "Sales" else "Asset"
        ok, rows = call_service(
            self, self._accounts.list_accounts, self._session
        )
        self.account.clear()
        if ok:
            for row in rows:
                if row.type == account_type:
                    self.account.addItem(
                        f"{row.code} - {row.name}", row.id
                    )

    def _create(self) -> None:
        ok, _ = call_service(
            self,
            self._tax_codes.create,
            self._session,
            self.code.text(),
            self.name.text(),
            self.tax_type.currentText(),
            self.rate.text(),
            self.account.currentData(),
        )
        if ok:
            self.code.clear()
            self.name.clear()
            self.rate.clear()
            self.refresh()
