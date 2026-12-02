import os
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication

from src.app.application.services.hr_document_registry import HR_DOCUMENT_TYPES
from src.app.application.session import Session
from src.app.domain.security import permissions as P
from src.app.ui.hr_document_view import HrDocumentCenterView


class _HrDocumentService:
    def list_document_types(self, session):
        return [
            {
                "code": item.code,
                "title": item.title,
                "status": item.status,
                "enabled": item.enabled,
                "message": (
                    ""
                    if item.enabled
                    else "Pending approved master; generation is disabled."
                ),
            }
            for item in HR_DOCUMENT_TYPES
        ]

    def list_employees(self, session):
        return [
            {
                "employee_code": "EMP-7",
                "full_name": "Test Employee",
                "department": "News",
            }
        ]

    @staticmethod
    def default_output_directory():
        return os.getcwd() + "\\generated\\hr_documents"


def test_hr_document_center_disables_pending_types_and_actions():
    app = QApplication.instance() or QApplication([])
    service = _HrDocumentService()
    session = Session(
        7,
        "hr-user",
        frozenset(
            {
                P.EMPLOYEE_VIEW,
                P.EMPLOYEE_MANAGE,
                P.EMPLOYEE_SENSITIVE_EXPORT,
            }
        ),
    )
    view = HrDocumentCenterView(
        SimpleNamespace(hr_documents=service),
        session,
    )

    try:
        approved_index = view.document_type_picker.findData(
            "employee_application_form"
        )
        pending_index = view.document_type_picker.findData("appointment_letter")
        approved_item = view.document_type_picker.model().item(approved_index)
        pending_item = view.document_type_picker.model().item(pending_index)

        assert approved_item.isEnabled()
        assert not pending_item.isEnabled()
        assert pending_item.toolTip() == (
            "Pending approved master; generation is disabled."
        )
        assert view.generate_docx_button.isEnabled()

        view.document_type_picker.setCurrentIndex(pending_index)
        view._update_controls()
        assert not view.generate_docx_button.isEnabled()
        assert "Pending approved master" in view.status_label.text()
    finally:
        view.close()
        view.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()
