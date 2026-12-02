"""Permission codes used by the application layer (single source of truth)."""

VOUCHER_VIEW = "voucher.view"
VOUCHER_CREATE = "voucher.create"
VOUCHER_EDIT_DRAFT = "voucher.edit_draft"
VOUCHER_CHECK = "voucher.check"
VOUCHER_SUBMIT = "voucher.submit"
VOUCHER_APPROVE = "voucher.approve"
VOUCHER_POST = "voucher.post"
VOUCHER_REVERSE = "voucher.reverse"
VOUCHER_DELETE_DRAFT = "voucher.delete_draft"
ACCOUNT_VIEW = "account.view"
ACCOUNT_MANAGE = "account.manage"
REPORT_VIEW = "report.view"
EMPLOYEE_VIEW = "employee.view"
EMPLOYEE_MANAGE = "employee.manage"
EMPLOYEE_SENSITIVE_VIEW = "employee.sensitive_view"
EMPLOYEE_SENSITIVE_EXPORT = "employee.sensitive_export"
EMPLOYEE_DOCUMENT_VIEW = "employee.document_view"
COST_CENTER_MANAGE = "cost_center.manage"
TAX_CODE_MANAGE = "tax_code.manage"
BANK_RECONCILE_MANAGE = "bank_reconcile.manage"
ATTENDANCE_IMPORT = "attendance.import"
PAYROLL_MANAGE = "payroll.manage"

ALL = (
    VOUCHER_VIEW, VOUCHER_CREATE, VOUCHER_EDIT_DRAFT, VOUCHER_CHECK,
    VOUCHER_SUBMIT, VOUCHER_APPROVE,
    VOUCHER_POST, VOUCHER_REVERSE, VOUCHER_DELETE_DRAFT,
    ACCOUNT_VIEW, ACCOUNT_MANAGE, REPORT_VIEW,
    EMPLOYEE_VIEW, EMPLOYEE_MANAGE, EMPLOYEE_SENSITIVE_VIEW,
    EMPLOYEE_SENSITIVE_EXPORT, EMPLOYEE_DOCUMENT_VIEW, COST_CENTER_MANAGE,
    TAX_CODE_MANAGE,
    BANK_RECONCILE_MANAGE,
    ATTENDANCE_IMPORT,
    PAYROLL_MANAGE,
)