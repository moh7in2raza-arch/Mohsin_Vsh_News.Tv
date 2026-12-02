# ERP Completion Progress

## Live baseline

- [x] Repository state checked; `main` is clean and `git pull` reported up to date.
- [x] Full baseline test suite: 47 passed.
- [x] Live PostgreSQL schema version: 12.

## Current verified state

- [x] Attendance import and payroll implemented and committed; full suite: 111 passed.
- [x] Live PostgreSQL schema version: 22.

## Phases

- [x] Phase 1: Security and session controls (58 tests pass; schema version 13)
- [x] Phase 2: Employee module hardening (74 tests pass; schema version 14)
- [x] Phase 3: Accounting gaps
  - [x] 3a Cost centers (81 tests pass; schema version 15)
  - [x] 3b Opening balances and current balance (84 tests pass; schema version 16)
  - [x] 3c Customer/supplier subledgers (87 tests pass; schema version 17)
  - [x] 3d Tax codes and calculation (90 tests pass; schema version 18)
  - [x] 3e Sales/Purchase quantity, rate, and amount (93 tests pass; schema version 19)
  - [x] 3f Balance Sheet and PDF export (94 tests pass; schema version 19)
  - [x] 3g Bank Reconciliation (95 tests pass; schema version 20)
  - [x] 3h Live-database validation script (96 tests pass; schema version 20; live checks pass)
- [x] Phase 4: Attendance and payroll (111 tests pass; schema version 22)
  - [x] iVMS CSV/XLS/XLSX attendance import, row validation, duplicate protection, and import logs (105 tests pass; schema version 21)
  - [x] Salary structures, attendance-based calculations, payroll runs, payslip PDF export, and accounting voucher posting
- [ ] Phase 5: HR Document Center
  - [x] 5a Existing approved-form helper extraction to the application service layer; the UI import path remains backward compatible (111 tests pass; no migration; schema version 22)
  - [ ] 5b HR Document Center generation is blocked pending approved masters and mappings for the 16 types in `docs/hr_template_inventory.md`. Do not generate placeholders or show pending types as available.
  - [ ] Approval input: approved wording/layout, exact mapped and required fields, blank signature/approval areas, access classification/permissions, and retention requirements for each generated document type.
  - [ ] The existing Employee Application Form remains the only approved HR master and continues to require `employee.sensitive_export`. Employee file attachments are a separate workflow with the existing LocalAppData, 10 MiB, PDF/DOCX/JPG/JPEG/PNG and role rules in `docs/DECISIONS.md`; no retention period is recorded there.
- [ ] Phase 6: Backup, packaging, operations
- [ ] Phase 7: Documentation cleanup and final report

Update this checklist after each slice is implemented, fully tested, and committed.
