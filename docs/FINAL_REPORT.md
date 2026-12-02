# ERP completion report

## Current verification

- PostgreSQL schema version: **22**.
- Full test suite: **125 passed**.
- Live read-only validator: **passed**; double-entry journal checks, trial
  balance, voucher/account references, chart headers, party/tax references,
  cost-center references, and bank reconciliation consistency passed.
- No migration was needed or applied in Phases 5–7.
- PyInstaller bundled the application, 22 SQL migrations, branding, voucher
  template, and approved Employee Application Form master. Inno Setup compiled
  `dist\installer\ERPOffice-Setup.exe`.
- The clean-machine install/upgrade, Word/PDF/print, and actual backup/restore
  workflow still require execution using
  `docs\CLEAN_MACHINE_TEST_CHECKLIST.md`.

## Phase status

| Phase | Status |
|---|---|
| 1 — Security and session controls | Complete |
| 2 — Employee module hardening | Complete |
| 3 — Accounting gaps | Complete; schema 20 at phase completion |
| 4 — Attendance and payroll | Complete; schema 22 |
| 5 — HR Document Center | Partial: Employee Application Form enabled; 16 types blocked on approved masters and mappings |
| 6 — Backup, packaging, operations | Implementation and build complete; clean-machine checklist awaits execution |
| 7 — Documentation cleanup | Complete |

## Phase commits

| Phase/slice | Commit | Subject |
|---|---|---|
| 1 | `3a24a4c` | Harden authentication and employee data access |
| 2 | `1751478` | Harden employee management workflows |
| 3a | `7eeacce` | Add cost center allocation and reporting |
| 3b | `c7d96a4` | Add opening balances to account reporting |
| 3c | `deedf09` | Add customer and supplier subledgers |
| 3d | `ad12417` | Add configurable Sales and Purchase tax |
| 3e | `99ba9d7` | Add quantities and rates to Sales and Purchase |
| 3f | `de13b9b` | Add Balance Sheet reporting and PDF export |
| 3g | `91cba6e` | Add bank statement reconciliation workflow |
| 3h | `b50828b` | Add read-only live accounting validator |
| 4 — Attendance | `84d5b45` | Add iVMS attendance import |
| 4 — Payroll | `b3b663f` | Add attendance-based payroll processing |
| 5 — Word helper extraction | `b9d57f5` | Refactor employee document helpers into service layer |
| 5 — HR Document Center | `c2f7d8c` | Add approved-master HR document center |
| 6a — Backup/restore | `c6ebe05` | Add verified PostgreSQL backup and restore tools |
| 6b/c — Packaging/operations | `502fd72` | Finalize Windows release packaging and operations checklist |

## Outstanding approved inputs

The following 16 types remain disabled. For **each** type, supply the final
approved DOCX master and version, an explicit source-to-master field map, the
master-defined required/optional fields and validation, and the exact
signature/approval/blank-area layout. Supply the final filename with each
master. No placeholder templates or wording are generated.

- Appointment Letter
- Offer Letter
- Employment Contract
- Salary Certificate
- Experience Certificate
- NOC Certificate
- Leave Approval Letter
- Promotion Letter
- Increment Letter
- Transfer Letter
- Warning Letter
- Show Cause Notice
- Termination Letter
- Resignation Acceptance Letter
- Relieving Letter
- Clearance Form

The per-type input matrix is maintained in `docs\NEEDS_INPUT.md`. Generated HR
documents continue to use the approved Employee Application Form only.
