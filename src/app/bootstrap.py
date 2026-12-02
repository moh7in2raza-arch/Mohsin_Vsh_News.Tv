"""
Composition root: the only place that wires infrastructure into services.
"""
from src.app.application.context import Services
from src.app.application.services.account_service import AccountService
from src.app.application.services.attendance_import_service import (
    AttendanceImportService,
)
from src.app.application.services.auth_service import AuthService
from src.app.application.services.bank_reconciliation_service import BankReconciliationService
from src.app.application.services.company_service import CompanyService
from src.app.application.services.cost_center_service import CostCenterService
from src.app.application.services.employee_service import EmployeeService
from src.app.application.services.hr_document_service import HrDocumentService
from src.app.application.services.party_service import PartyService
from src.app.application.services.payroll_service import PayrollService
from src.app.application.services.tax_code_service import TaxCodeService
from src.app.application.services.report_service import ReportService   
from src.app.application.services.voucher_service import VoucherService
from src.app.infrastructure.logging.setup import configure_logging


def start_logging():
    return configure_logging()


def build_services() -> Services:
    return Services(
        auth=AuthService(),
        vouchers=VoucherService(),
        accounts=AccountService(),
        reports=ReportService(),
        employees=EmployeeService(),
        company=CompanyService(),
        cost_centers=CostCenterService(),
        parties=PartyService(),
        tax_codes=TaxCodeService(),
        bank_reconciliation=BankReconciliationService(),
        attendance=AttendanceImportService(),
        payroll=PayrollService(),
        hr_documents=HrDocumentService(),
    )

