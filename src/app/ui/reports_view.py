from datetime import date

from PySide6.QtCore import QDate, Qt, QRegularExpression
from PySide6.QtGui import QRegularExpressionValidator
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDateEdit,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from src.app.ui.report_headings import (
    BALANCE_SHEET_HEADINGS,
    BALANCE_SHEET_SUBGROUPS,
    BANK_BOOK_HEADINGS,
    BANK_RECONCILIATION_REPORT_HEADINGS,
    BANK_STATEMENT_HEADINGS,
    GENERAL_LEDGER_HEADINGS,
    PARTY_SUBLEDGER_HEADINGS,
    TRIAL_BALANCE_HEADINGS,
)
from src.app.ui.support import (
    call_service,
    create_export_menu,
    export_table,
    fill_table,
    print_table,
)

_TB_HEADERS = TRIAL_BALANCE_HEADINGS
_LG_HEADERS = GENERAL_LEDGER_HEADINGS
_BS_HEADERS = BALANCE_SHEET_HEADINGS


def _date_edit(qdate: QDate) -> QDateEdit:
    e = QDateEdit(qdate)
    e.setCalendarPopup(True)
    e.setDisplayFormat("dd-MMM-yyyy")
    return e


def _py(e: QDateEdit) -> date:
    d = e.date()
    return date(d.year(), d.month(), d.day())


def _table() -> QTableWidget:
    t = QTableWidget()
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    return t


class ReportsView(QWidget):

    def __init__(self, services, session):
        super().__init__()
        self._reports = services.reports
        self._accounts = services.accounts
        self._cost_centers = getattr(services, "cost_centers", None)
        self._bank_reconciliation = getattr(
            services, "bank_reconciliation", None
        )
        self._session = session
        self._tb_rows = []
        self._lg_rows = []
        self._balance_sheet = None
        self._br_report_rows = []

        tabs = QTabWidget()
        tabs.addTab(self._build_trial_balance(), "Trial balance")
        tabs.addTab(self._build_balance_sheet(), "Balance Sheet")
        tabs.addTab(self._build_ledger(), "Account ledger")
        tabs.addTab(self._build_party_subledger("customer"), "Customer subledger")
        tabs.addTab(self._build_party_subledger("supplier"), "Supplier subledger")
        tabs.addTab(self._build_bank_reconciliation(), "Bank Reconciliation")
        layout = QVBoxLayout(self)
        layout.addWidget(tabs)

    # ---- trial balance ----
    def _build_trial_balance(self) -> QWidget:
        self.tb_date = _date_edit(QDate.currentDate())
        self.tb_cost_center = QComboBox()
        self.tb_cost_center.addItem("All cost centers", None)
        run = QPushButton("Run")
        run.setObjectName("primary")
        run.clicked.connect(self._run_tb)
        export = QToolButton()
        export.setText("Export")
        export.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        export.setMenu(create_export_menu(export, self._export_tb))
        prn = QPushButton("Print")
        prn.clicked.connect(lambda: self._print_tb(False))
        bar = QHBoxLayout()
        bar.addWidget(QLabel("As of"))
        bar.addWidget(self.tb_date)
        bar.addWidget(QLabel("Cost center"))
        bar.addWidget(self.tb_cost_center)
        bar.addWidget(run)
        bar.addStretch()
        bar.addWidget(export)
        bar.addWidget(prn)
        self.tb_table = _table()
        fill_table(self.tb_table, _TB_HEADERS, [])
        self.tb_total = QLabel()
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addLayout(bar)
        lay.addWidget(self.tb_table)
        lay.addWidget(self.tb_total)
        return w

    def _tb_data(self):
        data = [
            (
                r.code, r.name, r.opening_balance,
                r.total_debit, r.total_credit, r.debit - r.credit,
            )
            for r in self._tb_rows
        ]
        if self._tb_rows:
            total_debit = sum(r.total_debit for r in self._tb_rows)
            total_credit = sum(r.total_credit for r in self._tb_rows)
            data.append(("", "TOTAL", "", total_debit, total_credit, total_debit - total_credit))
        return data

    def _run_tb(self) -> None:
        ok, rows = call_service(self, self._reports.trial_balance, self._session,
                                _py(self.tb_date),
                                self.tb_cost_center.currentData())
        if ok:
            self._tb_rows = rows
            data = self._tb_data()
            fill_table(self.tb_table, _TB_HEADERS, data, right_cols=(2, 3, 4, 5))
            if rows:
                d, c = data[-1][3], data[-1][4]
                self.tb_total.setText(f"Total debit {d:,.2f}   Total credit {c:,.2f}")
            else:
                self.tb_total.setText("No posted entries up to this date.")

    def _print_tb(self, to_pdf: bool) -> None:
        if to_pdf:
            self._export_tb("pdf")
        else:
            print_table(self, "Trial balance", _TB_HEADERS, self._tb_data(),
                        subtitle=f"As of {_py(self.tb_date):%d-%b-%Y}",
                        right_cols=(2, 3, 4, 5))

    def _export_tb(self, file_format: str) -> None:
        export_table(
            self, "Trial balance", _TB_HEADERS, self._tb_data(),
            file_format, subtitle=f"As of {_py(self.tb_date):%d-%b-%Y}",
            right_cols=(2, 3, 4, 5),
        )

    # ---- balance sheet ----
    def _build_balance_sheet(self) -> QWidget:
        self.bs_date = _date_edit(QDate.currentDate())
        run = QPushButton("Run")
        run.setObjectName("primary")
        run.clicked.connect(self._run_balance_sheet)
        export = QToolButton()
        export.setText("Export")
        export.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        export.setMenu(create_export_menu(export, self._export_balance_sheet))
        prn = QPushButton("Print")
        prn.clicked.connect(lambda: self._print_balance_sheet(False))
        bar = QHBoxLayout()
        bar.addWidget(QLabel("As of"))
        bar.addWidget(self.bs_date)
        bar.addWidget(run)
        bar.addStretch()
        bar.addWidget(export)
        bar.addWidget(prn)
        self.bs_table = _table()
        fill_table(self.bs_table, _BS_HEADERS, [])
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addLayout(bar)
        layout.addWidget(self.bs_table)
        return page

    def _balance_sheet_data(self):
        if self._balance_sheet is None:
            return []
        report = self._balance_sheet
        assets = []
        for subgroup in BALANCE_SHEET_SUBGROUPS[:2]:
            items = [item for item in report.assets if item.subgroup == subgroup]
            if items:
                assets.append((subgroup, ""))
                assets.extend(
                    (f"{item.code} - {item.name}", item.amount)
                    for item in items
                )
        assets.append(("TOTAL ASSETS", report.total_assets))

        liabilities_and_capital = []
        for subgroup in BALANCE_SHEET_SUBGROUPS[2:]:
            items = [
                item for item in report.liabilities_and_capital
                if item.subgroup == subgroup
            ]
            if subgroup == "CAPITAL & RESERVES":
                liabilities_and_capital.append((subgroup, ""))
                liabilities_and_capital.extend(
                    (f"{item.code} - {item.name}", item.amount)
                    for item in items
                )
                liabilities_and_capital.append(
                    ("Current period earnings", report.current_earnings)
                )
            elif items:
                liabilities_and_capital.append((subgroup, ""))
                liabilities_and_capital.extend(
                    (f"{item.code} - {item.name}", item.amount)
                    for item in items
                )
        liabilities_and_capital.append(
            (
                "TOTAL LIABILITIES & CAPITAL",
                report.total_liabilities_and_capital,
            )
        )
        liabilities_and_capital.append(
            (
                "BALANCE DIFFERENCE",
                report.total_assets - report.total_liabilities_and_capital,
            )
        )
        row_count = max(len(assets), len(liabilities_and_capital))
        rows = []
        for index in range(row_count):
            left = assets[index] if index < len(assets) else ("", "")
            right = (
                liabilities_and_capital[index]
                if index < len(liabilities_and_capital)
                else ("", "")
            )
            rows.append((left[0], left[1], right[0], right[1]))
        return rows

    def _run_balance_sheet(self) -> None:
        ok, report = call_service(
            self,
            self._reports.balance_sheet,
            self._session,
            _py(self.bs_date),
        )
        if ok:
            self._balance_sheet = report
            fill_table(
                self.bs_table,
                _BS_HEADERS,
                self._balance_sheet_data(),
                right_cols=(1, 3),
            )

    def _balance_sheet_subtitle(self) -> str:
        return f"As of {_py(self.bs_date):%d-%b-%Y}"

    def _print_balance_sheet(self, to_pdf: bool) -> None:
        if to_pdf:
            self._export_balance_sheet("pdf")
        else:
            print_table(
                self,
                "Balance Sheet",
                _BS_HEADERS,
                self._balance_sheet_data(),
                subtitle=self._balance_sheet_subtitle(),
                right_cols=(1, 3),
            )

    def _export_balance_sheet(self, file_format: str) -> None:
        export_table(
            self,
            "Balance Sheet",
            _BS_HEADERS,
            self._balance_sheet_data(),
            file_format,
            subtitle=self._balance_sheet_subtitle(),
            right_cols=(1, 3),
        )

    # ---- bank reconciliation ----
    def _build_bank_reconciliation(self) -> QWidget:
        self.br_account = QComboBox()
        today = QDate.currentDate()
        self.br_from = _date_edit(QDate(today.year(), 1, 1))
        self.br_to = _date_edit(today)
        run = QPushButton("Run")
        run.setObjectName("primary")
        run.clicked.connect(self._run_bank_reconciliation)
        self.br_export = QToolButton()
        self.br_export.setText("Export")
        self.br_export.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.br_export.setMenu(
            create_export_menu(self.br_export, self._export_bank_reconciliation)
        )
        controls = QHBoxLayout()
        for widget in (
            QLabel("Bank account"), self.br_account,
            QLabel("From"), self.br_from, QLabel("To"), self.br_to, run,
        ):
            controls.addWidget(widget)
        controls.addStretch()
        controls.addWidget(self.br_export)

        self.br_statement_date = _date_edit(today)
        self.br_reference = QLineEdit()
        self.br_description = QLineEdit()
        self.br_amount = QLineEdit()
        self.br_amount.setValidator(
            QRegularExpressionValidator(
                QRegularExpression(r"^-?\d{0,14}(\.\d{0,2})?$")
            )
        )
        self.br_amount.setPlaceholderText("Positive deposit, negative withdrawal")
        add_statement = QPushButton("Add statement line")
        add_statement.clicked.connect(self._add_bank_statement_line)
        entry = QHBoxLayout()
        for widget in (
            QLabel("Statement date"), self.br_statement_date,
            QLabel("Reference"), self.br_reference,
            QLabel("Description"), self.br_description,
            QLabel("Signed amount"), self.br_amount, add_statement,
        ):
            entry.addWidget(widget)

        self.br_statement_table = _table()
        self.br_statement_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        fill_table(self.br_statement_table, BANK_STATEMENT_HEADINGS, [])
        self.br_book_table = _table()
        self.br_book_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        fill_table(self.br_book_table, BANK_BOOK_HEADINGS, [])
        match = QPushButton("Match selected lines")
        match.clicked.connect(self._match_bank_lines)
        unmatch = QPushButton("Unmatch selected statement")
        unmatch.clicked.connect(self._unmatch_bank_line)
        match_buttons = QHBoxLayout()
        match_buttons.addWidget(match)
        match_buttons.addWidget(unmatch)
        match_buttons.addStretch()
        self.br_report_table = _table()
        fill_table(
            self.br_report_table, BANK_RECONCILIATION_REPORT_HEADINGS, []
        )

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addLayout(controls)
        layout.addLayout(entry)
        layout.addWidget(QLabel("Statement lines"))
        layout.addWidget(self.br_statement_table)
        layout.addWidget(QLabel("Unmatched book lines"))
        layout.addWidget(self.br_book_table)
        layout.addLayout(match_buttons)
        layout.addWidget(QLabel("Reconciliation report"))
        layout.addWidget(self.br_report_table)
        if self._bank_reconciliation is None:
            for widget in (
                self.br_account, self.br_from, self.br_to,
                self.br_statement_date, self.br_reference,
                self.br_description, self.br_amount, add_statement,
                run, match, unmatch, self.br_export,
            ):
                widget.setEnabled(False)
        return page

    def _add_bank_statement_line(self) -> None:
        if self._bank_reconciliation is None:
            return
        account_id = self.br_account.currentData()
        if account_id is None:
            QMessageBox.warning(
                self, "Bank reconciliation", "Choose a bank account."
            )
            return
        ok, _ = call_service(
            self,
            self._bank_reconciliation.add_statement_line,
            self._session,
            account_id,
            _py(self.br_statement_date),
            self.br_description.text(),
            self.br_amount.text(),
            self.br_reference.text(),
        )
        if ok:
            self.br_reference.clear()
            self.br_description.clear()
            self.br_amount.clear()
            self._run_bank_reconciliation()

    def _run_bank_reconciliation(self) -> None:
        if self._bank_reconciliation is None:
            return
        account_id = self.br_account.currentData()
        if account_id is None:
            return
        date_from, date_to = _py(self.br_from), _py(self.br_to)
        ok, statements = call_service(
            self, self._bank_reconciliation.statement_lines, self._session,
            account_id, date_from, date_to,
        )
        if not ok:
            return
        ok, book_lines = call_service(
            self, self._bank_reconciliation.unmatched_book_lines, self._session,
            account_id, date_from, date_to,
        )
        if not ok:
            return
        ok, report_rows = call_service(
            self, self._bank_reconciliation.report, self._session,
            account_id, date_from, date_to,
        )
        if not ok:
            return
        self._br_report_rows = report_rows

        fill_table(
            self.br_statement_table,
            BANK_STATEMENT_HEADINGS,
            [
                (
                    row.statement_date, row.reference, row.description,
                    row.amount, "Yes" if row.is_reconciled else "No",
                )
                for row in statements
            ],
            right_cols=(3,),
        )
        for index, row in enumerate(statements):
            self.br_statement_table.item(index, 0).setData(
                Qt.ItemDataRole.UserRole, row.id
            )
        fill_table(
            self.br_book_table,
            BANK_BOOK_HEADINGS,
            [
                (
                    row.entry_date, row.voucher_no, row.narration, row.debit,
                    row.credit, row.signed_amount,
                )
                for row in book_lines
            ],
            right_cols=(3, 4, 5),
        )
        for index, row in enumerate(book_lines):
            self.br_book_table.item(index, 0).setData(
                Qt.ItemDataRole.UserRole, row.id
            )
        fill_table(
            self.br_report_table,
            BANK_RECONCILIATION_REPORT_HEADINGS,
            self._bank_reconciliation_data(),
            right_cols=(3, 6),
        )

    def _match_bank_lines(self) -> None:
        if self._bank_reconciliation is None:
            return
        statement_row = self.br_statement_table.currentRow()
        book_row = self.br_book_table.currentRow()
        if statement_row < 0 or book_row < 0:
            QMessageBox.warning(
                self,
                "Bank reconciliation",
                "Select one statement line and one unmatched book line.",
            )
            return
        statement_id = self.br_statement_table.item(statement_row, 0).data(
            Qt.ItemDataRole.UserRole
        )
        journal_line_id = self.br_book_table.item(book_row, 0).data(
            Qt.ItemDataRole.UserRole
        )
        ok, _ = call_service(
            self, self._bank_reconciliation.match, self._session,
            statement_id, journal_line_id,
        )
        if ok:
            self._run_bank_reconciliation()

    def _unmatch_bank_line(self) -> None:
        if self._bank_reconciliation is None:
            return
        row = self.br_statement_table.currentRow()
        if row < 0:
            QMessageBox.warning(
                self, "Bank reconciliation", "Select a statement line to unmatch."
            )
            return
        statement_id = self.br_statement_table.item(row, 0).data(
            Qt.ItemDataRole.UserRole
        )
        ok, _ = call_service(
            self, self._bank_reconciliation.unmatch, self._session, statement_id
        )
        if ok:
            self._run_bank_reconciliation()

    def _bank_reconciliation_data(self):
        return [
            (
                row.statement_date, row.reference, row.description,
                row.statement_amount, row.voucher_no, row.voucher_date,
                row.book_amount, row.status,
            )
            for row in self._br_report_rows
        ]

    def _bank_reconciliation_subtitle(self) -> str:
        return (
            f"{self.br_account.currentText()}  |  "
            f"{_py(self.br_from):%d-%b-%Y} to {_py(self.br_to):%d-%b-%Y}"
        )

    def _export_bank_reconciliation(self, file_format: str) -> None:
        export_table(
            self,
            "Bank reconciliation",
            BANK_RECONCILIATION_REPORT_HEADINGS,
            self._bank_reconciliation_data(),
            file_format,
            subtitle=self._bank_reconciliation_subtitle(),
            right_cols=(3, 6),
        )

    # ---- ledger ----
    def _build_ledger(self) -> QWidget:
        self.lg_account = QComboBox()
        self.lg_cost_center = QComboBox()
        self.lg_cost_center.addItem("All cost centers", None)
        today = QDate.currentDate()
        self.lg_from = _date_edit(QDate(today.year(), 1, 1))
        self.lg_to = _date_edit(today)
        run = QPushButton("Run")
        run.setObjectName("primary")
        run.clicked.connect(self._run_ledger)
        export = QToolButton()
        export.setText("Export")
        export.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        export.setMenu(create_export_menu(export, self._export_ledger))
        prn = QPushButton("Print")
        prn.clicked.connect(lambda: self._print_ledger(False))
        bar = QHBoxLayout()
        for widget in (QLabel("Account"), self.lg_account,
                       QLabel("Cost center"), self.lg_cost_center,
                       QLabel("From"), self.lg_from,
                       QLabel("To"), self.lg_to, run):
            bar.addWidget(widget)
        bar.addStretch()
        bar.addWidget(export)
        bar.addWidget(prn)
        self.lg_table = _table()
        fill_table(self.lg_table, _LG_HEADERS, [])
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addLayout(bar)
        lay.addWidget(self.lg_table)
        return w

    def _lg_data(self):
        return [
            (r.entry_date, r.voucher_no, "", r.narration, r.debit, r.credit, r.balance)
            for r in self._lg_rows
        ]

    def _run_ledger(self) -> None:
        account_id = self.lg_account.currentData()
        if account_id is None:
            return
        ok, rows = call_service(self, self._reports.account_ledger, self._session,
                                account_id, _py(self.lg_from), _py(self.lg_to),
                                self.lg_cost_center.currentData())
        if ok:
            self._lg_rows = rows
            fill_table(self.lg_table, _LG_HEADERS, self._lg_data(), right_cols=(4, 5, 6))

    def _print_ledger(self, to_pdf: bool) -> None:
        if to_pdf:
            self._export_ledger("pdf")
        else:
            print_table(
                self, "Account ledger", _LG_HEADERS, self._lg_data(),
                subtitle=self._ledger_subtitle(), right_cols=(4, 5, 6),
            )

    def _ledger_subtitle(self) -> str:
        return (f"{self.lg_account.currentText()}  |  "
                f"{self.lg_cost_center.currentText()}  |  "
                f"{_py(self.lg_from):%d-%b-%Y} to {_py(self.lg_to):%d-%b-%Y}")

    def _export_ledger(self, file_format: str) -> None:
        export_table(
            self, "Account ledger", _LG_HEADERS, self._lg_data(),
            file_format, subtitle=self._ledger_subtitle(), right_cols=(4, 5, 6),
        )

    def _build_party_subledger(self, party_type: str) -> QWidget:
        as_of = _date_edit(QDate.currentDate())
        table = _table()
        fill_table(table, PARTY_SUBLEDGER_HEADINGS, [])
        run = QPushButton("Run")
        run.setObjectName("primary")
        run.clicked.connect(
            lambda: self._run_party_subledger(party_type, as_of, table)
        )
        bar = QHBoxLayout()
        bar.addWidget(QLabel("As of"))
        bar.addWidget(as_of)
        bar.addWidget(run)
        bar.addStretch()
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addLayout(bar)
        layout.addWidget(table)
        return page

    def _run_party_subledger(self, party_type, as_of, table) -> None:
        method = getattr(self._reports, f"{party_type}_subledger")
        ok, rows = call_service(
            self, method, self._session, _py(as_of)
        )
        if ok:
            fill_table(
                table,
                PARTY_SUBLEDGER_HEADINGS,
                [
                    (row.code, row.name, row.debit, row.credit, row.balance)
                    for row in rows
                ],
                right_cols=(2, 3, 4),
            )

    def refresh(self) -> None:
        ok, accounts = call_service(self, self._accounts.list_accounts, self._session)
        if ok:
            self.lg_account.clear()
            for a in accounts:
                self.lg_account.addItem(f"{a.code} - {a.name}", a.id)
        if self._bank_reconciliation is not None:
            ok, bank_accounts = call_service(
                self,
                self._bank_reconciliation.list_bank_accounts,
                self._session,
            )
            if ok:
                self.br_account.clear()
                for account in bank_accounts:
                    self.br_account.addItem(
                        f"{account.code} - {account.name}", account.id
                    )
        if self._cost_centers is not None:
            ok, centers = call_service(
                self, self._cost_centers.list_active, self._session
            )
            if ok:
                for combo in (self.tb_cost_center, self.lg_cost_center):
                    combo.clear()
                    combo.addItem("All cost centers", None)
                    for center in centers:
                        combo.addItem(
                            f'{center["code"]} - {center["name"]}', center["id"]
                        )
