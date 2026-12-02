# Clean-machine release test checklist

Run these checks on the Windows 10 target machine after building the release.
The installed application requires the configured PostgreSQL service, and
Microsoft Word is required for document conversion and printing. The separate
release-build environment must meet ADR-0001, including WSL2, Python 3.12
64-bit, and Inno Setup 6.3 or later.

## 1. Install and upgrade

- [ ] Install `dist\installer\ERPOffice-Setup.exe` on a clean machine.
- [ ] Confirm the application starts and connects to the configured PostgreSQL
  database after its local `.env` has been configured.
- [ ] Confirm the login window and main navigation render correctly.
- [ ] Configure the application, then install a newer build over the existing
  installation.
- [ ] Confirm the configured `.env` survives the upgrade and the application
  still starts and connects.
- [ ] Confirm the Start Menu and desktop shortcuts launch the installed app.

## 2. Word, PDF, and print

- [ ] Generate the approved Employee Application Form from the HR Document
  Center and save it to a user-selected location.
- [ ] Confirm the generated DOCX opens in Microsoft Word and the approved
  master remains unchanged.
- [ ] Export the document to PDF and confirm the PDF opens and renders.
- [ ] Print to a selected printer or print-to-PDF device and confirm the output.
- [ ] Confirm pending HR document types remain unavailable and do not generate
  documents.
- [ ] Open a voucher PDF/report and verify the bundled template and branding
  display correctly.

## 3. Database backup and restore verification

- [ ] Confirm `pg_dump` and `pg_restore` are available to the configured
  PostgreSQL account.
- [ ] Run `python -m tools.backup_database` with the production `.env` settings.
- [ ] Confirm the command reports a verified `.dump` archive in
  `%LOCALAPPDATA%\VSH ERP\database-backups`.
- [ ] Restore the archive to a new, unused verification database:
  `python -m tools.verify_restore --archive "<backup-path>"`.
- [ ] Confirm restore verification reports the target database, schema version,
  and successful integrity checks.
- [ ] Confirm the verification database is retained; inspect and remove it only
  through the database administrator's approved maintenance process.
- [ ] Confirm the configured live database was not changed by the verification.

Never use a production database name as the restore target. Restore creates a
new database only; a failed restore may leave that new database in place for
inspection and does not automatically drop or clean it.
