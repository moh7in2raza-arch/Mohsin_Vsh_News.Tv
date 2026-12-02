"""
One database transaction per business operation (ADR-0001 s.4):
business rows and audit rows commit or roll back together.
"""

from src.app.infrastructure.database.connection import get_connection

from src.app.infrastructure.repositories.company_repository import CompanyRepository
from src.app.infrastructure.repositories.account_repository import (
    AccountRepository,
)
from src.app.infrastructure.repositories.audit_repository import (
    AuditRepository,
)
from src.app.infrastructure.repositories.permission_repository import (
    PermissionRepository,
)
from src.app.infrastructure.repositories.report_repository import (
    ReportRepository,
)
from src.app.infrastructure.repositories.voucher_repository import (
    VoucherRepository,
)
from src.app.infrastructure.repositories.employee_repository import (
    EmployeeRepository,
)
from src.app.infrastructure.repositories.user_repository import UserRepository
from src.app.infrastructure.repositories.cost_center_repository import (
    CostCenterRepository,
)
from src.app.infrastructure.repositories.party_repository import PartyRepository
from src.app.infrastructure.repositories.tax_code_repository import (
    TaxCodeRepository,
)
from src.app.infrastructure.repositories.bank_reconciliation_repository import (
    BankReconciliationRepository,
)
from src.app.infrastructure.repositories.attendance_repository import (
    AttendanceRepository,
)
from src.app.infrastructure.repositories.payroll_repository import (
    PayrollRepository,
)


class UnitOfWork:
    def __init__(self, connection=None):
        self._external = connection
        self._conn = None
        self._tx = None

    @property
    def connection(self):
        if self._conn is None:
            raise RuntimeError("UnitOfWork has not been entered.")
        return self._conn

    def __enter__(self):
        self._conn = (
            self._external
            if self._external is not None
            else get_connection()
        )

        self._tx = self._conn.transaction()
        self._tx.__enter__()

        self.vouchers = VoucherRepository(self._conn)
        self.accounts = AccountRepository(self._conn)
        self.audit = AuditRepository(self._conn)
        self.permissions = PermissionRepository(self._conn)
        self.reports = ReportRepository(self._conn)
        self.company = CompanyRepository(self._conn)
        self.users = UserRepository(self._conn)
        self.cost_centers = CostCenterRepository(self._conn)
        self.parties = PartyRepository(self._conn)
        self.tax_codes = TaxCodeRepository(self._conn)
        self.bank_reconciliation = BankReconciliationRepository(self._conn)
        self.attendance = AttendanceRepository(self._conn)
        self.payroll = PayrollRepository(self._conn)

        # HR
        self.employees = EmployeeRepository(self._conn)

        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            return self._tx.__exit__(exc_type, exc, tb)
        finally:
            if self._external is None and self._conn is not None:
                self._conn.close()
                