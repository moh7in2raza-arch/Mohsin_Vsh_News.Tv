# Audit follow-up

## A. ADR-0001 text
# ADR-0001: Canonical Technology Stack

Status: Approved
Project: ERP Office Management
Project Root: C:\Mohsin_Vsh_News.tv

## 1. Platform Requirements
- Windows 10 64-bit, version 2004 or later, build 19041+.
- Hyper-V virtualization support.
- WSL2 mandatory.

## 2. Development Stack
- Python 3.12, 64-bit.
- Python executable added to system PATH.
- PySide6 desktop application framework.
- PostgreSQL database.
- Visual Studio Code with interactive debugging.
- Inno Setup 6.3 or higher.

## 3. Installer Compiler
Required deployment path:
C:\Program Files (x86)\Inno Setup 6\ISCC.exe

Existing compiler location to verify:
C:\Users\HP\Downloads\VSH_Accounting\Inno Setup 6\ISCC.exe

## 4. Application Architecture
- ui/
- application/
- domain/
- infrastructure/

The UI must not execute SQL directly.
Repositories are responsible for SQL execution.
Application services enforce permissions and coordinate workflows.
Domain modules contain business rules independent of UI and database.
Critical business operations and audit records must share a database transaction.
Accounting must follow double-entry principles.

## 5. Approval Gate
This decision must be reviewed and approved before Phase 1 is marked complete.
No alternative technology stack may be substituted without explicit approval.


Approved by: Mohsin, 2026-11-10

## B. Secrets scan (values masked)
INCOMPLETE_CODE_REPORT.txt:6: password=<masked>
INCOMPLETE_CODE_REPORT.txt:9: password=<masked>
INCOMPLETE_CODE_REPORT.txt:19: password=<masked>
INCOMPLETE_CODE_REPORT.txt:21: password=<masked>
INCOMPLETE_CODE_REPORT.txt:47: password=<masked>
INCOMPLETE_CODE_REPORT.txt:61: Password=<masked>
INCOMPLETE_CODE_REPORT.txt:62: password=<masked>
PROJECT_REVIEW\SECURITY_EVIDENCE.txt:5: password=<masked>
PROJECT_REVIEW\SECURITY_EVIDENCE.txt:8: password=<masked>
README.md:118: PASSWORD=<masked>
SECURITY_EVIDENCE.txt:5: password=<masked>
SECURITY_EVIDENCE.txt:8: password=<masked>
archive\obsolete_ui\login_window_backup.py:41: password=<masked>
src\app\__init__.py:4: password=<masked>
src\app\application\services\auth_service.py:29: password=<masked>
src\app\application\services\auth_service.py:78: password=<masked>
src\app\application\services\auth_service.py:88: password=<masked>
src\app\application\services\auth_service.py:121: password=<masked>
src\app\application\session.py:9: password=<masked>
src\app\infrastructure\database\connection.py:25: password=<masked>
src\app\infrastructure\database\migrator.py:42: password=<masked>
src\app\infrastructure\repositories\user_repository.py:110: password=<masked>
src\app\ui\login_window.py:242: password=<masked>
src\app\ui\password_change_dialog.py:72: password=<masked>
src\app\ui\password_change_dialog.py:74: password=<masked>
src\app\ui\password_change_dialog.py:76: password=<masked>
src\app\ui\users_view.py:281: Password=<masked>
tests\unit\test_shell_smoke.py:51: password=<masked>
tools\apply_updates.py:297: password=<masked>
tools\check_db.py:15: password=<masked>
tools\create_first_admin.py:13: password=<masked>
tools\create_first_admin.py:14: password=<masked>
tools\scan_latest.ps1:41: password=<masked>
### Sensitive file types ever committed
70ecd51 Agent host session 05318807-d689-4adc-92c9-8dcf39ac61b6 - turn 9 start
c4222cf Cleanup temporary reports and generated artifacts
06b9dea Accounting Phase 2 - voucher types and chart of accounts
01bf80a Agent host session aa524810-954b-44ab-add9-6fe642d36eb6 - baseline checkpoint
3f10678 Agent host session 17ad52c3-9ed5-4e7f-b8f8-50f134584d2f - turn 9 start
c60b38e Agent host session 9ca4c041-92f9-4ac1-bfaa-afea5252304e - turn 4 start
24a6b6f Remove obsolete backups and add voucher redesign assets
200fd6a Agent host session 8f0b3f57-6eb1-4207-abbb-d3e6456c8db5 - baseline checkpoint
4966803 Agent host session e18d24d1-8320-42a2-b8ec-924794edd3d6 - baseline checkpoint
1f24797 Agent host session a5361fb8-d2f1-4525-b23c-9d716926137a - baseline checkpoint
a5a3b14 Agent host session 4d570b5f-9c1d-4ab2-8fee-cffdd50016af - baseline checkpoint
fc6427f Agent host session 17ad52c3-9ed5-4e7f-b8f8-50f134584d2f - baseline checkpoint
702274c Agent host session 82759f42-54eb-4ab4-becc-453192a9041a - baseline checkpoint
e822d25 Agent host session 2a72058b-58b3-49d3-8aee-23ff6a82b5be - baseline checkpoint
bfe07d1 Agent host session ea86fb52-43b2-4a97-a208-743fbd7cc5f0 - baseline checkpoint
0176c77 Agent host session 0fb5d03d-5115-4f5d-9183-9816936c231b - baseline checkpoint
4dc06a7 Agent host session 0e0c2cd7-174f-4278-84e8-e4a358fea5d7 - baseline checkpoint
f12657a Agent host session b1632d3c-66df-4256-945d-329956f6338a - baseline checkpoint
e2d3b6f Agent host session 1ca6927d-f4a9-4ebf-a9ca-a60d1137dfd8 - baseline checkpoint
dd64ec5 Agent host session 30ff95f8-4d8a-428e-b750-f248f11e468d - baseline checkpoint
72a697f Agent host session 2aacaf41-c3c8-4cac-a71e-b4993244ba1e - baseline checkpoint
c924d47 ADR consolidation: archive duplicate dashboards UI and SQLite route
56a9701 Remove temporary files
93fe8ea Fix typo in voucher_repository, move SQL draft out of migrations package

## C. Layer dependency checks (each must be empty)
### domain importing ui/application/infrastructure
### application importing ui

## D. SQL or DB access outside infrastructure
src\app\application\services\bank_reconciliation_service.py:4: import psycopg
src\app\application\services\bank_reconciliation_service.py:80: except psycopg.errors.UniqueViolation:
src\app\application\services\bank_reconciliation_service.py:138: except psycopg.errors.UniqueViolation:

## E. Application services: permission / audit / transaction references
   0 perm    0 audit    0 txn  __init__.py
  12 perm    2 audit    1 txn  account_service.py
  11 perm    1 audit    1 txn  attendance_import_service.py
   4 perm   10 audit    1 txn  auth_service.py
  17 perm    3 audit    1 txn  bank_reconciliation_service.py
   5 perm    1 audit    1 txn  company_service.py
   0 perm    0 audit    0 txn  corporate_voucher_pdf_service.py
  10 perm    1 audit    1 txn  cost_center_service.py
   0 perm    0 audit    0 txn  dashboard_service.py
  29 perm    4 audit    1 txn  employee_service.py
   0 perm    0 audit    0 txn  hr_document_registry.py
  23 perm    2 audit    1 txn  hr_document_service.py
  14 perm    1 audit    1 txn  party_service.py
  23 perm    4 audit    1 txn  payroll_service.py
   9 perm    0 audit    0 txn  permission_service.py
   5 perm    0 audit    0 txn  posting_service.py
  13 perm    0 audit    1 txn  report_service.py
  10 perm    1 audit    1 txn  tax_code_service.py
   0 perm    0 audit    0 txn  user_service.py
   0 perm    0 audit    0 txn  voucher_pdf_service.py
  23 perm    7 audit    2 txn  voucher_service.py
   0 perm    0 audit    0 txn  voucher_v2_pdf_service.py
   0 perm    0 audit    0 txn  word_document_service.py

## F. Test run
........................................................................ [ 54%]
............................................................             [100%]
132 passed in 13.83s

## G. Branch health
### Branch vs upstream
feature/accounting-foundation | upstream=origin/feature/accounting-foundation 
feature/accounting-validation | upstream=origin/feature/accounting-validation 
feature/attendance-import | upstream= 
feature/chart-of-accounts | upstream=origin/feature/chart-of-accounts 
feature/dashboard-executive-widgets | upstream=origin/feature/dashboard-executive-widgets 
feature/dashboard-profile-restore | upstream= 
feature/dashboard-routing | upstream=origin/feature/dashboard-routing 
feature/financial-statements | upstream= 
feature/general-ledger | upstream= 
feature/security-remediation | upstream=origin/feature/security-remediation 
feature/voucher-v2 | upstream=origin/feature/voucher-v2 
main | upstream=origin/main 
master | upstream=origin/master 
heads/origin | upstream= 
recovery-accounting-20261203 | upstream= 
temp-report-changes | upstream= 
voucher-standard-format | upstream=origin/voucher-standard-format 
### Commits that exist only locally
e96e4e7 Update repository reports
### Local branches not merged into main
  feature/dashboard-executive-widgets
  feature/dashboard-profile-restore
  feature/financial-statements
  feature/general-ledger
  master
  recovery-accounting-20261203
  temp-report-changes
### Remote branches not merged into main
  origin/HEAD -> origin/master
  origin/feature/dashboard-executive-widgets
  origin/master
### main vs origin/master (ahead behind)
32	2

## H. Repo hygiene
count: 3506
size: 60.42 MiB
in-pack: 0
packs: 0
size-pack: 0 bytes
prune-packable: 0
garbage: 0
size-garbage: 0 bytes
### Tracked file groups
images: 5
source/other: 301
### .gitignore
.venv/
venv/
.env
dist/
build/work/
__pycache__/
backup_*.sql
AUDIT_RECORDS/
AUDIT_RECORDS/

*.zip
db.sqlite3
*.sqlite3
.pytest_tmp/

.vscode/node_modules/
figma_workspace/
### .vscode contents
node_modules
extensions.json
settings.json
### Pending changes
warning: in the working copy of '.gitignore', LF will be replaced by CRLF the next time Git touches it
 .gitignore                                          |  3 +++
 .vscode/settings.json                               |  2 +-
 .../services/corporate_voucher_pdf_service.py       | 21 +++++++++++----------
 3 files changed, 15 insertions(+), 11 deletions(-)
### Dependency files
pyproject.toml
requirements.lock.txt
requirements.txt

## I. Optional library usage
src\app\application\services\corporate_voucher_pdf_service.py:9: import pymupdf
src\app\application\services\voucher_pdf_service.py:9: import pymupdf
src\app\application\services\voucher_v2_pdf_service.py:8: import pymupdf
src\app\application\services\word_document_service.py:10: from lxml import etree
src\app\ui\dashboard_view.py:14: from pymupdf import layout
src\app\ui\project_status_view.py:12: from pymupdf import layout
