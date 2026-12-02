"""VSH NEWS TV dashboard and module launcher."""
from PySide6.QtCore import Signal
from src.app.domain.security import permissions as P
from src.app.ui.accounts_view import AccountsView
from src.app.ui.attendance_view import AttendanceView
from src.app.ui.cost_centers_view import CostCentersView
from src.app.ui.payroll_view import PayrollView
from src.app.ui.project_status_view import ProjectStatusView
from src.app.ui.party_master_view import CustomersView, SuppliersView
from src.app.ui.tax_codes_view import TaxCodesView
from PySide6.QtWidgets import (
    QHBoxLayout,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QStatusBar,
    QWidget,
)

from src.app.ui.admin_views import (
    CompanyProfileView,
    DatabaseBackupView,
    SystemSettingsView,
    UsersRolesView,
)
from src.app.ui.dashboard_view import DashboardView
from src.app.ui.employees_view import EmployeesView
from src.app.ui.hr_document_view import HrDocumentCenterView
from src.app.ui.module_shell import VshModuleShellWindow
from src.app.ui.reports_view import ReportsView
from src.app.ui.vouchers_view import VouchersView

_EMPLOYEE_VIEW = getattr(P, "EMPLOYEE_VIEW", "employee.view")
_USER_MANAGE = getattr(P, "USER_MANAGE", "user.manage")
_BACKUP_RUN = getattr(P, "BACKUP_RUN", "backup.run")

_MODULE_REGISTRY = {
    "Accounts": (P.ACCOUNT_VIEW, "master_data", "Chart of Accounts", AccountsView, "Active Chart of Accounts", False),
    "Chart of accounts": (P.ACCOUNT_VIEW, "master_data", "Chart of Accounts", AccountsView, "Active Chart of Accounts", False),
    "Cost Centers": (P.COST_CENTER_MANAGE, "master_data", "Cost Centers", CostCentersView, "Cost Center Master", False),
    "Tax Codes": (P.TAX_CODE_MANAGE, "master_data", "Tax Codes", TaxCodesView, "Sales and Purchase Tax Setup", False),
    "Employees": (_EMPLOYEE_VIEW, "master_data", "Employee Directory", EmployeesView, "Staff & HR Master", False),
    "HR Documents": (_EMPLOYEE_VIEW, "hr_payroll", "HR Document Center", HrDocumentCenterView, "Approved Employee Forms", False),
    "Customers": (P.ACCOUNT_MANAGE, "master_data", "Customers Master", CustomersView, "Receivable Sub-Ledger", False),
    "Suppliers": (P.ACCOUNT_MANAGE, "master_data", "Suppliers Master", SuppliersView, "Payable Sub-Ledger", False),
    "Vouchers": (P.VOUCHER_VIEW, "transactions", "Vouchers & Journal Entries", VouchersView, "All Vouchers", False),
    "Payment": (P.VOUCHER_VIEW, "transactions", "Payment Vouchers", VouchersView, "Payment Vouchers", False),
    "Receipt": (P.VOUCHER_VIEW, "transactions", "Receipt Vouchers", VouchersView, "Receipt Vouchers", False),
    "Journal": (P.VOUCHER_VIEW, "transactions", "Journal Vouchers", VouchersView, "General Journal", False),
    "Sales": (P.VOUCHER_VIEW, "transactions", "Sales Vouchers", VouchersView, "Sales & Advertising", False),
    "Purchase": (P.VOUCHER_VIEW, "transactions", "Purchase Vouchers", VouchersView, "Purchase Vouchers", False),
    "Reports": (P.REPORT_VIEW, "reports", "Financial Reports", ReportsView, "Trial Balance & Account Ledger", True),
    "Ledger": (P.REPORT_VIEW, "reports", "General & Account Ledger", ReportsView, "Account Ledger", True),
    "Trial Balance": (P.REPORT_VIEW, "reports", "Trial Balance", ReportsView, "As-Of Date Trial Balance", True),
    "P&L Statement": (P.REPORT_VIEW, "reports", "Profit & Loss Statement", ReportsView, "Income & Expense Summary", True),
    "Balance Sheet": (P.REPORT_VIEW, "reports", "Balance Sheet", ReportsView, "Assets, Liabilities & Equity", True),
    "Statements": (P.REPORT_VIEW, "reconcile", "Account Statements", ReportsView, "Statement Mode", True),
    "Reconcile": (P.REPORT_VIEW, "reconcile", "Bank & Ledger Reconciliation", ReportsView, "Reconciliation Criteria", True),
    "Attendance": (P.ATTENDANCE_IMPORT, "hr_payroll", "Staff Attendance", AttendanceView, "iVMS Attendance Import", False),
    "Payroll": (P.PAYROLL_MANAGE, "hr_payroll", "Monthly Payroll", PayrollView, "Payroll Processing", False),
    "Salary Reports": (P.PAYROLL_MANAGE, "hr_payroll", "Salary Reports", PayrollView, "Payroll Register & Payslips", False),
    "Users & Roles": (_USER_MANAGE, "admin", "Users & Roles Administration", UsersRolesView, "RBAC Security", False),
    "System Settings": (_USER_MANAGE, "admin", "System Settings", SystemSettingsView, "ERP Configuration", False),
    "Company Profile": (_USER_MANAGE, "admin", "Company Profile", CompanyProfileView, "Company Profile", False),
    "Backup Database": (_BACKUP_RUN, "admin", "Database Backup (PostgreSQL)", DatabaseBackupView, "PostgreSQL Backup", False),
    "Restore Database": (_BACKUP_RUN, "admin", "Database Restore", DatabaseBackupView, "PostgreSQL Restore", False),
    "Ad Schedules": (P.VOUCHER_VIEW, "hr_payroll", "Media Ad Schedules", VouchersView, "Broadcast Advertising Schedule", False),
    "Program Logs": (P.REPORT_VIEW, "hr_payroll", "Broadcast Program Logs", ReportsView, "Transmission & Program Log", False),
    "Client Billing": (P.VOUCHER_VIEW, "transactions", "Media Client Billing", VouchersView, "Agency & Client Billing", False),
    "Project Status": (P.REPORT_VIEW, "admin", "Project Status Center", ProjectStatusView, "ERP Health Dashboard", False),
}


class VshNewsMainWindow(QMainWindow):
    """Top-level VSH NEWS TV dashboard shown after authentication."""

    logged_out = Signal()

    def __init__(self, services, session):
        super().__init__()
        self._services = services
        self._session = session
        self._open_windows: dict[str, VshModuleShellWindow] = {}

        self.setWindowTitle("VSH NEWS TV — Dashboard")
        self.resize(1440, 900)
        self.setMinimumSize(1100, 700)

        self._dashboard = DashboardView(session)
        self._dashboard.module_requested.connect(self._open_dashboard_module)
        
        central = QWidget()
        central.setObjectName("shell")
        
        row = QHBoxLayout(central)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        self._stack = QStackedWidget()
        self._stack.addWidget(self._dashboard)
        row.addWidget(self._stack, 1)
        
        self.setCentralWidget(central)

        status = QStatusBar()
        status.showMessage(
            "Database: Connected (PostgreSQL)  |  System Ready  |  "
            "VSH NEWS TV — Working for a Better Tomorrow"
        )
        self.setStatusBar(status)
        self.setStyleSheet("""
            QWidget#shell { background: #1E293B; }
            
            QStatusBar {
                background: #0F172A; color: #F8FAFC;
                border-top: 1px solid #DC2626; font-size: 11px;
            }
        """)

    def _open_dashboard_module(self, module_name: str) -> None:
        if module_name == "Home":
            self._dashboard.refresh()
            return
        if module_name == "Exit":
            self.close()
            return

        spec = _MODULE_REGISTRY.get(module_name)
        if spec is None:
            QMessageBox.information(
                self,
                module_name,
                f"{module_name} module is not available.",
            )
            return

        permission, category, title, view_class, criteria_note, maximized = spec
        if permission and not self._session.has(permission):
            QMessageBox.warning(
                self,
                "Access Denied",
                f"Your role does not have permission ({permission}) for {title}.",
            )
            return

        existing = self._open_windows.get(title)
        if existing is not None:
            if not existing.isVisible():
                existing.showMaximized() if maximized else existing.show()
            existing.raise_()
            existing.activateWindow()
            return

        if module_name == "Restore Database":
            view = view_class(self._services, self._session, restore_mode=True)
        else:
            view = view_class(self._services, self._session)

        refresh = getattr(view, "refresh", None)
        if callable(refresh):
            refresh()

        window = VshModuleShellWindow(
            session=self._session,
            title=title,
            category=category,
            content_widget=view,
            criteria_note=criteria_note,
            maximized=maximized,
        )
        self._open_windows[title] = window

    def _dispose_module_windows(self) -> None:
        for window in list(self._open_windows.values()):
            window.close()
            window.deleteLater()
        self._open_windows.clear()

    def shutdown(self) -> None:
        self._dispose_module_windows()
        self.close()

    def _logout(self) -> None:
        self._services.auth.logout()
        self._dispose_module_windows()
        self.logged_out.emit()
        self.close()


# Keep the prior import name available to existing callers.
MainWindow = VshNewsMainWindow
