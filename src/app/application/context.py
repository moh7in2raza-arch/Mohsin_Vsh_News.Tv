"""
The bundle of services the UI receives.
UI code imports this module and application services,
never infrastructure.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.app.application.services.account_service import AccountService
    from src.app.application.services.bank_reconciliation_service import BankReconciliationService
    from src.app.application.services.attendance_import_service import (
        AttendanceImportService,
    )
    from src.app.application.services.auth_service import AuthService
    from src.app.application.services.cost_center_service import CostCenterService
    from src.app.application.services.employee_service import EmployeeService
    from src.app.application.services.hr_document_service import HrDocumentService
    from src.app.application.services.payroll_service import PayrollService
    from src.app.application.services.party_service import PartyService
    from src.app.application.services.tax_code_service import TaxCodeService
    from src.app.application.services.report_service import ReportService
    from src.app.application.services.voucher_service import VoucherService


@dataclass(frozen=True)
class Services:
    auth: "AuthService"
    vouchers: "VoucherService"
    accounts: "AccountService"
    reports: "ReportService"
    employees: "EmployeeService"
    company: "CompanyService | None" = None
    cost_centers: "CostCenterService | None" = None
    parties: "PartyService | None" = None
    tax_codes: "TaxCodeService | None" = None
    bank_reconciliation: "BankReconciliationService | None" = None
    attendance: "AttendanceImportService | None" = None
    payroll: "PayrollService | None" = None
    hr_documents: "HrDocumentService | None" = None

