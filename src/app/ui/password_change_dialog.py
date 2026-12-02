from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
)

from src.app.application.services.auth_service import AuthError


class PasswordChangeDialog(QDialog):
    def __init__(self, auth_service, session, parent=None):
        super().__init__(parent)
        self._auth = auth_service
        self._session = session
        self.session = None
        self.setWindowTitle("Change Password")
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Change your password before continuing."))

        form = QFormLayout()
        self.current_password = QLineEdit()
        self.current_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.new_password = QLineEdit()
        self.new_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm_password = QLineEdit()
        self.confirm_password.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Current password", self.current_password)
        form.addRow("New password", self.new_password)
        form.addRow("Confirm new password", self.confirm_password)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._change_password)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _change_password(self):
        if self.new_password.text() != self.confirm_password.text():
            QMessageBox.warning(self, "Change Password", "New passwords do not match.")
            return
        try:
            self.session = self._auth.change_password(
                self._session,
                self.current_password.text(),
                self.new_password.text(),
            )
        except AuthError as error:
            QMessageBox.warning(self, "Change Password", str(error))
            return
        self.accept()
