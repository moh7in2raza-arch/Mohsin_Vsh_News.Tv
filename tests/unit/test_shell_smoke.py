import os
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QPushButton

from src.app.application.session import Session
from src.app.main import Shell
from src.app.ui.main_window import _MODULE_REGISTRY


def test_shell_shows_dashboard_with_fake_services():
    app = QApplication.instance() or QApplication([])
    shell = Shell(SimpleNamespace(auth=object()))
    session = Session(1, "smoke-test", frozenset())

    try:
        shell.login.authenticated.emit(session)
        app.processEvents()

        assert shell._main.isVisible()
        assert shell._main._stack.currentWidget() is shell._main._dashboard
        assert shell._main._dashboard.isVisible()
        dashboard = shell._main._dashboard
        requested = []
        dashboard.module_requested.disconnect()
        dashboard.module_requested.connect(requested.append)

        nav_buttons = {
            button.text(): button
            for button in dashboard.findChildren(QPushButton, "dashboardNavButton")
        }
        assert {
            "Voucher Center",
            "Reports Center",
            "Employee Management",
        } <= nav_buttons.keys()
        destinations = {
            destination
            for _, links in dashboard.NAVIGATION
            for _, destination in links
        } | {
            item
            for module in dashboard.MODULES
            for item in module["items"]
        }
        assert destinations - {"Home"} <= _MODULE_REGISTRY.keys()

        nav_buttons["Voucher Center"].click()
        nav_buttons["Reports Center"].click()
        nav_buttons["Employee Management"].click()
        assert requested == ["Vouchers", "Reports", "Employees"]
    finally:
        shell._main.close()
        shell.login.close()
