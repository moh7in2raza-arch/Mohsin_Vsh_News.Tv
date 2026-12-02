import shiboken6
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QWidget


def test_qt_test_cleanup_destroys_windows_and_owned_timers(
    qt_app,
    dispose_qt_widgets,
):
    window = QWidget()
    timer = QTimer(window)
    timer.start(60_000)
    window.show()

    assert QApplication.instance() is qt_app
    assert window in qt_app.topLevelWidgets()
    assert timer.isActive()

    dispose_qt_widgets()

    assert not shiboken6.isValid(window)
    assert not shiboken6.isValid(timer)
    assert not qt_app.topLevelWidgets()
