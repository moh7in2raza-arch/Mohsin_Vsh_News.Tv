from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QWidget

from src.app.ui.password_change_dialog import PasswordChangeDialog


def test_password_change_dialog_uses_readable_theme_over_parent_stylesheet():
    app = QApplication.instance() or QApplication([])
    parent = QWidget()
    parent.setStyleSheet(
        "QWidget { color: #F8FAFC; } "
        "QLineEdit { background-color: #FFFFFF; color: #F8FAFC; }"
    )
    dialog = PasswordChangeDialog(object(), object(), parent)

    try:
        stylesheet = dialog.styleSheet()
        assert "QDialog" in stylesheet
        assert "background-color: #111827;" in stylesheet
        assert "QLabel" in stylesheet
        assert "color: #F8FAFC;" in stylesheet
        assert "QLineEdit" in stylesheet
        assert "background-color: #FFFFFF;" in stylesheet
        assert "color: #0F172A;" in stylesheet
        assert "border: 1px solid #475569;" in stylesheet
        assert "QPushButton#acceptButton" in stylesheet
        assert "QPushButton#cancelButton" in stylesheet

        buttons = dialog.findChild(QDialogButtonBox)
        assert buttons is not None
        assert buttons.button(QDialogButtonBox.StandardButton.Ok).objectName() == (
            "acceptButton"
        )
        assert buttons.button(
            QDialogButtonBox.StandardButton.Cancel
        ).objectName() == "cancelButton"
    finally:
        parent.close()
        parent.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()
