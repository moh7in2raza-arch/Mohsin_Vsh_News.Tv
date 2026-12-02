import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication


def _dispose_top_level_widgets(app: QApplication) -> None:
    for widget in tuple(app.topLevelWidgets()):
        widget.close()
        widget.deleteLater()

    QCoreApplication.sendPostedEvents(
        None,
        QEvent.Type.DeferredDelete,
    )
    app.processEvents()
    QCoreApplication.sendPostedEvents(
        None,
        QEvent.Type.DeferredDelete,
    )
    app.processEvents()


@pytest.fixture(scope="session", autouse=True)
def qt_app():
    app = QApplication.instance() or QApplication([])
    yield app
    _dispose_top_level_widgets(app)


@pytest.fixture(autouse=True)
def _cleanup_qt_widgets_between_tests(qt_app):
    yield
    _dispose_top_level_widgets(qt_app)


@pytest.fixture
def dispose_qt_widgets(qt_app):
    return lambda: _dispose_top_level_widgets(qt_app)
