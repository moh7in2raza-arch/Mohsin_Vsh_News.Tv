# Implementation Decisions

- Login lockout uses five consecutive failed password attempts and a 15-minute
  lockout. Expired lockouts reset the counter. Both failed and locked attempts
  are written to the audit log in the same UnitOfWork transaction as the
  account state change.
- Existing `users.failed_attempts` and `users.locked_until` columns are used;
  no schema change is needed for lockout behavior.
- `employee.sensitive_view` and `employee.sensitive_export` are separate
  permissions. The existing Admin role receives both; other roles see masked
  CNIC and salary values in employee listings and exports by default.
- Official employee document output requires `employee.sensitive_export`
  because the current application form includes personally identifying data.
- New password minimum length is 12 characters. A user must authenticate with
  their current password before changing it, including on forced password
  change.
- Phase 1 adds migration 0013 only for the employee sensitive-data permissions;
  existing migrations remain unchanged.
- Employee statuses follow the existing project values: Active, Inactive,
  Resigned, and Terminated. The live employee table had no rows when inspected.
- Employee attachments are limited to PDF, DOCX, JPG/JPEG, and PNG, up to 10
  MiB, and stored under the current Windows user's LocalAppData `VSH ERP`
  directory. Only `employee.document_view` roles can list or open attachments;
  upload requires `employee.manage`. The database retains attachment metadata
  and prevents employee deletion while attachments remain.
- Cost centers use unique, trimmed codes and names and are active on creation.
  Their management permission is granted to Admin; voucher and report roles
  can list active centers as needed for entry and filtering.
- Voucher-line cost-center allocation is optional for backward compatibility.
  Allocations are copied to posted journal lines and preserved on reversal;
  ledger and trial-balance filters operate on those posted journal lines.
- Account opening balances are signed amounts: positive values are debit
  balances and negative values are credit balances. Each balance has an
  effective date; current balances and reports include posted activity on and
  after that date. Existing accounts are backfilled to their earliest posted
  journal date (or the migration date when they have no postings).
- Customer and supplier masters use independent codes and are managed with
  `account.manage`. New Sales vouchers require an active customer and debit the
  receivables control account; new Purchase vouchers require an active supplier
  and credit the payables control account. Existing party names are retained
  and linked to generated `LEGACY-C-*` / `LEGACY-S-*` master codes by migration
  0017. Receipts and Payments can optionally link settlements to those masters.
- Tax codes are configured by Sales/Purchase type, rate (0–100%, four decimal
  places), and an active liability/asset account respectively. Tax is rounded
  to two decimal places from the revenue or purchase base; the service adds a
  generated tax line and adjusts the receivable/payable control line. Draft
  tax-line markers and adjustments allow safe recalculation when a draft is
  edited, while the posted journal retains ordinary balanced lines.
- Sales income lines and Purchase asset/expense lines require a positive
  quantity and nonnegative rate, each with at most four decimal places. The
  amount is calculated as quantity multiplied by rate and rounded to currency
  precision; it must match the line's debit or credit. Control and generated
  tax lines do not carry quantities. Migration 0019 stores these fields on
  draft voucher lines and posted journal lines, preserving them through
  reversals.
- The Balance Sheet uses each account's opening balance and posted activity
  through the selected date. Fixed assets are separated from other assets;
  liabilities and equity use their credit-normal presentation. Unclosed income
  and expense balances are combined as current period earnings under capital
  and reserves. The report shows a balance difference so imbalances remain
  visible rather than being hidden by a balancing plug.
- Bank statement lines are entered with a signed amount: positive increases
  the bank balance and negative decreases it. Matching requires the same active
  bank account and an exact signed amount. The statement line stores the
  reconciled flag and unique journal-line link; posted journal rows remain
  append-only, and their reconciled state is derived from that link. Accountant
  and Admin roles can manage matches; report access remains governed by
  `report.view`.
- `tools/validate_live_db.py` is a read-only command requiring schema version
  20 or newer. It checks balanced and valid journal entries, overall trial
  balance equality, and key accounting foreign-key relationships. It reports
  violations without attempting automatic repairs.
- Attendance import accepts CSV, XLS, and XLSX files with a mapped employee
  code, either a combined local punch date/time or separate date and time
  columns, and an optional device ID. Imports are limited to 20 MiB and 50,000
  non-empty rows; each row is logged, and database uniqueness on employee,
  timestamp, and device ID prevents duplicate punches. Batch counters are
  finalized in the same transaction as the import, with imported, duplicate,
  and rejected counts summing to the source row count. Offset-aware timestamps
  are rejected instead of silently shifting device-local attendance times.
  `attendance.import` is required for preview, import, and log access. Workbook
  support uses the `openpyxl` and `xlrd` dependencies declared in `pyproject.toml`.
- Payroll uses each employee's existing monthly salary as the base and records
  active salary-structure assignments with fixed monthly allowance and
  deduction components. Recorded attendance is the count of distinct local
  punch dates in the calendar month; paid days are capped at the configured
  working-day count. Base salary and each component are prorated by
  paid-days/working-days and rounded half-up to currency precision. Every
  active employee must be assigned before a monthly run can be generated, and
  only one run is allowed per month. Base pay and allowances debit configured
  expense accounts; deductions and net pay credit configured liability
  accounts. Posting reuses the existing voucher create/submit/approve/post
  workflow inside the payroll UnitOfWork transaction. The `payroll.manage`
  permission is granted to Admin and Accountant; voucher workflow permissions
  remain independently required to post. Payslips use the shared VSH PDF
  print/export workflow and contain only calculated payroll facts.
- HR Document Center decisions supplied on 2026-12-02:
  - The user selects the output path in a Save dialog, defaulting to
    `generated/hr_documents/`. Generated HR forms remain separate from employee
    file attachments.
  - Generated HR documents are not automatically deleted; no retention rule is
    applied.
  - Every HR document generation or export requires both `employee.manage` and
    `employee.sensitive_export`. These checks are enforced by the application
    service.
  - Required fields, mappings, and signature/approval areas are sourced only
    from each approved master. No placeholder document or inferred mapping is
    permitted.
  - The Employee Application Form is currently the only enabled HR document.
    The other 16 registry entries remain pending approved masters and cannot
    be generated.
- Windows pytest exit investigation on 2026-12-02:
  - The reported process status `-1073740791` is Windows status `0xC0000409`.
    It was not reproduced in this session: the existing Qt shell shutdown
    smoke test passed in 10 separate pytest processes (2 tests each), and the
    complete suite passed with 129 tests. The current release-build script
    also completed its full 129-test run and exited successfully.
  - The repository already contains an orderly Qt teardown fix in
    `Shell.shutdown()` and an existing `test_shell_smoke.py` regression test.
    The historical `docs/qt_crash_report.md` documents a distinct reproduced
    status, `0xC0000005`; that evidence does not establish the cause of
    `0xC0000409`.
  - No exact command, crash dump, native stack, or reproducible failure was
    available for `0xC0000409`. Its root cause remains undetermined; no
    speculative production change was made.
