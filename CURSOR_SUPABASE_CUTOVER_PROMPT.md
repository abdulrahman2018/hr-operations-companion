# Cursor task: finish HRHR full Supabase persistence

Work in this repository only. Treat Supabase project `sazvbqyolopuvhxhvaom` as the single source of truth for all shared HR records. The live schema has already been expanded (see `docs/SUPABASE_CUTOVER_STATUS.md`). Do not create duplicate tables, do not drop/truncate anything, do not bulk-import SQLite data, and never expose `SUPABASE_SERVICE_ROLE_KEY` in frontend code.

## First: audit and plan
1. Read README, all SQLAlchemy models, routes, services, frontend pages, tests, and Supabase migrations.
2. Create a module-by-module source-of-truth matrix: Auth/users, profiles, employees, team leaders/history, departments, lines of business, schedules, attendance/door punches/corrections, leave/balances/approvals/certificates/holidays, payroll/allowances/adjustments/events, imports/reconciliation/discrepancies, recruitment, onboarding, offboarding, performance/objectives, training, documents, benefits, expenses, HR letters, disciplinary, lifecycle, settings, notifications, audit logs, Workday sync logs.
3. Mark every existing route as Supabase-backed, SQLite-backed, or intentionally local. No silent SQLite fallback when `SUPABASE_URL` is configured; return a clear error instead.
4. Preserve role checks and enforce least privilege. Flask server only may use the service-role key. Use server-side validation and audit logging.

## UUID mapping (critical)
Supabase employee, team-leader, profile and transaction IDs are UUIDs; the old SQLite app uses integer IDs. Never cast an integer to UUID and never pass a local integer into `/rest/v1/employees?id=eq...`. Resolve old IDs through `public.employee_identity_links.legacy_local_employee_id` and `employee_id`, and add an equivalent explicit mapping for local team-leader IDs if needed. All new records should use Supabase UUIDs. Add tests for ID 25 and other integer IDs to ensure they are rejected or resolved, never sent as UUIDs.

## Profile photos and file storage
Use the supplied patch as a starting point, but review it. For employee and team-leader images:
- Validate actual file type and size (max 5 MB; JPEG/PNG/WebP).
- Upload bytes to private `employee-photos` using the Flask server and service-role key.
- Save the object path, not a public URL, in `employees.photo_path` / `team_leaders.photo_path` and synchronize linked `profiles.avatar_path`.
- Retrieve via authenticated Flask endpoint after role/scope authorization; do not make the bucket public.
- Ensure replacement/removal cleans up old objects only after DB update succeeds; handle failed upload/update without orphaning records.
- Make image URL cache-busting use `updated_at` but never leak storage credentials.
- Verify photos after refresh and a new login.

## Supabase repository architecture
Create typed/validated repository functions for each module, with safe PostgREST query construction, pagination, explicit column lists, and consistent errors. Keep all service-role requests in backend services. Implement writes as transactions/RPCs where multi-table consistency matters. Keep audit events for sensitive changes. Do not store file bytes in Postgres; store them in the appropriate private Storage bucket and save only metadata/path in tables.

## Move every HR module
Update the Flask services and routes plus frontend API calls so create/read/update/archive/approve/reject/import/export operations use Supabase for every module listed in the source-of-truth matrix. In particular:
- Attendance: `attendance_records`, `attendance_corrections`, `door_punches`; preserve overnight shifts, late/grace calculations and the 12-hour rest validation.
- Leave: `leave_requests`, `leave_balances`, `leave_transactions`, `leave_adjustments`, `leave_settlements`, `leave_approvals`, `medical_certificates`, `public_holidays`, `holiday_work`, `approval_delegations`; retain Egyptian leave rules and approval chain.
- Payroll: `payroll_periods`, `payroll_records`, `payroll_record_lines`, `allowance_types`, `payroll_adjustments`, `payroll_events`, `social_insurance_caps`, `income_tax_brackets`; preserve draft/review/finalize/pay states, accountant approval, immutable calculation snapshots, and audit history. Do not mark payroll paid without the authorized approval workflow.
- Imports/reconciliation: use `payroll_imports`, `payroll_import_rows`, `payroll_reconciliation_runs`, `payroll_discrepancies`, `payroll_discrepancy_events`, `payroll_reconciliation_exceptions`, and existing attendance import tables. Store original files in private `payroll-imports` Storage.
- Documents/medical certificates: use `employee_documents` / `medical_certificates`, store file bytes in private buckets and enforce employee/HR access.
- All people modules: use the new corresponding Supabase tables; maintain employee UUID foreign keys.

## RLS and API exposure
Keep RLS enabled on every public table. Backend-only tables must remain inaccessible to anon/authenticated and be accessed through the Flask server only. Do not add broad `USING (true)` policies. For any direct client access, design row-level ownership/team/admin rules and test employee/team-leader boundaries. Never trust user-editable user metadata for roles.

## Data migration
Do not auto-import the 59 local SQLite employees or the local `users` table. Build a dry-run importer that matches only by exact employee code or an HR-approved mapping; produce unmatched/ambiguous/duplicate reports. Do not overwrite the 33 live employee rows. Import dependent records only after each employee ID is mapped. Include a rollback/export strategy and idempotency keys.

## Fix connection and port diagnostics
The source Vite config is 5173 -> Flask 5001. Log the actual backend request failure (DNS/TLS/HTTP status) without secrets. The live Supabase logs previously showed successful REST/Auth calls from Python 3.13 and one invalid UUID request with `id=eq.25`; trace and remove that integer-ID path. Do not show a generic “Could not reach Supabase” for a PostgREST 400/401/403 response.

## Required tests and acceptance
- Backend pytest suite passes; add mocked Supabase repository tests and no-network test mode.
- Frontend `npm run build` succeeds.
- No module writes to SQLite when Supabase mode is enabled.
- Test Super Admin, HR Admin, Team Leader and Employee permissions and cross-team isolation.
- Test employee create/edit with phone/photo, team-leader create/edit with phone/photo, refresh, logout/login, and Storage object count/path.
- Test 12-hour rest rule, overnight attendance, leave approvals, Egyptian payroll calculation and accountant gate, reconciliation discrepancy blocking, imports and document authorization.
- Report exactly which modules are fully migrated and which remain local. Do not claim full migration until the acceptance checks pass.
