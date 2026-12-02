# Voucher Management Finalization Gap Report

## Inspection baseline

- Branch: `main`
- Working-tree change: `requirements.txt` only; unrelated to vouchers.
- Staged files: none.
- Untracked files: none.
- Full test suite: 125 passed.
- Live PostgreSQL schema version: 22.
- Live voucher rows: one Journal/Draft and one Receipt/Posted.
- Live voucher-number high-water marks: JV suffix 161; RV suffix 138.
- Existing shared `voucher_no_seq`: last value 339. No existing voucher number
  was changed during inspection.

## Implementation inventory

| Requirement | State | Evidence |
|---|---|---|
| Payment, Receipt, Journal, Contra | Implemented | `VOUCHER_TYPE_PREFIXES`, `VoucherService`, `VoucherDialog`, and integration tests support the four types. Sales and Purchase are also supported and must be preserved. |
| Separate PV/RV/JV/CV series | Missing | `VoucherRepository.next_voucher_no()` calls the single `voucher_no_seq` for every type. |
| Prepared → Checked → Approved | Partial | The persisted workflow is Draft → Submitted → Approved → Posted. There is no Checked state or check permission/action. Draft can be presented as Prepared without rewriting existing records. |
| Posting as a separate authorized operation | Implemented | `VoucherService.post()` and `PostingService` require `voucher.post`; posting is unavailable before approval and is a distinct action. |
| Optional cost-center allocation | Implemented | Voucher lines accept nullable cost centers; posting copies allocations to journal lines and reports filter by them. |
| Account search and code/title selection | Implemented | The editable account selector supports case-insensitive contains search and populates the account title from the selected account. |
| Balanced double-entry and voucher validation | Implemented | The service validates balanced non-zero entries, active accounts, voucher-type rules, fiscal period, and optional cost centers before persistence and posting. |
| Transactional posting and audit | Implemented | The UnitOfWork wraps status, journal-entry/line, and audit writes in one transaction. |
| Posted-voucher protection and reversal | Implemented | Draft-only edit/delete checks are enforced in the service. Reversal requires `voucher.reverse`, writes opposite append-only journal lines, updates status, and audits in one UnitOfWork. |
| Ledger and report integration | Implemented | Ledger and trial-balance queries use posted journal lines; reversals and cost-center filtering are represented in those lines. |
| PDF save and print-preview | Partial | Save and print-preview use the protected template; print-preview opens the generated PDF in the system PDF viewer. It does not invoke a printer directly. |
| A4 output | Partial | The protected template is 612 × 792 points (US Letter). The separate V2 generator produces 595 × 842 point A4 pages, but its layout is separate from the protected template. |
| Existing Sales/Purchase workflows | Implemented; preserve | Their subledgers, tax, quantity/rate fields, and posting/report integrations already exist. Their numbering behavior will remain unchanged unless an approved decision requires otherwise. |

## Voucher-related repository inventory

No voucher-related files were modified, staged, or untracked at inspection.
Committed implementation files inspected include:

- Domain and permissions: `src/app/domain/workflow.py`,
  `src/app/domain/accounting/journal.py`,
  `src/app/domain/accounting/voucher_types.py`, and
  `src/app/domain/security/permissions.py`.
- Services and transactions: `src/app/application/services/voucher_service.py`,
  `src/app/application/services/posting_service.py`,
  `src/app/application/services/voucher_pdf_service.py`,
  `src/app/application/services/voucher_v2_pdf_service.py`, and
  `src/app/infrastructure/database/unit_of_work.py`.
- Persistence and reporting: `src/app/infrastructure/repositories/voucher_repository.py`,
  `src/app/infrastructure/repositories/report_repository.py`, and
  migrations `0004_vouchers.sql`, `0005_journal.sql`,
  `0006_accounting_integrity.sql`, `0011_voucher_line_description.sql`, and
  `0012_accounting_vouchers_and_chart.sql`.
- UI: `src/app/ui/voucher_dialog.py` and `src/app/ui/vouchers_view.py`.
- Tests: `tests/integration/test_accounting_voucher_system.py`,
  `tests/integration/test_voucher_flow.py`, `tests/test_posting.py`,
  `tests/unit/test_journal.py`, `tests/unit/test_voucher_dialog.py`,
  `tests/unit/test_voucher_pdf_service.py`,
  `tests/unit/test_voucher_service.py`,
  `tests/unit/test_voucher_v2_pdf_service.py`,
  `tests/unit/test_vouchers_view.py`, and `tests/unit/test_workflow.py`.
- Related approved/recorded documents: `docs/adr/ADR-041-voucher-template-preservation.md`,
  `docs/design/mockups/08_payment_voucher.svg`,
  `docs/design/mockups/09_receipt_voucher.svg`,
  `docs/design/mockups/10_journal_voucher.svg`, and
  `docs/reports/accounting_voucher_system_analysis.md`.

The only unrelated existing modification is `requirements.txt`; it is not part
of this inventory's proposed changes and must remain untouched.

## Planned implementation scope

1. Add the Checked stage, service permission/audit event, and UI label/action.
   Keep the existing Draft database value as the Prepared stage, retain
   compatibility for the legacy `submit()` service entry point, and leave
   posting as a separate operation.
2. Add independent PV, RV, JV, and CV sequences. Initialize each from the
   highest existing suffix for that prefix; never modify existing voucher
   numbers or reset the existing shared sequence. Leave Sales/Purchase
   numbering unchanged.
3. Keep the protected PDF template unchanged. Report the Letter/A4 output
   distinction rather than silently changing the approved layout.

## Management decisions still unresolved

- Should each type's number series reset by financial year, or continue
  monotonically across years? Implementation will continue from each existing
  type's highest issued suffix and will not reset by year.
- Which currency is authoritative, and should the current two-decimal currency
  precision remain the rule? Existing accounting precision will not be changed.
- Must the preparer, checker, and approver be different users? No new
  separation-of-duties rule will be imposed without approval.
- What are the rejection and resubmission rules, including whether a reason is
  mandatory? Existing return-to-draft behavior will be preserved; no new
  rejection policy or reason field will be invented.
- What cancellation/reversal approvals and reason records are required?
  Existing permission-controlled reversal will be preserved; no new policy
  will be inferred.
- Is the existing Indian Rupees/Paisa amount-in-words output required, or
  should another currency-specific wording be used? Existing output will remain.
- Which page size/layout is authoritative for print: the protected Letter-sized
  template or the separate A4 V2 layout? Neither layout will replace the other
  without approval. The existing PDF viewer preview remains available.

## Implementation and verification outcome

- Migration `0023_voucher_check_stage.sql` is applied at schema version 23.
  Draft remains the persisted value for Prepared; Checked is a valid status.
  `check()` requires `voucher.check`; the compatible `submit()` entry point
  still requires `voucher.submit`, advances to Checked, and records
  `voucher.check`. Existing Submitted status transitions remain supported.
- Migration `0024_voucher_number_series.sql` is applied at schema version 24.
  PV, RV, JV, and CV each use independent PostgreSQL sequences initialized
  from existing prefix suffixes. The shared `voucher_no_seq` is untouched;
  Sales and Purchase continue using it.
- The live records remained `RV-2026-000138` (Receipt/Posted) and
  `JV-2026-000161` (Journal/Draft); no voucher rows or numbers were changed by
  either migration. The existing header uniqueness constraint remains in
  force.
- Isolated PostgreSQL tests verify sequence high-water initialization,
  migration re-execution without resetting existing sequences, unchanged
  Sales/Purchase numbering, and concurrent unique voucher-header creation.
- Full suite: 129 passed. The live accounting integrity validator passes at
  schema version 24. Both migration backup archives were readable by
  `pg_restore --list`.
- PDF template files and PDF-generation behavior were not changed. The
  Letter/A4 layout decision remains open as described above.
