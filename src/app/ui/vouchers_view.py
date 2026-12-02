from PySide6.QtCore import QTemporaryFile, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from src.app.domain.security import permissions as P
from src.app.domain.workflow import can_transition
from src.app.ui.report_headings import VOUCHER_HEADINGS
from src.app.ui.support import (
    call_service,
    create_export_menu,
    export_table,
    fill_table,
)
from src.app.ui.voucher_dialog import VoucherDialog
from src.app.application.services.voucher_pdf_service import (
    VoucherPdfError,
    VoucherPdfService,
)
from src.app.application.services.voucher_v2_pdf_service import (
    VoucherV2PdfError,
    VoucherV2PdfService,
)

_HEADERS = VOUCHER_HEADINGS
_STATUS_FILTERS = (
    ("All", None),
    ("Prepared", "Draft"),
    ("Checked", "Checked"),
    ("Submitted (legacy)", "Submitted"),
    ("Approved", "Approved"),
    ("Posted", "Posted"),
    ("Reversed", "Reversed"),
    ("Deleted", "Deleted"),
)
_STATUS_LABELS = {
    "Draft": "Prepared",
    "Submitted": "Submitted (legacy)",
}


def _table() -> QTableWidget:
    t = QTableWidget()
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    return t


class VouchersView(QWidget):

    def __init__(self, services, session):
        super().__init__()
        self._vouchers = services.vouchers
        self._accounts = services.accounts
        self._cost_centers = getattr(services, "cost_centers", None)
        self._parties = getattr(services, "parties", None)
        self._tax_codes = getattr(services, "tax_codes", None)
        self._company = services.company
        self._session = session
        self._rows = []
        self._voucher_pdf = VoucherPdfService()
        self._voucher_pdf_v2 = VoucherV2PdfService()
        self._selected_voucher_detail = None
        self._preview_file = None

        self.status_filter = QComboBox()
        for label, value in _STATUS_FILTERS:
            self.status_filter.addItem(label, value)
        self.status_filter.currentIndexChanged.connect(self.refresh)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Voucher no., party, reference...")
        self.search_input.returnPressed.connect(self.refresh)
        self.btn_search = self._button("Search", self.refresh)
        self.btn_clear_search = self._button("Clear", self._clear_search)

        self.btn_new = self._button("New voucher", self._new, primary=True)
        self.btn_new_contra = self._button("New Contra", self._new_contra)
        self.btn_edit = self._button("Edit Prepared", self._edit_selected)
        self.btn_delete = self._button("Delete Prepared", self._delete_selected)
        self.btn_submit = self._button("Check", lambda: self._move("check"))
        self.btn_approve = self._button("Approve", lambda: self._move("approve"))
        self.btn_back = self._button(
            "Return to Prepared", lambda: self._move("return_to_draft")
        )
        self.btn_post = self._button("Post", lambda: self._move("post", confirm=True))
        self.btn_reverse = self._button("Reverse", lambda: self._move("reverse", confirm=True))
        self.btn_print = QToolButton()
        self.btn_print.setText("Export voucher")
        self.btn_print.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.btn_print.setMenu(create_export_menu(self.btn_print, self._export))
        self.btn_pdf_v2 = self._button(
            "Export PDF V2",
            self._export_pdf_v2,
        )

        bar = QHBoxLayout()
        bar.addWidget(QLabel("Status"))
        bar.addWidget(self.status_filter)
        bar.addWidget(QLabel("Search"))
        bar.addWidget(self.search_input)
        bar.addWidget(self.btn_search)
        bar.addWidget(self.btn_clear_search)
        bar.addStretch()
        for b in (self.btn_new, self.btn_new_contra, self.btn_edit, self.btn_delete, self.btn_submit, self.btn_approve, self.btn_back,
                  self.btn_post, self.btn_reverse, self.btn_print, self.btn_pdf_v2):
            bar.addWidget(b)

        self.table = QListWidget()
        self.table.currentRowChanged.connect(self._on_select)
        self.detail = _table()
        self._selected_detail = []
        fill_table(self.detail, _HEADERS, [])

        layout = QVBoxLayout(self)
        layout.addLayout(bar)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.detail, 2)
        self._update_buttons()

    def _button(self, text, handler, primary=False):
        b = QPushButton(text)
        if primary:
            b.setObjectName("primary")
        b.clicked.connect(handler)
        return b

    def _selected(self):
        r = self.table.currentRow()
        return self._rows[r] if 0 <= r < len(self._rows) else None

    def refresh(self) -> None:
        status = self.status_filter.currentData()
        ok, rows = call_service(
            self,
            self._vouchers.list_vouchers,
            self._session,
            status,
            self.search_input.text().strip() or None,
        )
        self._rows = rows if ok else []
        self.table.blockSignals(True)
        self.table.clear()
        for voucher in self._rows:
            display_status = _STATUS_LABELS.get(voucher.status, voucher.status)
            self.table.addItem(
                f"{voucher.voucher_type} | {voucher.voucher_no} | "
                f"{voucher.voucher_date:%d-%b-%Y} | "
                f"{voucher.narration or ''} | {display_status}"
            )
        self.table.setCurrentRow(-1)
        self.table.blockSignals(False)
        self.detail.clear()
        self.detail.setRowCount(0)
        self._selected_detail = []
        self._selected_voucher_detail = None
        if self._rows:
            self.table.setCurrentRow(0)
        else:
            self._update_buttons()

    def _on_select(self) -> None:
        self._update_buttons()
        v = self._selected()
        if v is None:
            self._selected_detail = []
            self._selected_voucher_detail = None
            self.detail.clear()
            self.detail.setRowCount(0)
            return
        ok, detail = call_service(self, self._vouchers.get_voucher, self._session, v.id)
        if ok:
            self._selected_voucher_detail = detail
            self._selected_detail = [
                (
                    line.account_code,
                    line.account_name,
                    line.description + (
                        f" [Cost center: {line.cost_center_label}]"
                        if line.cost_center_label
                        else ""
                    ),
                    line.debit,
                    line.credit,
                )
                for line in detail.lines
            ]
            fill_table(self.detail, _HEADERS, self._selected_detail, right_cols=(3, 4))
        else:
            self._selected_detail = []
            self._selected_voucher_detail = None
            self.detail.clear()
            self.detail.setRowCount(0)
        self._update_buttons()

    def _update_buttons(self) -> None:
        s = self._session
        v = self._selected()
        status = v.status if v else None

        def allowed(target, perm):
            return bool(status) and s.has(perm) and can_transition(status, target)

        self.btn_new.setEnabled(s.has(P.VOUCHER_CREATE))
        self.btn_new_contra.setEnabled(s.has(P.VOUCHER_CREATE))
        self.btn_edit.setEnabled(
            bool(v and status == "Draft" and s.has(P.VOUCHER_EDIT_DRAFT))
        )
        self.btn_delete.setEnabled(
            bool(v and status == "Draft" and s.has(P.VOUCHER_DELETE_DRAFT))
        )
        self.btn_submit.setEnabled(allowed("Checked", P.VOUCHER_CHECK))
        self.btn_approve.setEnabled(allowed("Approved", P.VOUCHER_APPROVE))
        self.btn_back.setEnabled(allowed("Draft", P.VOUCHER_APPROVE))
        self.btn_post.setEnabled(allowed("Posted", P.VOUCHER_POST))
        self.btn_reverse.setEnabled(allowed("Reversed", P.VOUCHER_REVERSE))
        self.btn_print.setEnabled(bool(self._selected_detail))
        self.btn_pdf_v2.setEnabled(bool(self._selected_detail))

    def _clear_search(self) -> None:
        self.search_input.clear()
        self.refresh()

    def _new(self, voucher_type: str | None = None) -> None:
        ok, accounts = call_service(self, self._accounts.list_accounts, self._session)
        if not ok:
            return
        if not accounts:
            QMessageBox.information(self, "No accounts",
                                    "At least two active PostgreSQL account heads are required.")
            return
        centers = self._list_cost_centers()
        customers = self._list_parties("customers")
        suppliers = self._list_parties("suppliers")
        tax_codes = self._list_tax_codes()
        dialog = VoucherDialog(
            accounts,
            self,
            voucher_type=voucher_type,
            cost_centers=centers,
            customers=customers,
            suppliers=suppliers,
            tax_codes=tax_codes,
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            ok, _ = call_service(self, self._vouchers.create_draft, self._session,
                                 **dialog.values())
            if ok:
                self.refresh()

    def _new_contra(self) -> None:
        self._new("Contra")

    def _edit_selected(self) -> None:
        selected = self._selected()
        if selected is None:
            return
        ok, accounts = call_service(
            self, self._accounts.list_accounts, self._session
        )
        if not ok or not accounts:
            if ok:
                QMessageBox.information(
                    self,
                    "No accounts",
                    "At least two active PostgreSQL account heads are required.",
                )
            return
        ok, detail = call_service(
            self, self._vouchers.get_voucher, self._session, selected.id
        )
        if not ok:
            return
        dialog = VoucherDialog(
            accounts, self, voucher=detail,
            cost_centers=self._list_cost_centers(),
            customers=self._list_parties("customers"),
            suppliers=self._list_parties("suppliers"),
            tax_codes=self._list_tax_codes(),
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            ok, _ = call_service(
                self,
                self._vouchers.update_draft,
                self._session,
                selected.id,
                **dialog.values(),
            )
            if ok:
                self.refresh()

    def _list_cost_centers(self):
        if self._cost_centers is None:
            return []
        ok, centers = call_service(
            self, self._cost_centers.list_active, self._session
        )
        return centers if ok else []

    def _list_parties(self, party_type: str):
        if self._parties is None:
            return []
        method = getattr(self._parties, f"list_{party_type}")
        ok, parties = call_service(self, method, self._session)
        return parties if ok else []

    def _list_tax_codes(self):
        if self._tax_codes is None:
            return []
        ok, codes = call_service(
            self, self._tax_codes.list_active, self._session
        )
        return codes if ok else []

    def _move(self, action: str, confirm: bool = False) -> None:
        v = self._selected()
        if v is None:
            return
        if confirm and QMessageBox.question(
            self, "Confirm", f"{action.capitalize()} voucher {v.voucher_no}?"
        ) != QMessageBox.StandardButton.Yes:
            return
        ok, _ = call_service(self, getattr(self._vouchers, action), self._session, v.id)
        if ok:
            self.refresh()

    def _delete_selected(self) -> None:
        voucher = self._selected()
        if voucher is None:
            return
        if QMessageBox.question(
            self, "Delete draft",
            f"Delete draft voucher {voucher.voucher_no}? This cannot be undone.",
        ) != QMessageBox.StandardButton.Yes:
            return
        ok, _ = call_service(
            self, self._vouchers.delete_draft, self._session, voucher.id
        )
        if ok:
            self.refresh()

    def _export(self, file_format: str) -> None:
        selected = self._selected()
        if file_format in ("pdf", "print"):
            if selected is None:
                QMessageBox.information(self, "Voucher", "Select a voucher to export.")
                return
            preview_file = None
            if file_format == "pdf":
                path, _ = QFileDialog.getSaveFileName(
                    self,
                    f"Save {selected.voucher_type.lower()} voucher",
                    f"{selected.voucher_no}.pdf",
                    "PDF (*.pdf)",
                )
                if not path:
                    return
                if not path.lower().endswith(".pdf"):
                    path += ".pdf"
            else:
                preview_file = QTemporaryFile("VSH-voucher-XXXXXX.pdf", self)
                if not preview_file.open():
                    QMessageBox.critical(
                        self, "Voucher PDF", "Could not create a temporary PDF for preview."
                    )
                    return
                path = preview_file.fileName()
                preview_file.close()
            ok, detail = call_service(
                self, self._vouchers.get_voucher, self._session, selected.id
            )
            if not ok:
                if preview_file is not None:
                    preview_file.remove()
                return
            try:
                self._voucher_pdf.generate(
                    detail,
                    self._company.get_profile(self._session),
                    path,
                )
            except VoucherPdfError as ex:
                if preview_file is not None:
                    preview_file.remove()
                QMessageBox.critical(self, "Voucher PDF", str(ex))
                return
            if preview_file is not None:
                if not QDesktopServices.openUrl(QUrl.fromLocalFile(path)):
                    preview_file.remove()
                    QMessageBox.critical(
                        self, "Voucher PDF", "Could not open the voucher PDF preview."
                    )
                    return
                if self._preview_file is not None:
                    self._preview_file.remove()
                self._preview_file = preview_file
                return
            QMessageBox.information(
                self, "Saved", f"Voucher saved to:\n{path}"
            )
            return
        title = f"Voucher {selected.voucher_no}" if selected is not None else "Voucher"
        export_table(
            self, title, _HEADERS, self._selected_detail, file_format,
            subtitle=selected.narration or "" if selected is not None else "",
            right_cols=(3, 4),
        )

    def _export_pdf_v2(self) -> None:
        selected = self._selected()
        if selected is None:
            QMessageBox.information(self, "Voucher", "Select a voucher to export.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            f"Save {selected.voucher_type.lower()} voucher PDF V2",
            f"{selected.voucher_no}_v2.pdf",
            "PDF (*.pdf)",
        )
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        ok, detail = call_service(
            self,
            self._vouchers.get_voucher,
            self._session,
            selected.id,
        )
        if not ok:
            return
        try:
            self._voucher_pdf_v2.generate(
                detail,
                self._company.get_profile(self._session),
                path,
            )
        except VoucherV2PdfError as ex:
            QMessageBox.critical(self, "Voucher PDF V2", str(ex))
            return
        QMessageBox.information(self, "Saved", f"Voucher PDF V2 saved to:\n{path}")
