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
