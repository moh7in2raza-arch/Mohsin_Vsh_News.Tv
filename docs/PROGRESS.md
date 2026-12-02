# ERP Completion Progress

## Original phase-plan baseline (historical)

- [x] Repository state checked; `main` is clean and `git pull` reported up to date.
- [x] Full baseline test suite: 47 passed.
- [x] Live PostgreSQL schema version: 12.

## Current verified state

- [x] As of 2026-12-02, live PostgreSQL schema version: 24.
- [x] As of 2026-12-02, full pytest suite: 129 passed.
- [x] Repeated the Qt shell smoke test in 10 separate processes: 2 passed per
  run; every process exited 0. The separately reported `-1073740791`
  (`0xC0000409`) remains unreproduced; evidence is recorded in
  `docs/DECISIONS.md`.
- [x] Current `scripts\build_release.bat` completed its full test run and
  Windows packaging successfully; the bundle uses the current migration glob.
- [x] Attendance import and payroll implemented and committed; full suite: 111 passed.
- [x] Live PostgreSQL schema version: 24.
- [x] HR Document Center partial implementation; full suite: 120 passed; schema version remains 22.
- [x] Phase 6a database backup/restore commands implemented with custom-format archive verification, new-database-only restore, and live integrity validation; full suite: 125 passed; schema version remains 22.
- [x] Phase 6 packaging and release build verified: the current PyInstaller
  bundle includes 24 SQL migrations, required branding, voucher template, and
  approved HR master; Inno Setup installer compiled successfully.
- [x] Current full pytest suite: 129 passed.
- [x] Current live-database validation: schema version 24; accounting integrity checks pass.

## Voucher Management Finalization

- [x] Inspected the existing workflow, permissions, posting, repositories, ledger/report integration, PDF output, tests, and live schema; gap inventory is in `docs/reports/voucher_finalization_gap_report.md`.
- [x] Added the Checked approval stage, service permission/audit event, and Prepared/Checked UI labels; migration 0023 was applied through the backup-protected migrator and its archive was verified with `pg_restore --list`.
- [x] Added independent PV/RV/JV/CV sequences in migration 0024; the migration backup was verified, existing voucher rows/numbers remained unchanged, and Sales/Purchase still use the legacy shared sequence.
- [x] Full suite: 129 passed; live accounting integrity checks pass at schema version 24.
- [ ] Resolve the protected-template Letter page versus separate A4 V2 output before changing print layouts.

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
- [ ] Phase 5: partial — blocked on approved masters for 16 document types
  - [x] 5a Existing approved-form helper extraction to the application service layer; the UI import path remains backward compatible (111 tests pass; no migration; schema version 22)
  - [x] 5b Registry and generation engine: Employee Application Form only; the other 16 types are registered as pending, disabled in the UI, and rejected by the service; generation/export requires `employee.manage` and `employee.sensitive_export`; no migration (120 tests pass; schema version 22).
  - [ ] 5c Supply approved masters, mappings, required fields, and signature layouts for the 16 types listed in `docs/NEEDS_INPUT.md`.
  - [x] Output destination, no-auto-deletion, and permission decisions recorded in `docs/DECISIONS.md`. Generated HR documents use `generated/hr_documents/` by default and remain separate from employee attachments.
- [x] Phase 6: Backup, packaging, operations (revalidated 2026-12-02: 129 tests pass; schema version 24; target-machine checks remain on the supplied checklist)
  - [x] 6a PostgreSQL custom-format backup, archive verification, restore to a new database only, and restore integrity validation (125 tests pass; schema version 22)
  - [x] 6b PyInstaller and Inno Setup install/upgrade packaging, plus clean release build script (release build and installer compilation succeeded)
  - [x] 6c Clean-machine Word/PDF/print, install/upgrade, and backup/restore checklist supplied in `docs/CLEAN_MACHINE_TEST_CHECKLIST.md`
- [ ] Phase 7: Final report and active report headers refreshed (schema 24;
  129 tests). The dated UTF-16 `docs/scan_latest.md` snapshot remains
  historical and still contains its original schema/test figures.

Update this checklist after each slice is implemented, fully tested, and committed.
