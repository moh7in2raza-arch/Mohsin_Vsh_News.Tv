# ERP Project Completion Report

## Current verification

As of 2026-12-02:

- Live PostgreSQL schema version: **24**.
- Full pytest suite: **129 passed**.
- `scripts\build_release.bat` completed the full test run and current Windows
  packaging build successfully.
- Existing live accounting validation at schema 24 passed. No database
  migration was required by Phases 5–7.
- `requirements.txt` remains a pre-existing, unrelated worktree change and was
  not modified or included in the documented commits.

The current release build uses the PyInstaller spec's migration-file glob and
packages all **24 SQL migrations**, rather than the earlier 22-migration
snapshot.

## Phase status

| Phase | Status |
|---|---|
| 1 — Security and session controls | Complete |
| 2 — Employee module hardening | Complete |
| 3 — Accounting gaps | Complete; schema 20 at phase completion |
| 4 — Attendance and payroll | Complete; schema 22 at phase completion |
| 5 — HR Document Center | Partial: Employee Application Form enabled; 16 document types await approved masters and mappings |
| 6 — Backup, packaging, operations | Backup/restore tools, restore validator, PyInstaller/Inno Setup packaging, release build, and clean-machine checklist implemented; current release build succeeds |
| 7 — Documentation cleanup | Partial: final report and active report headers refreshed; the dated UTF-16 scan snapshot still contains its historical figures |

Phase 6 clean-machine checks (install/upgrade, Word/PDF/print, and an actual
backup/restore verification on the target machine) remain for the operator;
see `docs\CLEAN_MACHINE_TEST_CHECKLIST.md`. The automated restore routine
restores only into a new database and runs the live integrity validator.

## Commit list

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
| Documentation refresh | `b70b0e6` | Refresh project reports and publish completion status |
| Voucher finalization | `b6f8c67` | Finalize voucher checks and numbering |

The current documentation edits are not yet represented by a commit. The last
confirmed repository commit at the beginning of this task was `b6f8c67`.

## Open inputs: HR document masters

The Employee Application Form is the only enabled HR document. For each of
these 16 disabled types, supply the final approved DOCX master and version, an
explicit source-to-location field map, master-defined required/optional fields
and validation, and exact signature/approval/blank-area layout. No placeholder
wording, template, or inferred mapping is used.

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

The detailed per-type checklist is in `docs\NEEDS_INPUT.md`.

## Voucher management decisions awaiting approval

- Whether numbering resets by financial year.
- Authoritative currency and decimal precision.
- Whether preparer, checker, and approver must be different users.
- Rejection and resubmission rules.
- Cancellation and reversal reasons and approval requirements.
- Whether amount-in-words is required and its approved wording.
- Canonical voucher print page/layout: the protected template is US Letter,
  while the separate V2 output is A4. Direct-printer behavior also remains
  distinct from the existing PDF save and viewer preview.

## Windows pytest native exit status

The reported `-1073740791` (`0xC0000409`) was not reproduced: the existing Qt
shell smoke tests passed in 10 independent processes, and the full suite passed
with 129 tests. The earlier, distinct `0xC0000005` Qt teardown failure has a
production shutdown fix and regression smoke test documented in
`docs\qt_crash_report.md`. No exact command, crash dump, or native stack was
available for `0xC0000409`; its cause remains undetermined, as recorded in
`docs\DECISIONS.md`.
