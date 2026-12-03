import os
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QTabWidget

from src.app.application.dto import GeneralLedgerRow
from src.app.application.session import Session
from src.app.domain.security import permissions as P
from src.app.ui.reports_view import ReportsView


class _Reports:
    def __init__(self):
        self.general_ledger_request = None

    def general_ledger(self, session, date_from, date_to):
        self.general_ledger_request = (session, date_from, date_to)
        return [
            GeneralLedgerRow(
                "1000",
                "Cash",
                Decimal("100.00"),
                Decimal("25.00"),
                Decimal("0.00"),
                Decimal("125.00"),
            )
        ]


def test_reports_view_runs_and_displays_general_ledger():
    app = QApplication.instance() or QApplication([])
    reports = _Reports()
    session = Session(1, "accountant", frozenset({P.REPORT_VIEW}))
    view = ReportsView(
        SimpleNamespace(
            reports=reports,
            accounts=SimpleNamespace(),
        ),
        session,
    )

    try:
        tabs = view.findChild(QTabWidget)
        assert tabs is not None
        assert [tabs.tabText(index) for index in range(tabs.count())] == [
            "Trial balance",
            "General ledger",
            "Account ledger",
        ]

        view.gl_from.setDate(view.gl_to.date())
        requested_date = date(
            view.gl_from.date().year(),
            view.gl_from.date().month(),
            view.gl_from.date().day(),
        )
        view.gl_run_button.click()

        assert reports.general_ledger_request == (
            session,
            requested_date,
            requested_date,
        )
        assert view.gl_table.rowCount() == 2
        assert view.gl_table.item(0, 0).text() == "1000"
        assert view.gl_table.item(0, 2).text() == "100.00 Dr"
        assert view.gl_table.item(0, 5).text() == "125.00 Dr"
        assert view.gl_table.item(1, 1).text() == "TOTAL"
    finally:
        view.close()
        app.processEvents()
