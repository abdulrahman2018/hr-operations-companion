# HRHR Supabase cutover status — 29 November 2026

## Live project changes applied

Project: `sazvbqyolopuvhxhvaom` (eu-west-1, PostgreSQL 17.12).

An additive migration named `complete_hr_suite_schema_phase1` was applied directly to the live project. It created the missing HR suite structures and private Storage buckets. A second migration `index_hr_foreign_keys` added indexes for foreign-key access paths.

New tables include:
- Recruiting: `job_vacancies`, `candidates`, `interviews`
- Onboarding/offboarding: `onboarding_cases`, `onboarding_tasks`, `offboarding_cases`
- Performance/training: `appraisals`, `objectives`, `courses`, `course_enrollments`
- Documents/benefits/expenses: `employee_documents`, `benefit_plans`, `benefit_enrollments`, `expense_claims`, `hr_letters`
- Discipline/lifecycle/notifications: `disciplinary_cases`, `lifecycle_changes`, `notifications`
- Leave operations: `leave_balances`, `leave_transactions`, `leave_adjustments`, `leave_settlements`, `leave_approvals`, `medical_certificates`, `public_holidays`, `holiday_work`, `approval_delegations`
- Payroll/reconciliation: `lines_of_business`, `allowance_types`, `payroll_record_lines`, `payroll_imports`, `payroll_import_rows`, `payroll_reconciliation_runs`, `payroll_discrepancies`, `payroll_discrepancy_events`, `payroll_reconciliation_exceptions`, `payroll_events`
- Integration/audit: `workday_sync_logs`, `door_punches`, `employee_identity_links`

Existing `employees` was extended with additional HR fields and `line_of_business_id`. Existing payroll, attendance, leave, roles, Auth, profile, employee, team leader, and schedule tables were retained.

New private buckets: `employee-documents`, `medical-certificates`, `payroll-imports`. Existing `employee-photos` remains private, maximum 5 MB, JPEG/PNG/WebP. New backend-only tables have RLS enabled and deny client roles; Flask uses the service-role key server-side. Do not expose the service-role key to React/browser code.

## Live data verification

- employees: 33
- team_leaders: 4
- profiles: 37
- login_accounts: 37
- weekly_schedules: 231
- photos in `employee-photos`: 0
- phone numbers on employees/team leaders/profiles: 0
- attendance_records, leave_requests, payroll_records: 0 each

No photos or contact details were fabricated. The local SQLite file contains 59 employee rows and other historic/demo data, so it must NOT be bulk-copied into the 33-person live Supabase directory. Match records by employee code / explicit identity mapping and review before importing.

## Important: schema is not full application cutover

This migration creates the data structures but does not magically move Flask routes away from SQLite. The uploaded project still has local SQLite-backed modules and numeric local IDs, while Supabase uses UUID primary keys. Each module needs a server-side Supabase repository/service and explicit local-ID-to-Supabase-UUID mapping before it can be considered migrated.

The profile-photo patch in this archive updates employee/team-leader create/edit flows, server-side private Storage upload/download, and profile contact/photo synchronization. Apply it to the local project root, not just `backend/`.

## Known runtime diagnostic

The live Supabase logs show successful Auth and REST calls from Python 3.13, plus a failing request using `employees.id=eq.25`. The live employee IDs are UUIDs. Any route or form still passing a local integer employee ID must resolve it through `employee_identity_links` or use the Supabase UUID end-to-end.

The uploaded source Vite config uses port 5173 and proxies `/api` to Flask port 5001. If Vite finds 5173 busy, it can move to 5174. Always use the URL printed by Vite, and verify it is the project folder `hr system 2/frontend`.

## Verification still required on the Mac

1. Merge the patch files into the local project root.
2. Restart Flask and Vite from the same project copy.
3. Create/update one test employee with phone + image; verify the Storage object exists and `employees.photo_path` and `profiles.avatar_path` are populated where linked.
4. Refresh and sign out/in; verify image retrieval works through the authenticated Flask route.
5. Exercise every module with a test record and verify it is written to Supabase, not SQLite.
6. Only after review should legacy SQLite data be imported using the mapping table.

## Security advisor

Supabase currently reports leaked-password protection disabled. Enable it in Auth password/security settings when available for the project plan. Performance advisor reports missing FK indexes; `index_hr_foreign_keys` was applied to address missing FK indexes. Re-run advisors after the app cutover.
