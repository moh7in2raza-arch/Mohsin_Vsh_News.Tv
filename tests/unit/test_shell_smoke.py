import os
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QDialog

from src.app.application.session import Session
from src.app.main import Shell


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
    finally:
        shell.shutdown()


def test_shell_does_not_open_dashboard_before_required_password_change(monkeypatch):
    app = QApplication.instance() or QApplication([])

    class _Auth:
        logged_out = False

        def logout(self):
            self.logged_out = True

    class _RejectedPasswordDialog:
        DialogCode = QDialog.DialogCode

        def __init__(self, *args):
            pass

        def exec(self):
            return self.DialogCode.Rejected

    from src.app import main

    monkeypatch.setattr(main, "PasswordChangeDialog", _RejectedPasswordDialog)
    auth = _Auth()
    shell = Shell(SimpleNamespace(auth=auth))
    session = Session(1, "force-change", frozenset(), must_change_password=True)

    try:
        shell._open_main(session)
        app.processEvents()

        assert shell._main is None
        assert auth.logged_out
        assert shell.login.isVisible()
    finally:
        shell.shutdown()
