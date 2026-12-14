# HR Management System

A local HR system (also branded **PayCare** / HR Ops in payroll and password docs) for employees, departments, team leaders, lines of business, weekly schedules, the company workforce calendar (Super Admin–only schedule control), named and open schedule exchanges, attendance, Egyptian leave, people operations (recruitment through offboarding, performance, training, benefits/compensation reviews, grievances, sites, workforce planning, equipment, cases, and schedule templates), external-person enrollment documents, executive HR analytics, payroll, payslips, reconciliation, workplace chat, an optional local AI assistant, notifications, and reports. The React interface talks to a Flask API. With `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` set, operational data for this build is stored in the Supabase project `sazvbqyolopuvhxhvaom`: Auth, the shared directory, team leaders, departments, schedules and marketplace swaps, attendance punches, leave, payroll (`payroll_periods` / `payroll_records`), allowances, lines of business, notifications, company settings, people-module / HR-suite records, enrollment/document checklists, corrections, door punches, Excel imports, AI conversation tables, and user / registration provisioning. SQLite at `backend/database/hr_system.db` remains for automated tests (`TESTING=1`), the session user row, optional local-only fallbacks when Supabase keys are missing, and historical reference. It is no longer the production write path for those modules.

Staff sign in through Supabase Auth. An agent signs in with an HR ID. A team leader signs in with their full name. A new account receives a random temporary password, and the first sign-in stops until that person chooses a different password. The temporary password is not derived from the person's name. The browser never sees the internal Auth email. A local username can still sign in against SQLite when that identifier has no Supabase account. A known Supabase account with the wrong password stays rejected and does not fall through to the local password. The role comes from `user_roles`. Only HR ID `100045072` may hold the exclusive Super Admin role (enforced in Flask and by a Supabase trigger). Flask keeps a local user row for the session cookie and stores a random hash there. That hash is not the password the person typed, and sign-in does not copy the employee into SQLite.

The **Schedules** page reads `weekly_schedules_12h` and saves edits to `weekly_schedules`. Each agent on the roster has seven rows, Saturday through Friday, one shift type for the week, and one day off. The two shift labels are `02:00 PM–11:00 PM` and `08:00 PM–05:00 AM`. Saving a week is refused when the same agent would have less than 12 hours between shifts, including the gap from Friday night into Saturday. A Super Admin or Team Leader can **add an existing directory agent** (by saved HRID / account) onto the weekly roster or **remove** them from it without deleting the employee record; see Step 11. Agents and team leaders can also request or apply **schedule exchanges** (day / off / both) through `schedule_swap_requests`. A Super Admin or HR Admin sees every agent. A team leader sees the people on their team. An employee sees their own row. When Supabase is configured, check-in, lateness, absences, and overtime use the shared weekly roster (or **Late after** in Settings when that person has no week saved), and punches are written to `attendance_records`. Older SQLite punches are not shown on the shared Attendance page.

Employees can submit a registration from the sign-in page. It stays pending and has no access until a Super Admin approves it as an employee account. Nobody can register themselves as an administrator. The first Super Admin is still created with a setup command, and every local password is hashed before it is stored.

This copy can be shown to an authorised VXI HR or HRIS team as a local evaluation of an Egypt operations companion that would sit beside Workday. VXI has not approved it, and Workday is not connected. The direction, the gaps, and the order of later work are in [Evaluation direction for VXI Egypt](#evaluation-direction-for-vxi-egypt). No VXI screen, site, client, probation date, or contract-renewal date was added for that review.

## Recent changes (30 November – 14 December 2026)

### Added

- **HR management expansion (14 Dec 2026)** — forward-only migration `202612140001_hr_management_expansion.sql` (**applied**) deepens the People suite on existing modules (no duplicate screens):
  - **Recruitment:** vacancy lifecycle (`draft` → `pending_approval` → `open` / `on_hold` / `closed`), richer candidate pipeline (`assessment`, offer fields, source/CV), `interview_evaluations`, `job_offers`, and **Hire & onboard** (`POST /api/hr/candidates/<id>/hire`).
  - **Performance:** `performance_cycles`, self/manager ratings on appraisals, recognitions, PIPs, development recommendations; **Complete appraisal** workflow.
  - **Training:** sessions, skills / employee skills, training needs, career development plans; course cost/mandatory/validity fields; **Complete enrollment**.
  - **Compensation / benefits:** `compensation_reviews` plus richer benefit plan/enrollment contribution fields (does not replace the payroll engine).
  - **Documents:** version history, approval status, renewal reminder days, access audits, private Storage bucket `employee-documents`; downloads go through **short-lived signed URLs** (`GET /api/hr/documents/<id>/download-url`) after Flask visibility checks (service-role never exposed to the browser).
  - **Employment history:** append-only `employee_history` for hire/lifecycle/compensation events.
  - **Headcount / expenses / templates:** headcount summary + roster sync, expense decision API, schedule-template preview.
  - **Executive analytics:** `GET /api/hr/analytics/overview` and `/api/hr/analytics/executive` via `hr_analytics.py`; UI at **Executive HR Overview** (`/executive-hr`) and **HR Analytics** (`/hr-analytics`). Every metric is computed from live rows or explicitly marked **unavailable** (zero means verified empty, not missing data).
  - Flask routes in `hr_suite.py`; UI actions in `HrModule.jsx` / `ExecutiveHrOverview.jsx`. Tests: `tests/test_hr_management_expansion.py`, `tests/test_hr_workflows.py`, `tests/test_employee_document_security.py`.

- **Security hardening + coordinated release (14 Dec 2026)** — migration `202612140002_harden_rls_deny_clients.sql` (**applied**) adds deny-client RLS on older backend-only tables (`background_jobs`, leave/payroll locks, schedule swap tables). Shared `supabase_signed_url` helper for Storage. Release helper `deploy/build_release.sh` runs targeted pytest, builds `frontend/dist`, and prints the Gunicorn restart order. Status: `docs/HR_EXPANSION_VERIFICATION.md`. **Leaked-password protection (HIBP)** remains off: Supabase Pro-only, PayCare org is still on the free plan.

- **PayCare AI assistant + admin (12 Dec 2026)** — in-app **AI Assistant** (`/ai-assistant`) for role-scoped HR Q&A (English/Arabic) with tool retrieval against live Supabase; Super Admin **AI Admin** (`/ai-admin`) for model/settings, feedback, corrections, and audit. Persistence in `ai_*` tables (deny-client RLS; Flask service-role). Optional local Ollama inference with deterministic fallbacks when no model is installed. Verification report: `docs/PAYCARE_AI_PRODUCTION_VERIFICATION_V1.md`.

- **Workplace Chat** — direct messages and group conversations under **Workplace Chat** (`/chat` and related routes), with notification preference toggles for chat alerts.

- **Help, policies, theme, contacts, and email delivery (9 Dec 2026)** — in-app **Help & policies** (`/help`) with FAQ, User policy, Security policy, and HR/IT phone + email from Settings. **Light / Dark / System** theme toggle in the top bar and on My profile. Notification preferences now include schedule alerts plus email toggles for payslips and weekly schedules. Payslip **Email** and Schedules **Email my week** queue through `email_outbox` and send when `SMTP_HOST` / `SMTP_FROM` are set. Migration `202612090001_help_theme_email_notification_prefs.sql` (**applied**). Notification mark-read now accepts UUID ids.

- **Email outbox hardening + admin UI (9 Dec 2026)** — server-side SMTP with STARTTLS (587) or SSL (465), HTML + plain-text templates (payslip, weekly schedule, HR/IT notifications), background outbox worker, attempt counting, exponential backoff retries (max 5), failed-message tracking, delivery timestamps, and `dedupe_key` duplicate prevention. Messages are never marked `sent` until the SMTP server accepts them. **Email outbox** page (`/email-outbox`) for Super Admin (all kinds) and HR Admin (payslip / weekly_schedule / hr_notification only). APIs under `/api/email-outbox`. Migration `202612090002_email_outbox_retries_dedupe.sql` (**applied**). Notification preference flags now gate in-app notification creation by kind. Env: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_TLS`, `SMTP_SSL`.

- **SMTP acceptance + atomic claim (9 Dec 2026)** — live Gmail STARTTLS acceptance verified (outbox → `sent` with `sent_at`). Migration `202612090003_email_outbox_atomic_claim.sql` (**applied**) adds `hr_claim_email_outbox` (`FOR UPDATE SKIP LOCKED`). Outbox scheduling timestamps use UTC to avoid Cairo local-time skew. `SESSION_COOKIE_SECURE` is enabled when `APP_ENV` is `staging`/`production`. Verification script: `backend/scripts/verify_smtp_acceptance.py` (does not print secrets).

- **Production deployment preparation (9 Dec 2026)** — staging/production refuse to start without `SECRET_KEY`, HTTPS `FRONTEND_ORIGIN`, Supabase URL/service-role, and consistent SMTP settings. `TRUST_PROXY` enables limited `ProxyFix` hops. Gunicorn defaults `EMAIL_WORKER=off`; dedicated process `python scripts/run_email_worker.py`. Ops health at `GET /api/health/ops` (admins). Nginx example in `deploy/nginx-hr.conf.example`. Backup runbook: `docs/BACKUP_AND_RECOVERY.md`. Attendance fingerprint updated to 184 with documented auto-absent justification; casual leave test is holiday-aware.

- **Live Super Admin / HR Dashboard** — the organisation dashboard now reads live Supabase figures for attendance today, late, working now, absent, on leave, compensation due, overtime this month, payroll this month, pending leave, and payment sign-off counts. Metric cards and Attendance overview open a plain-language summary popup that says where to open the full page (Attendance, Leave, Payroll, Employees).
  - **Auto refresh:** `useRealtimeRefresh` listens to Supabase `dashboard_refresh_signals` (with quiet ~30s poll fallback). Background refresh never flashes a generic “Request failed” banner for Super Admin.
  - **Recent activity:** scrollable vertical list (pill scrollbar), items older than **14 days** are hidden, cards are colour-coded by age (today / 1–3 / 4–7 / 8–14 days), and important leave/payroll/attendance/people events are highlighted.
  - **Supabase migrations (applied):** `202612080001_dashboard_live_refresh_signals.sql`, `202612080002_dashboard_super_admin_activity_window.sql` — signal table + triggers on employees/attendance/leave/payroll/activity/schedules, admin-readable Realtime publication, and `dashboard_recent_activities` (14-day window). Sensitive HR tables stay service-role only; the browser only receives lightweight refresh signals.
  - **Code:** `remote_hr.organization_dashboard()`, `frontend/src/pages/Dashboard.jsx`, `frontend/src/hooks/useRealtimeRefresh.js`, `backend/app/routes/realtime.py`, resilient `build_dashboard()` fallback shell.

- **Weekly roster membership (add / remove existing agents)** — on **Schedules**, a Super Admin or Team Leader can put a directory employee who already has an account or HRID onto the weekly roster, or take them off it, without creating or deleting the employee record.
  - **UI:** **Add agent to roster** (page header and Weekly roster panel) opens a search of people who are in `employees` but have no `weekly_schedules` rows; exact HRID entry is also supported. Each roster row has **Remove** with a confirm dialog.
  - **Defaults when adding:** afternoon shift `14:00–23:00` (`02:00 PM–11:00 PM`) or night `20:00–05:00` (`08:00 PM–05:00 AM`), with a chosen day off (Friday by default). The 12-hour rest rule is checked before insert.
  - **APIs** (Flask role `super_admin` or `team_leader` only; team leaders are limited to their own team):
    - `GET /api/schedules/supabase/candidates?search=` — active employees not already on the roster
    - `POST /api/schedules/supabase/members` — body `{ employee_id }` or `{ hrid }`, optional `template` / `rest_weekday`; inserts seven `weekly_schedules` rows
    - `DELETE /api/schedules/supabase/members/<employee_id>` — deletes that agent’s schedule rows only; blocked while open named swaps (`pending_tl` / `awaiting_peer`) exist
  - **Service:** `list_roster_candidates`, `add_roster_member`, `remove_roster_member` in `backend/app/services/supabase_schedules.py`; routes in `backend/app/routes/schedules.py`.
  - HR Admin can still edit weeks and run exchanges/import for people already on the roster, but cannot add or remove roster membership.

- **Company Workforce Calendar** — new module at `/workforce-calendar` (API `/api/workforce-calendar/*`). Coexists with existing **Schedules** / `weekly_schedules`; does not replace them or change attendance/payroll/leave.
  - **Permission model:** only Flask role `super_admin` can create/edit/publish/unpublish/cancel schedules, manage activities, decide change requests (with explicit `apply_change`), add departments/job titles/templates, and view company reports/audit. HR Admin, Team Leader, and employees are **read-only** for schedules (own published rows + own requests/activities).
  - **Pages:** Company Overview, Management Schedule, Department Schedules, Meetings & Activities, My Schedule, Schedule Change Requests, Schedule Reports.
  - **Supabase migration** `supabase/migrations/202612070001_company_workforce_calendar.sql` (**applied**): `job_titles`, `company_schedules`, `company_schedule_activities`, `company_schedule_activity_participants`, `company_schedule_change_requests`, `company_schedule_templates`, `company_schedule_audit_logs`, plus seed job titles and optional departments; RLS enabled (service-role Flask writes; authenticated clients read-scoped).
  - **Auth tests:** `backend/tests/test_workforce_calendar_auth.py`.
  - Approving a change request does **not** mutate the schedule unless Super Admin sets `apply_change: true`.

- **Supabase operational cutover (Flask + PostgreSQL)** — when `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` are set (and `TESTING` is off), these modules persist in the live project `sazvbqyolopuvhxhvaom` instead of SQLite:

  | Module | Flask remote service | Primary Supabase tables |
  | --- | --- | --- |
  | Shared helpers / UUID guards | `supabase_repo.py`, `remote_identity.py` | — |
  | Employees / team leaders / directory | `remote_hr.py`, Excel via `remote_excel.py` | `employees`, `team_leaders`, `departments`, Storage `employee-photos` |
  | Weekly roster (+ add/remove membership) | `supabase_schedules.py` (`list_supabase_schedules`, `add_roster_member`, `remove_roster_member`, …) | `weekly_schedules`, view `weekly_schedules_12h` |
  | Company Workforce Calendar | `workforce_calendar.py` | `company_schedules`, `company_schedule_activities`, `company_schedule_change_requests`, `job_titles`, audit/templates |
  | Schedule exchanges (named + marketplace) | `schedule_swaps.py`, `schedule_marketplace.py` | `schedule_swap_requests`, `schedule_swap_matches` |
  | External person enrollment | `enrollment_documents.py` | external-person / checklist tables, Storage `external-person-documents` |
  | Attendance punches | `remote_attendance.py` | `attendance_records` |
  | Attendance corrections | `remote_corrections.py` | `attendance_corrections` |
  | Door swipes | `remote_door.py` | `door_punches` (+ attendance mirror) |
  | Leave | `remote_leave.py` | `leave_requests`, `leave_types` |
  | Departments | remote department writers | `departments` |
  | Payroll + allowances + LOBs | `remote_payroll.py`, `egypt_payroll.py`, `pilot_payroll.py` | `payroll_periods`, `payroll_records`, `allowance_types`, `lines_of_business` |
  | People suite (recruitment…overtime + expansion tables) | `remote_hr_suite.py`, `hr_analytics.py`, `employee_documents.py` | matching HR suite tables, `employee_history`, Storage `employee-documents` |
  | AI assistant | `app/services/ai/*` | `ai_conversations`, `ai_messages`, `ai_feedback`, `ai_corrections`, `ai_audit_events`, … |
  | Notifications | `remote_notifications.py` | `notifications`, `notification_preferences` |
  | Company settings | `remote_settings.py` | `company_settings` |
  | Users / Auth / registrations | `remote_users.py`, `supabase_auth.py` | Auth Admin API, `profiles`, `login_accounts`, `roles`, `user_roles`, `registration_requests` |

- Migration `supabase/migrations/202611300001_operational_cutover_align.sql` — leave types/columns, notification fields, payroll calculator fields, multi-site/OT/case tables, employee probation/contract columns (**applied** to the live project).
- Migration `supabase/migrations/202611300002_exclusive_super_admin.sql` — PostgreSQL trigger so only HR ID / username `100045072` can hold `super_admin`.
- Migrations `supabase/migrations/202612040001_schedule_swap_requests.sql` and `202612040002_schedule_swap_scope.sql` — peer day/off/full-week schedule exchange requests brokered by the team leader.
- Exclusive Super Admin guards in Flask (`EXCLUSIVE_SUPER_ADMIN_USERNAME = "100045072"`) — Users APIs cannot assign that role to anyone else, demote that account, or rename it away from `100045072`.
- Payroll **remote lifecycle** on UUID `payroll_records`: **Submit → Approve → Accountant approval → Lock → Mark paid**, plus **Reopen**. The payroll list returns `lifecycle_status` (not only payment Pending/Paid).
- Super Admin **sole-admin payroll path**: the exclusive Super Admin may **Approve** from Draft, or approve a batch they submitted, without a second administrator. HR Admin still cannot approve a row they submitted or prepared.
- UUID-capable payroll routes (`/<payroll_id>`, allowance types, lines of business) so Supabase IDs work for detail, edit, delete, and transition.
- Accountant approval on remote stored in `payroll_records.calculation_snapshot` until dedicated accountant columns exist in Supabase.
- **Egyptian statutory payroll remediation (LAW-04 / LAW-05 / LAW-06)** — Art. 1 OT wage basis (basic + variable), Art. 121 day/night premiums (×1.35 / ×1.70) with Cairo sunset/sunrise auto-split from clock times, rest-day cash + compensatory leave credits, holiday cash vs compensatory day, and SI allowance exclusion capped at **30%** (Law 148 / Decree 2437). Finalize (lock/pay) is blocked while compensatory credits are pending or statutory re-validation fails.
- **Finance pilot controls** (`pilot_payroll.py`) — `payroll_pilot_mode` defaults on; lock/pay only for the designated pilot period (**2027-03**); pilot rows tagged `is_pilot` / `[FINANCE PILOT]`; bank transfers refused (`POST /api/payroll/bank-transfer` → 409) until checklist + setting enable them; accountant review package, approval snapshot, period finance reconciliation report, and `GET /api/payroll/legal-rates`. Decision: **controlled finance pilot only — not bank-payment ready**. Details: `docs/PAYROLL_AUDIT_REPORT_2026-12-02.md`, `docs/PAYROLL_CALCULATION.md`.
- **Schedule exchanges** on **Schedules** — agent or TL/admin requests a day / off / both swap with a chosen teammate (single day, selected days, or full week). Agent path: request → team leader forwards → peer agrees → `weekly_schedules` updates. TL/admin can also apply an exchange immediately with confirmation notices. APIs under `/api/schedules/swaps`.
- **Open Schedule Exchange Marketplace** — publish without naming a colleague; backend matching scores eligible employees **company-wide within the same `department_id`** (Team Leaders may differ); **any authorized Team Leader** can approve once; both schedules update atomically via RPC; requests expire exactly **4 hours** after publish. Tables `schedule_swap_matches` / `schedule_swap_requests`, migrations `202612060001_schedule_marketplace.sql` and `202612060002_schedule_marketplace_department_scope.sql`, docs `docs/SCHEDULE_MARKETPLACE.md`. Named-peer workflow remains separate (`channel=named`).
- **External person enrollment documents** — HR registers an applicant as an `external_person`, generates a mandatory document checklist (nationality / department / position / employment type / circumstances), uploads PDF/JPG/PNG into private Storage `external-person-documents`, verifies or rejects with reason, then approves enrollment and completes joining (employee create + photograph). UI: **Documents** hub (`DocumentsHub.jsx`). APIs under `/api/enrollment/...`. Migration `202612060003_external_person_enrollment_documents.sql` (+ delete guard `202612060007`). Docs: `docs/EXTERNAL_PERSON_ENROLLMENT.md`.
- **New employee HRID format** — `hr_create_employee` issues business codes as `HR-000001` style from `employees_employee_number_seq` (existing codes preserved). Migration `202612060004_employee_hrid_format.sql`.
- **Multi-admin concurrency guards** — conditional PostgREST updates, unique-insert → **409**, RPCs `hr_decide_leave`, `hr_transition_payroll_status`, `hr_accountant_approve_payroll`; `payroll_records.accountant_approved_at`; employee `row_version` + `hr_update_employee_if_version`; payroll locks / background job tables. Migrations `202612060005_concurrency_guards.sql`, `202612060006_concurrency_locks_jobs_version.sql`. Audit: `docs/CONCURRENCY_AUDIT_REPORT_2026-12-06.md`. Tests: `tests/test_concurrency_guards.py`.
- **Expanded people-operations screens** — sidebar modules for **Grievances** (separate from disciplinary), **Sites**, **Workforce planning** (headcount plans), **Equipment**, **Schedule templates**, **Cases** (employee/TL/admin requests), and a dedicated **Notifications** page beside the top-bar bell.
- Lifecycle change types now include probation, confirmation, contract end, and termination (register still does not auto-update the employee form or payroll).
- Mandatory temporary-password reset workflow for PayCare / HR Ops (Edge Function `admin-generate-temp-password`, live sandbox verification 5 Dec 2026). See [Mandatory temporary password reset](#mandatory-temporary-password-reset-paycare--hr-ops).
- Stronger Supabase HTTP client retries (transient DNS / connection / 5xx); pooled IPv4-aware client (`supabase_http`, pool size 4).
- Cutover, payroll, marketplace, enrollment, and concurrency docs: `docs/SUPABASE_OPERATIONAL_CUTOVER.md`, `docs/SUPABASE_CUTOVER_STATUS.md`, `docs/SUPABASE_PROFILE_PHOTOS.md`, `docs/PAYROLL_AUDIT_REPORT_2026-12-02.md`, `docs/PAYROLL_CALCULATION.md`, `docs/SCHEDULE_MARKETPLACE.md`, `docs/EXTERNAL_PERSON_ENROLLMENT.md`, `docs/CONCURRENCY_AUDIT_REPORT_2026-12-06.md`.

### Removed or retired (behaviour)

- **Production SQLite writes** for leave, payroll, attendance punches, notifications, settings, people modules, corrections, door punches, Excel directory import, and user / registration provisioning **when Supabase keys are set**. Those screens persist in Supabase.
- The older product claim that Supabase `payroll_records` was unused / “not the payroll screen” — that table is now the live payroll store.
- Integer-only payroll URL parameters (`/<int:payroll_id>`) that blocked UUID transitions and returned 404 against remote rows.
- The hard rule that the **same Super Admin** could never approve their own payroll (still enforced for HR Admin).
- Global DNS monkey-patching for Supabase HTTPS (replaced by a pooled IPv4-aware HTTP client with retries).
- Reliance on payment-status **Pending** alone as the approval cue — Status on Payroll prefers **lifecycle** (`draft` / `submitted` / `approved` / `locked` / `paid`).
- OT priced on **basic salary alone** and SI exclusion treated as 25% (UHIA) — corrected to Art. 1 wage basis and Law 148 **30%** exclusion cap.

### Still local / partial

- pytest keeps SQLite under `TESTING=1` (does not call the live project).
- Flask still keeps a **local session user row** (cookie + random hash) even when Auth is Supabase.
- Advanced payroll extras on remote remain partial: rich `payroll_record_lines` / adjustment UIs, reconciliation import batches, and full SQLite-style event history are not fully mirrored yet. Core create / list / update / delete, catalogs, and lifecycle transitions are remote.
- Live Supabase policy JSON for overtime multipliers can still show stale 1.5 / 1.75 values; the calculator uses the hardcoded Law 14/2025 rates in `egypt_payroll.py` and does not read those JSON settings.
- SI caps / tax brackets remain compiled constants (not gazette-loaded verified tables). NOSI / licensed accountant certification of live rates is still required before bank pay.
- Schedule swaps and marketplace require Supabase. Marketplace matching is department-scoped (same `department_id` company-wide) on the weekly roster model; cross-department and calendar-date-only swaps are not built.
- Adding someone to the weekly roster does not create an employee or login; the person must already exist in the directory. Removing them from the roster does not delete the employee. New employee creates still do not auto-seed seven schedule rows.
- Enrollment document checklists are an operational control, not a legal-compliance certificate; HR must confirm mandatory items against current Egyptian labour / SI practice and company policy.
- Concurrency is improved for leave decisions and payroll lifecycle races; large payroll batches still run in-request (no production worker soak). The **Dashboard** and **Payroll** screens use Realtime refresh signals / quiet polling; the notifications bell still polls about every 45s.
- SQLite backups via `/api/backups` still copy the local file for recovery drills; they are **not** a substitute for Supabase project backups.
- The service-role key must never be exposed to the browser or any `VITE_` variable.
- **Leaked-password protection (Have I Been Pwned)** is still disabled on the live Auth project; it requires a Supabase Pro plan. Enable under Auth → password security after upgrade.
- Coordinated **production** Gunicorn/nginx restart of the new frontend build + API is still an operator step on the live host (`deploy/build_release.sh` + `docs/DEPLOYMENT.md`). Local Vite + Flask against the same Supabase project is verified.
- Executive analytics mark some compensation/turnover fields **unavailable** when remote columns or payroll overlaps are missing; they do not invent zeros for missing sources.
- AI Assistant LLM answers need a local Ollama model installed; without one the app uses deterministic retrieval fallbacks (see `docs/PAYCARE_AI_PRODUCTION_VERIFICATION_V1.md`).

## What is already built

- Sign-in with a session cookie, hashed local passwords, CSRF checks, and an 8-hour inactivity timeout.
- Supabase Auth for provisioned Super Admin, HR Admin, team leader, and employee accounts. Flask resolves the HR ID or team-leader name with the service role, then Supabase checks the password. The role comes from `user_roles`, and the API enforces it. Hiding a sidebar link is not the permission check.
- A forced password-change gate after the first sign-in with a temporary password. The whole app is blocked until the person chooses a different password. Other API calls return `must_change_password` until that change is done.
- A show-password control on sign-in, registration, and **My profile**. It toggles the field between hidden and visible on this browser only.
- Employee self-registration that stays pending until a Super Admin approves it and, when a record exists, links it to that employee. The approved role is always Employee. When Supabase is configured, registration already creates the Auth user / profile / login_account in a pending state; approval activates the account and assigns the Employee role in `user_roles` (it does not invent a second Auth user).
- Four roles, enforced on the server: Super Admin, HR Admin, Team Leader, and Employee. Only `100045072` may be Super Admin.
- In-app notifications in the top bar and on **Notifications**. The bell shows an unread count and a dropdown. Notices cover pending leave for approvers, leave decisions for the employee, attendance correction pending and result, schedule-exchange forward / peer / confirmation / marketplace messages, and document-expiry reminders for administrators (documents due within 30 days). Marking a notice as read updates the inbox. When Supabase is configured, notices are stored in the Supabase `notifications` table.
- A shared employee directory and team-leader list read from Supabase. People who exist only in the local SQLite file are not added to that directory and do not appear on these screens.
- A live organisation dashboard for Super Admin / HR Admin: attendance, leave, payroll, payment sign-off, 7-day attendance overview, and recent activity from Supabase, with clickable summary popups and quiet live refresh. The personal dashboard is used for a team leader and an employee. A team leader who has no employee row in Supabase sees an unlinked personal page and still opens Manager for their team.
- **Executive HR Overview** and **HR Analytics** for Super Admin / HR Admin: workforce, recruitment, attendance/leave, and risk metrics from live Supabase rows, with unavailable metrics called out explicitly (`/executive-hr`, `/hr-analytics`).
- Departments, with a manager, member counts, and assignment.
- Team leaders, kept separate from departments. Every employee must have an active team leader, and every change stores a reason and a history. A review API lists unassigned employees and departments whose names collide with team-leader names; that review has no screen yet.
- Employees, with generated IDs (new remote creates use `HR-######` HRIDs), optional unique BP ID, optional Supabase directory employee id, photos, search, filters, CSV export, and Excel import. An identity-link table maps a local employee to a BP ID and an optional directory UUID. Employee updates can use optimistic `row_version` concurrency when the remote guard path is engaged.
- A Saturday–Friday roster on **Schedules**, loaded from Supabase, with agent and HR ID search, a shift filter, an agent count, an entry count, inline edit for administrators and team leaders, a 12-hour rest check, and an Excel download. The download and the table use the same role limit as the page. Only people with `weekly_schedules` rows appear in the table.
- **Roster membership** on the same page: Super Admin or Team Leader can **Add agent to roster** (search existing directory people / exact HRID, choose default shift and day off) or **Remove** an agent (deletes schedule rows only). APIs: `/api/schedules/supabase/candidates`, `POST` / `DELETE` `/api/schedules/supabase/members...`.
- **Named schedule exchanges** on the same page: request or apply a day / off / both swap between two teammates (single day, selected days, or full week). Agent requests need team-leader forward and peer agreement before `weekly_schedules` changes; a team leader or admin can apply immediately. Stored in Supabase `schedule_swap_requests` with `channel=named`.
- **Open Schedule Exchange Marketplace** on the same page: publish without choosing a teammate, automatic eligibility matching, Team Leader approval queue, 4-hour expiry countdown (backend authoritative), cancel before approval. Matches stored in `schedule_swap_matches`.
- The older local schedule store, kept for tests and offline fallback. When Supabase is configured, attendance compares punches with the shared weekly roster. Overnight shifts such as 3:00 PM to 12:00 AM remain valid.
- Attendance compared with that schedule: check in, check out, late and early grace, missing punches, absences, overtime, Excel import, and correction requests. Punches and corrections write to Supabase when remote. An administrator can also post door swipes and import a door-card log by BP ID through the API. The Attendance page has no door-log button yet.
- Leave under this project's reading of Egyptian Labour Law No. 14 of 2025: annual entitlement, balances, casual leave, sick leave, maternity, childbirth emergency leave, examination leave, Hajj or Jerusalem leave, public holidays, unpaid leave, and company half-day and hourly permissions. Leave lists and submissions use Supabase `leave_requests` / `leave_types` when remote. A medical certificate can be stored through the API. The Leave page does not yet upload it.
- A month and week leave calendar. The Leave page can submit a request, approve it, reject it, and let the employee cancel a pending one. Multi-step approval, balance adjustments, Article 125 settlements, delegations, medical-file upload, and holiday-work records are API actions and do not yet have their own controls. Statutory balances are not deleted automatically.
- A profile photo on My profile, in the top bar while the person is signed in, and beside that person's name on activity, leave, letters, expenses, and other records.
- Recruitment (vacancy approval, candidate pipeline, interviews/evaluations, offers, hire-and-onboard), onboarding, offboarding, performance cycles/appraisals/PIPs/recognitions, training sessions/skills/career plans, documents with versioning and audited signed downloads, benefits and compensation reviews, expenses with decision workflow, self-service letters, a manager desk, disciplinary cases, **grievances**, lifecycle changes (including probation / confirmation / contract end), **work sites**, **workforce / headcount plans** (with roster sync), **equipment issues**, **service cases**, and **schedule templates**.
- **Documents** hub for the personnel-document register plus **external person enrollment**: checklist, upload, verify/reject, ready-for-enrollment, approve, and complete enrollment into the employee directory (see Step 15 and `docs/EXTERNAL_PERSON_ENROLLMENT.md`). Private employee files download through Flask-issued short-lived Storage signed URLs, not public bucket URLs.
- **Workplace Chat** for direct and group messaging, and an optional **AI Assistant** (with Super Admin **AI Admin**) that answers role-scoped HR questions against live directory data.
- Monthly payroll using Egyptian social insurance, the martyr contribution, and salary tax, stored in Supabase `payroll_periods` / `payroll_records` when remote. OT uses Art. 1 reference wage and Art. 121 day/night premiums; rest-day and holiday lines create compensatory leave credits where required; SI exclusions are capped at 30%. Nothing is sent to a bank while the finance pilot is on. Each row moves Draft, Submitted, Approved, then needs a separate accountant approval before Lock and Mark paid. Lock/pay are limited to the designated pilot period (**2027-03**) while `payroll_pilot_mode` is on. A Super Admin may approve a draft (or a batch they prepared) alone; an HR Admin still cannot approve a row they submitted. Approved, locked, and paid rows cannot be edited or deleted. Marking a row paid is a separate action and does not create a bank file. A row can be reopened with a reason; reopening clears accountant approval. Creating many employee payrolls for the same month at once is supported (one row per employee per month; duplicates return 409).
- Lines of business. A Super Admin adds, renames, and removes them. Each line stores a KPI percentage from 0 to 100 and the money paid when that score is 100%. A lower score pays a smaller share of that amount. An administrator can attach one line of business to an employee and to a payroll row.
- Itemized payroll. Each increase and each deduction is stored with its own reason. Absence, unpaid leave, half days, lateness, and early leave reduce the wage before insurance and tax. A penalty cannot exceed five days of basic wage in the month. The form can turn off old-age insurance, the end-of-service reward, sickness insurance, the martyr contribution, or salary tax for that row.
- A payslip on every payroll row. Super Admin and HR Admin open it from **Payroll**, can print it, and can download a PDF when the row is paid. An employee or a team leader opens **Payslip**, chooses the month, and enters their own BP ID. The sheet shows the KPI percentage, the amount at 100%, and the amount actually paid.
- Allowance types with a name, amount, and taxable and insurable flags. A payroll row stores a copy of the allowances used that month, so a later change to the allowance type does not rewrite an older payroll.
- Payroll adjustments through the API. The person who creates an adjustment cannot approve it. The Payroll page does not yet have a standalone adjustments form; line types named Adjustments on a payroll row are separate.
- Payroll reconciliation from a CSV or Excel file. The file can be a Workday export or a file from another provider. Columns can be mapped. The import is validated, compared with the internal calculation, and reviewed in the discrepancy center. Imported amounts and locked payroll figures are not overwritten. There is no live Workday API.
- User accounts that a Super Admin creates and links to employees.
- Reports for employees, attendance, leave, payroll, departments, and team leaders, each with CSV export.
- Company settings for the name, currency, and attendance rules.
- SQLite database backups that a Super Admin can list and create through `/api/backups`. Retention defaults to 14 copies. Settings has no backup button yet. Restore steps stay in `docs/RECOVERY.md`.
- A health check at `/api/health` that reports status, database up or down, and disk ok or low.
- An activity log for sensitive changes.
- Hybrid operation guides in `docs/OPERATION_MODE_CHECKLIST.md` and `docs/OPERATION_TESTING.md`, plus a read-only smoke script at `backend/scripts/operation_smoke_readonly.py`.
- Automated backend tests that use a temporary database.

## Technology

| Part | Choice |
| --- | --- |
| Interface | React 18 and Vite |
| Styling | Bootstrap 5 and custom CSS |
| API | Python Flask |
| Database | Supabase (Auth + operational PostgreSQL tables) when configured. SQLite through SQLAlchemy for pytest (`TESTING=1`), session user rows, and fallback when Supabase keys are missing |
| Object storage | Supabase Storage private buckets (`employee-photos`, `employee-documents`, `external-person-documents`, …) with Flask-issued signed URLs |
| Optional AI | Local Ollama + Flask AI routes; deterministic retrieval fallbacks when no model is installed |
| Passwords | Werkzeug hashes for local session rows; Supabase Auth for provisioned accounts |
| Spreadsheets | openpyxl |

The upload folder and session secret stay on this computer. Supabase holds Auth accounts, `login_accounts`, `profiles`, `roles`, `user_roles`, `employees`, `team_leaders`, `departments`, `weekly_schedules`, `schedule_swap_requests`, `attendance_records`, `leave_requests`, `leave_types`, `payroll_periods`, `payroll_records`, HR-suite / expansion tables, `ai_*` tables, notifications, company settings, and the other operational tables from the cutover migrations. Flask calls Supabase with `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and `SUPABASE_SERVICE_ROLE_KEY` from `backend/.env`. Those keys stay on the server. They are never placed in a `VITE_` variable, and the service-role key is never sent to the browser. A request that sends only the anon key is rejected. `DATABASE_URL` is reserved in `.env.example` and is not the connection the API uses. SQLAlchemy still opens the local SQLite file for tests and residual local helpers. The app does not use Firebase or a payment gateway.

## Supabase (project, Auth, and cutover)

| Item | Value |
| --- | --- |
| Project ref | `sazvbqyolopuvhxhvaom` |
| API URL | `https://sazvbqyolopuvhxhvaom.supabase.co` (set as `SUPABASE_URL`) |
| Auth | Supabase Auth Admin + password grant from Flask; browser never holds the service-role key |
| Roles | `roles` + `user_roles` (API enforces; sidebar hide is not permission) |
| Exclusive Super Admin | Username / HR ID `100045072` only — Flask constant + SQL trigger |
| Photos | Private Storage bucket `employee-photos`; Flask proxies authenticated reads |
| Migrations in repo | `202611300001_operational_cutover_align.sql`, `202611300002_exclusive_super_admin.sql`, `202612040001_schedule_swap_requests.sql`, `202612040002_schedule_swap_scope.sql`, `202612060001_schedule_marketplace.sql`, `202612060002_schedule_marketplace_department_scope.sql`, `202612060003_external_person_enrollment_documents.sql`, `202612060004_employee_hrid_format.sql`, `202612060005_concurrency_guards.sql`, `202612060006_concurrency_locks_jobs_version.sql`, `202612060007_external_person_delete_guard.sql` |

**How a request reaches Supabase.** React talks only to Flask (`/api`). Flask uses the service-role key server-side through `supabase_http` / `supabase_repo`. Feature modules call `using_remote()` / `require_remote_ops()` and either the `remote_*` writers or the local SQLAlchemy path. Integer employee ids such as `25` are rejected before they become `id=eq.25` against UUID tables.

**Sign-in path.** Agent = HR ID; team leader = full name. Flask resolves the Auth email with the service role, Supabase verifies the password, `user_roles` supplies the role, and Flask creates/updates the local session user with a random hash (not the typed password). A wrong Supabase password does not fall through to SQLite. A local-only username can still sign in when no Supabase account exists.

**Temporary passwords.** New / reset accounts get a random temporary password and `must_change_password`. Until the person changes it, other API calls (including Payroll) return an error asking them to change the temporary password. Operators can reset temps with `backend/scripts/reset_temporary_passwords.py` (hand-out CSV under `backend/instance/` — delete after distribution).

### Mandatory temporary password reset (PayCare / HR Ops)

**Role permissions**

| Actor | Generate temp password (Flask + Edge) | Forced `/change-password` when flagged |
| --- | --- | --- |
| Super Admin | Allowed (Edge source + Flask; live exclusive-account JWT not reset during audit) | Applies to own account if flagged |
| HR Admin | Allowed | Applies to own account if flagged |
| Team Leader | Denied (`403`) | Applies to own account if flagged |
| Employee | Denied (`403`) | Required when `must_change_password` |
| Unauthenticated | Denied (`401`) | N/A |

**Admin workflow (Employee Management).** On an employee profile, Super Admin and HR Admin see **Account security**: account status, login email, whether a password change is required, and the profile `updated_at` timestamp (used as the last security-touch marker; there is no separate last-reset column). **Generate Temporary Password** asks for confirmation, then Flask proxies `POST /functions/v1/admin-generate-temp-password` with the administrator’s Supabase access token from the server session (never the service-role key in the browser). The plaintext temporary password is returned once in the API response for on-screen copy; it is not written to the database, browser storage, console, or activity-log details.

**Edge Function.** Reuse the already-deployed `admin-generate-temp-password` on project `sazvbqyolopuvhxhvaom`. It verifies the caller is `super_admin` or `hr_admin`, sets a cryptographically random Auth password, sets `profiles.must_change_password = true`, writes an audit row without storing the password, and returns the temp once. Flask does not redeploy a duplicate function.

**Employee enforcement.** After Auth sign-in, Flask ORs Auth `app_metadata.must_change_password` with `profiles.must_change_password`. React `PasswordGate` redirects to `/change-password` and does not render the dashboard. Flask `PASSWORD_CHANGE_ALLOWED` in `security.py` also blocks every protected `/api/*` route except session/csrf/me, change-password, logout, and health. New passwords must be 12–128 characters, include a letter and a number, match confirmation, and avoid a small compromised/common denylist. On success, Supabase Auth is updated, `profiles.must_change_password` is cleared only after that update succeeds, the local session flag is cleared, and the employee continues. A failed Auth/profile update leaves the restriction in place.

**Security architecture.** Role checks are server-side (`roles_required` + Edge Function). The frontend role is never trusted. Service-role keys stay in Flask/env only. Employees cannot reset another employee’s password. Existing employee UUID / Auth links are preserved; accounts are not deleted or recreated for a reset.

**Verified live workflow (sandbox only, 5 Dec 2026).** Designated accounts `900000001` (HR Admin), `PayCare Test TL`, and `900000002` / `PayCare Temp Password Test` on `sazvbqyolopuvhxhvaom`. Live script confirmed: HR Admin Edge generate → employee Auth with temp password → Flask `must_change_password` → protected APIs `403` → failed short password keeps flag → successful change clears `profiles.must_change_password` → relogin with new password → temp password rejected → Flask/Edge denials for TL, employee, and unauthenticated → plaintext absent from Supabase `activity_logs` → service-role absent from frontend sources/dist. Report: `backend/instance/temp_password_live_verification.json` (no secrets).

**Remaining security limitations**

- No dedicated `last_password_reset_at` column (UI uses `profiles.updated_at`).
- Compromised-password check is a local denylist, not an external breach API.
- Live Super Admin JWT was not exercised (exclusive account password was not reset for the audit); Super Admin allow is covered by Edge Function source + Flask unit tests.
- An already-open Flask cookie session is not remotely revoked when an administrator generates a temporary password; the employee is forced through the gate on the next Auth sign-in. Prefer asking the person to sign out, or wait for the 8-hour session timeout.
- Frontend has no automated UI test runner for the Account Security modal / `/change-password` screen.

**Reproduce tests**

```bash
# Backend unit/integration (SQLite TESTING=1)
cd backend
source .venv/bin/activate
pytest -q
pytest tests/test_temporary_password.py -q

# Live Supabase workflow against sandbox accounts only (reads .env; never prints passwords)
python scripts/verify_temp_password_live.py

# Frontend production build
cd ../frontend
npm run build
```

**Do not.** Bulk-copy the local SQLite employee dump onto the live directory. Put `SUPABASE_SERVICE_ROLE_KEY` in Vite or the browser. Treat `/api/backups` SQLite copies as the production database backup. Log or persist plaintext temporary passwords. Reset real staff passwords for verification — use the designated sandbox HRIDs above.

`docs/ADMINISTRATOR.md`, `docs/DEPLOYMENT.md`, and `docs/RECOVERY.md` cover accounts, a Gunicorn layout, and restoring a SQLite backup. `docs/SUPABASE_OPERATIONAL_CUTOVER.md` and `docs/SUPABASE_CUTOVER_STATUS.md` describe the Flask-to-Supabase cutover. `docs/SUPABASE_PROFILE_PHOTOS.md` covers Storage photos. `docs/OPERATION_MODE_CHECKLIST.md` and `docs/OPERATION_TESTING.md` cover operation checks. `docs/PRODUCTION_SECURITY_AUDIT.md` and `docs/supabase-readiness/` record later readiness checks. The Settings screen saves company rules to Supabase when remote. A Super Admin can create a local SQLite backup through `/api/backups`; restore steps live in those guides and in `backend/app/services/backup.py`.

## Requirements

- Python 3.11, 3.12, or 3.13
- Node.js 20 or newer

On this Mac, `python3` may point at Python 3.15, and that version cannot create a virtual environment. Use `python3.13` when that happens.

## Step 1. Install the backend

Open a terminal in the project folder.

```bash
cd backend
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

This installs Flask, Flask-SQLAlchemy, Flask-Cors, Werkzeug, python-dotenv, pytest, and openpyxl.

The first time the API starts, it creates:

- `backend/database/hr_system.db` and all tables
- `backend/uploads/photos/` for profile photos
- `backend/instance/secret.key` when `SECRET_KEY` is not set

You can copy `backend/.env.example` to `backend/.env` if you want to set `SECRET_KEY`, `FLASK_DEBUG`, `PORT`, the first admin values, or the Supabase keys. Leave the password fields and the Supabase keys empty in any file you might share. Operational mode needs `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and `SUPABASE_SERVICE_ROLE_KEY` in that file. Without them, a local username can still sign in and screens fall back to SQLite where implemented; **Schedules** reports that Supabase is not configured.

### SMTP email delivery

Payslip email, weekly schedule email, and queued HR/IT notices use the Supabase `email_outbox` table. Flask sends mail only from the server. Set these in `backend/.env` (never in `VITE_*`):

```env
SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
SMTP_FROM=
SMTP_TLS=1
SMTP_SSL=0
```

- Port **587** uses STARTTLS when `SMTP_TLS=1` (default).
- Port **465** (or `SMTP_SSL=1`) uses implicit TLS.
- If `SMTP_HOST` or `SMTP_FROM` is missing, messages stay `pending` in the outbox. The Email outbox UI explains that SMTP is not configured.
- A background worker retries temporary failures with backoff (max 5 attempts). Status becomes `sent` only after the SMTP server accepts the message.
- Admins monitor delivery at **Email outbox** (`/email-outbox`). Super Admin sees all kinds; HR Admin sees payslip, weekly schedule, and HR notification kinds only.
- Migrations: `202612090002_email_outbox_retries_dedupe.sql`, `202612090003_email_outbox_atomic_claim.sql`.
- Acceptance script (no secret printing): `python scripts/verify_smtp_acceptance.py`

### Production deployment (summary)

Prerequisites: HTTPS reverse proxy, Supabase keys, production `SECRET_KEY`, SMTP (optional but must be complete if set).

Preferred one-shot packaging from the repo root:

```bash
./deploy/build_release.sh
```

That installs backend deps, runs the HR expansion / document-security pytest subset, and builds `frontend/dist`. Then restart in order: stop email worker → stop Gunicorn → start email worker → start Gunicorn serving `frontend/dist` via nginx.

```bash
# API (no in-process email poller)
cd backend
source .venv/bin/activate
pip install -r requirements.txt
APP_ENV=production FLASK_DEBUG=0 EMAIL_WORKER=off TRUST_PROXY=1 \
  gunicorn --bind 127.0.0.1:5001 --workers 1 --threads 4 --timeout 60 wsgi:app

# Dedicated email worker (separate terminal/systemd unit)
APP_ENV=production FLASK_DEBUG=0 python scripts/run_email_worker.py
```

- Nginx example: `deploy/nginx-hr.conf.example` (HTTP→HTTPS, security headers, `/api/` proxy; site root → `frontend/dist`).
- Backups: `docs/BACKUP_AND_RECOVERY.md`.
- Monitoring: `GET /api/health`, admin `GET /api/health/ops`.
- Rollback: stop worker + Gunicorn, restore previous release tag, restart worker then API.
- HR expansion verification checklist: `docs/HR_EXPANSION_VERIFICATION.md`.
- Full detail: `docs/DEPLOYMENT.md`.

## Step 2. Create the Super Admin

**Production / Supabase mode.** The exclusive Super Admin is HR ID **`100045072`**. That account must exist in Supabase Auth with `super_admin` in `user_roles`. Flask and the database trigger refuse any other Super Admin. Sign in with that HR ID and the temporary password issued for the account, then change the password on first login. Do not invent a second Super Admin from **Users**.

**Local / offline bootstrap (SQLite fallback or first machine without Auth).** Stay in `backend` with the virtual environment active:

```bash
python init_admin.py
```

The command asks for three values:

1. Username
2. Email
3. Password, typed twice and not shown

The password needs 8 to 128 characters and must contain at least one letter and one number.

To pass the values without prompts:

```bash
ADMIN_USERNAME=admin ADMIN_EMAIL=admin@example.com ADMIN_PASSWORD='replace-this-password-1' python init_admin.py
```

Use a password you choose. The command stores only the hash. If you lose the only local Super Admin, reset it from this machine:

```bash
ADMIN_USERNAME=admin ADMIN_PASSWORD='another-password-1' python init_admin.py --reset
```

`--reset` updates the existing local Super Admin password. It does not create a second one, and it does not print the password back. On a machine that already uses the live Supabase exclusive Super Admin, prefer Auth Admin / `reset_temporary_passwords.py` over creating a conflicting local `admin` role.

## Step 3. Install the frontend

Open a second terminal in the project folder.

```bash
cd frontend
npm install
```

If `registry.npmjs.org` resets the connection, install through the mirror that worked on this machine:

```bash
npm install --registry https://registry.npmmirror.com
```

## Step 4. Start both servers

Terminal 1, from `backend`, with the virtual environment active:

```bash
python run.py
```

By default `run.py` listens on http://127.0.0.1:5001 (`PORT` overrides). This release’s Vite config proxies `/api` to http://127.0.0.1:5002 unless `VITE_API_PROXY` is set — start Flask on the same port the proxy expects (for example `PORT=5002 python run.py`). Port 5000 is avoided because macOS often reserves it for AirPlay.

Terminal 2, from `frontend`:

```bash
npm run dev
```

Open the URL Vite prints (commonly http://127.0.0.1:5173 or `:5174`). Vite proxies `/api` to Flask, so the session cookie stays on the same address. Keep both terminals open while you use the system.

## Step 5. Sign in

1. Open http://127.0.0.1:5173.
2. Enter the Super Admin username and password from Step 2.
3. Click **Sign in**.

You land on the dashboard. A Super Admin sidebar shows Dashboard, then **Payroll** and **Lines of business**. After those it shows Employees, Departments, Team Leaders, Attendance, Schedules, Company Workforce Calendar, Leave, and Leave calendar. Under **People** it shows Executive HR Overview, HR Analytics, Recruitment, Onboarding, Offboarding, Performance, Training, Documents, Benefits, Expenses, Self-service, Manager, Disciplinary, Grievances, Lifecycle, Sites, Workforce planning, Equipment, Schedule templates, and Cases. Under **Support** it shows Workplace Chat, AI Assistant, and Help & policies. Under **Administration** it shows Email outbox, AI Admin, Excel Import Center, Allowances, Reconciliation, Discrepancy center, Reports, Users, Applications, and Settings. An employee or a team leader sees the same payroll link labeled **Payslip**. The top bar has employee search, a notification bell with an unread badge and dropdown, the signed-in person's profile photo when one is saved, theme control, and the account menu, which contains **My profile** and **Sign out**. The password field has an eye button labeled **Show password** and **Hide password**.

An agent can also sign in on the same form:

1. Enter the HR ID in **HR ID**.
2. Enter the temporary password you were given. The first successful sign-in asks for a new password before any other page opens.
3. Click **Sign in**.

A team leader enters their full name in the same HR ID field and uses the temporary password issued for that account. After a successful Supabase sign-in, Flask creates or updates the local session user and copies the role from `user_roles`. If the password is still temporary, the password-change page is the only screen that opens, the session can change that password and sign out, and every other request is refused until the password changes. It does not create a second Auth account, and it does not insert an employee. Changing that password from **My profile** updates Supabase Auth. The local hash is replaced with a random value, so the next sign-in still uses the Supabase password. The same four roles can sign in from another computer when that computer runs this API against the same Supabase project. Operators can reset temporary passwords with `backend/scripts/reset_temporary_passwords.py`, which writes a hand-out CSV under `backend/instance/` that should be deleted after distribution.

If no Super Admin exists yet, the login page tells you to run `python init_admin.py`. An employee can open **Register** from the sign-in page, but that request cannot choose a role and cannot sign in until a Super Admin approves it.

## Step 5a. Register as an employee

1. On the sign-in page, click **Register**.
2. Enter full name, email, phone, and a password. Employee ID is optional. Use it when an employee record such as `EMP-0001` already exists.
3. Click **Submit registration**.
4. The application is stored as Pending. The password is hashed. No account is created yet, so sign-in says the registration is waiting for review.
5. Sign in as Super Admin and open **Applications**.
6. Click **Approve as employee**. Link the account to the matching employee record when one exists, or leave it unlinked and connect it later from **Users**.
7. To refuse the application, click **Reject** and enter a reason of at least 3 characters.
8. The approved person signs in with the email and password they submitted. The role is Employee. When Supabase is configured, Auth / profile / login_account rows already exist from registration in a pending state; approval activates them and assigns Employee in `user_roles`. Flask also keeps a local session user after first sign-in. A Super Admin can later change the role from **Users**, except they cannot grant Super Admin to anyone other than `100045072`.

An HR Admin cannot review applications. Sending a role such as Super Admin with the registration is rejected.

Change the password later from **My profile**: enter the current password, enter the new one, and save.

## Roles

| Role | What that person can open |
| --- | --- |
| Super Admin | Everything, including lines of business, users, applications, settings, leave policy, early leave decisions, creating team leaders, adding or removing agents on the weekly roster, and database backups through the API. Only HR ID `100045072` may hold this role |
| HR Admin | Employees, departments, team-leader assignment, schedules (edit / exchange / import for people already on the roster; **not** add/remove roster membership), attendance, ordinary leave decisions, the people pages, the payroll desk (including accountant approval when they did not approve the row), allowances, reconciliation, the discrepancy center, and reports |
| Team Leader | Own dashboard, own profile when an employee row is linked, own payslip, Employees limited to that leader's team with salary and home address hidden, the team's weekly roster (including add/remove membership for their own team), named exchanges and marketplace actions for the team, the team's attendance and leave lists, the leave calendar, expenses, self-service, the manager desk, and their own notifications |
| Employee | Own dashboard, own profile, own payslip, own attendance, own weekly schedule, own leave, the leave calendar, expenses, self-service, and their own notifications |

The sidebar hides links the role cannot use. A Team Leader and an Employee also see **My Profile** in the sidebar. A Super Admin and an HR Admin open **My profile** from the account menu. The API checks the role from the session on every request. Sending a role from the browser does not grant access. Salary is included for administrators and on an employee's own profile. It is left out of a team leader's directory, the manager desk, and activity text. A Team Leader can open Employees and sees only the people on their team. They are refused on the payroll desk, users, reports, and settings, and can open only their own payslip. An Employee is refused on those screens and on Manager, with the same payslip limit. An HR Admin is refused on Lines of business, Users, Applications, and Settings, and cannot decide annual or casual leave for someone who has been here less than six months.

## Step 6. Set the company rules

Open **Settings**. Only a Super Admin can change these:

| Field | What it does | Starting value |
| --- | --- | --- |
| Company name | Shown in the sidebar | HR Management System |
| Currency code | Used when money is displayed | EGP |
| Work start | The fallback start of the day | 09:00 |
| Late after | Used only when a person has no weekly schedule. Arrival at this time is still on time | 09:15 |
| Half-day threshold | A checkout shorter than this many hours becomes Half day | 4 |
| Late grace | Minutes after a scheduled start that are not counted as late | 10 |
| Early departure grace | Minutes before a scheduled end that are not counted as leaving early | 10 |

Click **Save settings**. `employee_seq`, the counter behind new employee IDs, is not edited here.

Grace follows each person's own shift. **Late after** is the fallback for someone who does not have a weekly schedule yet.

## Step 7. Add a department

Open **Departments**, then **Add department**.

1. Enter the name. Names are unique even when the letter case differs.
2. Enter a description if you want one.
3. Leave the manager as **No manager** until an employee exists. You can edit the department later and choose an active employee.
4. Click **Save**.

The table shows the department ID, such as `DEP-001`, the description, the manager, and how many employees belong to it.

- **Edit** changes those fields.
- **Assign** moves an existing employee into the department.
- **Members** lists the people in it.
- **Delete** works only when the count is zero. Move people out first.
- **Export CSV** downloads the department list.

A department is the organizational unit. It is not the same thing as a team leader.

## Step 8. Add a team leader

Open **Team Leaders**. Only a Super Admin sees **Add team leader**.

1. Click **Add team leader**.
2. Enter a name of 2 to 120 characters. Names are unique even when the letter case differs.
3. Leave **Active and available for new assignments** checked.
4. Click **Save**.

The table shows the name, Active or Inactive, and how many employees are assigned. The count is a link to those employees.

- **Rename** changes the name or marks the leader inactive. An inactive leader cannot be chosen for a new assignment.
- **Delete** is allowed only when nobody is assigned and the leader has no assignment history.
- HR Admin can see the list and can move an employee, but cannot add, rename, or delete a leader.

Do this before adding employees. The employee form requires an active team leader.

### Move someone to another team leader

On the same page, use **Change an employee's team leader**:

1. Choose the employee. The line above the form shows the current leader, or **None**.
2. Choose the new active team leader.
3. Enter a reason.
4. Click **Change**.

The previous leader, the new leader, the reason, the time, and the person who made the change are kept permanently. Open the employee record to read that history. The history is not deleted when you later edit the employee.

Excel import can also create team leaders from a Team leader, TL, or Supervisor column, and it attaches imported people to those leaders.

## Step 9. Add an employee

Open **Employees**, then **Add employee**. Fill in:

- Full name
- Email, which must be unique
- BP ID, optional and unique when set. Used later for payslip lookup and door-card matching. Leave it blank when there is no badge or directory identity
- Directory employee id, optional. Links this local row to a Supabase directory UUID when one exists
- Phone, address, gender, date of birth, and nationality
- Department
- Team leader, which is required. The form uses the shared Supabase team-leader list when remote
- Reason for this team leader, which is required and stored in the history
- Line of business, which is optional. The form shows that line's KPI percentage and the money paid at 100%
- Job title
- Employment type: Full time, Part time, Contract, or Intern
- Joining date
- Salary
- Status: Active or Inactive
- Emergency contact name, phone, and relationship
- Profile photo, optional

Click **Save employee**. The system assigns the next ID, such as `EMP-0001`. Duplicate emails and duplicate BP IDs are rejected. A name is not accepted as a BP ID. Photos must be JPEG, PNG, or WebP and no larger than 2 MB. A photo can be viewed by an administrator or by that employee. The round picture is shown on the employee list, the employee record, **My profile**, and the top bar of a signed-in account that is linked to that employee. The same picture is the identifier next to that person's name on activity, leave, the leave calendar, HR letters, expenses, and the other people records. Creating or updating an employee also stores or refreshes an identity link for the BP ID and optional directory id.

On the employee page you can:

- Open a row to see the full record, including salary, BP ID when one is stored, the line of business, the KPI percentage and amount, and the team-leader history.
- Click **Schedule** to open that person's week.
- Click **Edit**. Changing the team leader asks for a new reason. Leaving the same leader does not add another history row.
- Click **Delete** and confirm. Deletion is blocked when the person has a user account, attendance, leave, or payroll. Set the status to Inactive in that case.
- Search by name, email, phone, or employee ID. The top-bar search opens this same list.
- Filter by department, team leader, and Active or Inactive.
- Click **Export CSV**. Cells that start with `=`, `+`, `@`, or a similar formula character are prefixed so a spreadsheet does not treat them as formulas.

### Import employees from Excel

On **Employees**, click **Import Excel** and choose an `.xlsx` file. The importer checks every worksheet and uses the header row that contains an agent name, even when blank rows or a title sit above it. A sheet with both an HR ID column and an agent column is preferred. Headers are matched without regard to case, extra spaces, or invisible characters. Accepted name headers are `Agent`, `Agent name`, `Name`, `Full name`, and `Employee name`.

| Header | Used as |
| --- | --- |
| Status, Employment status, Agent status | Active, unless the text says inactive, resigned, terminated, separated, or a similar word. `Active/Production` and `Nesting` stay active. The original words are kept on the employee |
| HR ID, HRID, Employee ID | Stored as the employee code when it is letters, numbers, and hyphens, up to 20 characters. The same HR ID later in the file is reported as a duplicate and is not imported again |
| BP ID, BPID, BP | External reference, also used later to match a door-card badge |
| Team leader, TL, Supervisor | Team leader, when this column is present. The leader is created when that name does not exist. A workbook that has no team-leader column still imports the agents and leaves an existing leader in place |

Names are trimmed, and repeated spaces between parts of a name are collapsed. An empty name or an invalid HR ID is listed with the row number. Existing employees are matched by HR ID and updated. A new HR ID creates a record. A placeholder email is created only for a new record that has no email. The import is one transaction: an unexpected failure rolls the workbook back.

When Supabase is configured, this import writes to the shared Supabase employees / team leaders / departments tables. The result on **Employees** shows how many rows were detected, created, and updated, plus duplicate HRIDs, skipped rows, invalid rows, and the reason for each one. If nothing is imported, the message is that reason.

## Step 10. Create a login for that employee

Open **Users**. This page is Super Admin only.

1. Click **Create account**.
2. Enter a username and an email. Both are stored in lowercase.
3. Enter a temporary password, or click **Generate**.
4. Choose the role: Employee, Team Leader, or HR Admin. **Super Admin** cannot be assigned here to anyone except the exclusive account `100045072` (and that role is already reserved). Employee accounts must be linked to an employee, and each employee can have only one account. When remote, creating a user provisions Supabase Auth + `profiles` / `login_accounts` / `user_roles`. A Team Leader created for name-based Supabase sign-in uses the full name as the login identifier.
5. Choose the linked employee.
6. Leave **Account is active** checked.
7. Click **Save**.

**Edit** can change the role, the link, and whether the account is active. You cannot deactivate your own account, demote or deactivate the exclusive Super Admin `100045072`, or rename that username. **Reset password** sets a new temporary password without showing the old one. Give it to the person and ask them to change it from **My profile** (or at the forced password-change gate).

## Step 11. Read and edit the weekly roster

Open **Schedules**. The page loads the saved Supabase roster for people who already have `weekly_schedules` rows. Directory employees without those rows do not appear until someone adds them (below).

The two cards show how many agents are in the roster the signed-in person is allowed to see, and how many schedule entries came back. An administrator typically sees on the order of 33 agents and 231 entries (seven days each); that count grows when agents are added. A team leader or employee sees a smaller count. The table columns are HR ID, employee name, then Saturday through Friday. A working day shows a label such as `02:00 PM–11:00 PM` or `08:00 PM–05:00 AM`. A rest day shows **Day off**.

Anyone who can open the page can search and filter the rows they are allowed to see, and can click **Export to Excel**. The workbook `weekly-schedules.xlsx` has HR ID, employee, and one column per day. The export contains the same people as the table: every agent for an administrator, the team for a team leader, and one row for an employee.

A Super Admin, HR Admin, or Team Leader can click **Edit week** on a row they are allowed to change. The form lists Saturday through Friday. For each day, tick **Day off** or enter a start and an end in 24-hour time. **Save schedule** writes those seven rows back to `weekly_schedules`. The save is refused unless all seven existing days are included, the times are `HH:MM`, and the agent still has at least 12 hours between one shift and the next. The activity log records the agent name and HR ID. The **Edit week** button is hidden for an Employee, and the save route rejects them.

### Add or remove an agent on the weekly roster

Use this when the person **already exists** in the shared directory (employee row / HRID / login). Do **not** use **Add employee** on the Employees page for that case.

**Who can do it:** Super Admin or Team Leader only. A Team Leader may only add or remove people on their own team. HR Admin cannot use these controls.

**Add agent to roster**

1. On **Schedules**, click **Add agent to roster** (header or Weekly roster panel).
2. Search by name or HRID for people who are active in the directory but not yet on the roster, **or** type the exact saved HRID.
3. Choose the default shift (`02:00 PM–11:00 PM` or `08:00 PM–05:00 AM`) and the day off (Friday by default).
4. Click **Add to roster**. The API inserts seven `weekly_schedules` rows and the agent appears in the table. You can then **Edit week** if the times need to change.

**Remove from roster**

1. On a roster row, click **Remove**.
2. Confirm. The seven schedule rows are deleted. The employee account, HRID, and directory record stay. Open named schedule exchanges for that agent must be resolved or cancelled first.

APIs: `GET /api/schedules/supabase/candidates`, `POST /api/schedules/supabase/members`, `DELETE /api/schedules/supabase/members/<employee_id>`.

### Exchange schedules (day / off swap)

On the same **Schedules** page, use **Exchange schedules** (administrators and team leaders) or **Request exchange** (employees).

1. Choose the two agents (an employee can only request for themselves and a teammate on the same team leader).
2. Choose what to exchange: working days, off days, or both.
3. Choose the scope: one day, selected days, or the full week. Match each of your days with one of theirs when the scope needs pairs.
4. Add a short message when an agent is requesting (team leaders / admins can confirm without a long note).
5. Submit.

**What happens next**

| Who started it | Result |
| --- | --- |
| Employee | Status starts as **pending_tl**. The team leader **forwards** it to the other agent. The peer must **accept**. Only then are both `weekly_schedules` rows rewritten and confirmation notices sent |
| Team leader or admin | Can send the request straight to the peer (**awaiting_peer**), or **apply immediately** so both schedules update and both agents get a confirmation notice |

Open requests appear under **Schedule exchanges** on the page. A requester can cancel; a team leader or admin can reject. An agent may keep only a small number of open requests at once. Swaps require Supabase (`schedule_swap_requests`). The 12-hour rest rule is checked again before the new weeks are saved.

### Open Schedule Exchange Marketplace

Use **Open marketplace** / **Publish open request** on **Schedules**.

1. Choose the weekday you want to exchange and the exchange type (days / off / both).
2. Optionally prefer the teammate’s weekday or off-vs-working day. Do **not** pick a teammate.
3. Publish. The request gets `expires_at = created_at + 4 hours`.
4. The backend finds eligible teammates (same team leader, valid swap, 12-hour rest, leave and conflict checks) and ranks them.
5. A Team Leader reviews current vs proposed schedules and **Approves** or **Rejects** a match.
6. Approval revalidates and updates **both** weekly schedules; rejection changes nothing.

Expired requests cannot be approved even if the UI still shows them briefly. See `docs/SCHEDULE_MARKETPLACE.md`.

When Supabase is configured, attendance measures late minutes, early departure, absences, and overtime from the shared weekly roster. When that week is missing, it uses **Late after** in Settings. Editing a row or applying an exchange on **Schedules** changes the Supabase roster used by those calculations.

The older local schedule routes remain on the API for that attendance math, including overnight shifts such as `15:00` to `00:00`. The Schedules screen no longer shows the old week picker or the **Fill 3 PM – 12 AM** button.

## Step 12. Record attendance

### Check in and check out

An employee opens **Attendance**. The **Today** card shows the scheduled shift, or a warning when no schedule exists.

- **Check in** and **Check out** use the server clock.
- One attendance record is allowed per employee per date. A second check-in for the same day is rejected.
- Arrival inside the late grace, measured from the scheduled start, stays Present. After that grace it is Late.
- Leaving inside the early grace is not counted as leaving early.
- A checkout shorter than the half-day threshold changes Present or Late to Half day.
- Checkout in the same minute as check-in stores 0 hours.
- Checking in on a rest day counts as time worked on a rest day.
- An overnight shift places a punch on the shift date or the next day, whichever sits on that shift.

Employees can change only their own current day. They cannot backdate a record. An account that is not linked to an employee cannot clock in.

### Read the month

Choose a month at the top of **Attendance**. The summary compares the schedule with the punches:

| Column | Meaning |
| --- | --- |
| Scheduled | Hours from the weekly schedule |
| Actual | Hours from check-in to check-out |
| Late | Minutes after the grace |
| Left early | Minutes before the scheduled end, outside the grace |
| Absences | A scheduled shift that has already ended, with no attendance and no approved leave |
| Missing in / Missing out | A shift with only one of the two punches |
| Overtime | Actual hours beyond the scheduled shift |

An administrator can click **Record N absences** to write Absent rows for finished shifts that still have no punch and no approved leave. When one employee is selected, a day-by-day table shows the shift, the punches, and the result.

### Add or correct a record directly

An administrator clicks **Add record**.

1. Choose the employee.
2. Choose the date.
3. Choose Present, Absent, Late, Half day, or On leave.
4. Enter check-in and check-out times when the status needs them.
5. Add a note if you want one.
6. Click **Save**.

**Edit** and **Delete** are on each row. Filter the list by date range, employee, and status. **Export CSV** downloads the filtered rows.

Approving leave creates On leave rows for those dates when no attendance row exists yet. Existing rows are left as they are.

### Ask for a correction

Anyone linked to an employee can submit a correction from the **Corrections** section:

1. Choose the date.
2. Enter the check-in, the check-out, or both.
3. Enter a reason.
4. Click **Request**.

The attendance row does not change until an administrator approves it. **Approve** writes the times onto that day. **Reject** asks for a note. The employee can cancel their own pending request.

### Import attendance from Excel

1. On **Attendance**, click **Excel template**.
2. The **Attendance** sheet has one row per employee and one column per day. Row 1 names the month. Row 3 has `HR ID`, `Agent`, then the days.
3. Mark a day with `P` present, `A` absent, `L` late, `H` half day, or `LV` leave. You can also write the full word, or Arabic marks such as حاضر and غياب. A time such as `09:00`, or a range such as `09:00-17:00`, is also accepted.
4. Leave weekend, holiday, and blank cells empty. Those cells are skipped.
5. The **Daily** sheet is the other accepted layout: `HR ID`, `Agent`, `Date`, `Status`, `Check in`, `Check out`, with one row per person per day.
6. Save the workbook and click **Import Excel**.

Rows are matched by HR ID. The result reports how many attendance rows were created, updated, and skipped.

BP ID on an employee is the external badge reference. It can be set on the employee form, accepted on create and update as `external_ref`, or filled from an Excel column named `BP ID`, `BPID`, or `BP`. The employee page shows the value when one is stored. An administrator can also call `POST /api/attendance/door` for a single swipe, `GET /api/attendance/door` for a day summary, and `POST /api/attendance/door-log` to import a come-and-go door file (including Arabic دخول/خروج marks) into `door_punches`, matched by BP ID. Attendance has no door-log button yet.

## Step 13. Profile photo

On **My profile**, a linked employee sees the saved photo beside the name. Choose a JPEG, PNG, or WebP file (keep under the server limit; new employees on Supabase require a photo), then click **Save contact details**. The new picture replaces the old object. The top bar loads it from the signed-in user and, when that copy is missing, from the linked employee. The image address includes the update time, so the new file replaces a cached one. It stays in the top bar for the rest of the session and comes back after sign-out and sign-in.

When Supabase is configured, employee and team-leader photos are uploaded by Flask into the private Storage bucket **`employee-photos`**. Only the object path is stored on the row / profile. The browser still loads the image through authenticated Flask routes (`/api/uploads/photos/…`); the service-role key never reaches the browser. Without Supabase keys, files remain under `backend/uploads/photos` with a random name. Another employee receives an access error.

Medical certificates are a different file. They live under `backend/uploads/medical` and are opened only by HR Admin and Super Admin. See `docs/SUPABASE_PROFILE_PHOTOS.md`.

## Step 14. Request and decide leave

These calculations follow this project's reading of Labour Law No. 14 of 2025, Ministerial Decision No. 294 of 2025, and the Social Insurance and Pensions Law. They are not a certificate of legal compliance. Review them against the official legislation and the company's contracts before relying on them.

### Annual entitlement

The balance panel on **Leave** shows the year, entitlement, accrued days, used days, pending days, carried-forward days, manual adjustments, and the available balance.

| Situation | Annual days |
| --- | --- |
| Less than six months with this employer | 0. The request can still be submitted. It waits for a Super Admin, who must give a reason to accept or reject it |
| Six months or more, still in the first year | A proportion of the first-year amount, using completed months divided by 12 |
| First-year rate | 15 days |
| From the second year with this employer | 21 days |
| Ten full years of service, or age 50 or older | 30 days |
| Disability or short stature | 45 days, in place of 15, 21, or 30 |
| Hazardous, unhealthy, or remote work | 7 extra days on top of the amount above |

Verified previous service counts only toward the ten-year amount. HR records it with `PUT /api/leaves/employees/<id>/service`, described under the leave API table. Unverified years are ignored. Previous service does not replace the six months with this employer, and it does not count toward the five years required for Hajj or Jerusalem leave. Someone under six months here stays at 0 even when age or earlier employers would otherwise qualify.

A full year must still be able to include at least 6 consecutive annual-leave days when the entitlement is 6 days or more. A shorter request is refused when approving it would leave fewer than 6 days and no 6-day block has been approved yet. A first-year proportion below 6 days is the exception.

Public holidays and weekly rest days are not deducted from annual leave. When the employee has a weekly schedule, the rest days are the days marked off. When there is no schedule, Friday and Saturday are the rest days. A request that falls only on those days is rejected.

### Other leave types

| Type | Rule |
| --- | --- |
| Casual / emergency | At most 2 days on one occasion and 7 days in the year. The days come out of annual leave |
| Sick | Does not reduce annual leave. The industrial sick-pay scale stays off. A Super Admin can turn that flag on only by sending `industrial_sick_scale` to the policy API. The Leave page has no checkbox for it |
| Maternity | 4 paid months, must include 45 days after the childbirth date, at most 3 times during service |
| Childbirth emergency | 1 paid day, at most 3 times during service |
| Examination | Recorded separately from annual leave |
| Hajj or Jerusalem | One paid month after 5 consecutive years with this employer, once during service |
| Unpaid | Does not reduce annual leave |
| Public holiday | Not deducted from annual leave |
| Half-day permission | Company setting. A Super Admin can turn it off, and can choose whether it deducts half a day from annual leave |
| Hourly permission | Company setting, 0.5 to 8 hours on one day. It does not deduct annual leave unless that option is checked |

The old emergency type is still accepted and follows the casual limits.

### Submit a request

On **Leave**, a linked employee fills in:

1. Type.
2. Start date and end date. Dates must fall within one year of today. Annual leave is at most 90 days. Maternity is at most 122 days. Hajj or Jerusalem is at most 31 days. Half-day, hourly, and childbirth emergency leave are one day.
3. Childbirth date, for maternity.
4. Hours, for an hourly permission.
5. A reason of at least 5 characters.
6. Click **Submit request**.

The employee sees only their own requests. That response does not include the six-month sentence. A pending request can be cancelled by that employee. A second request that overlaps a pending or approved request is rejected. The person's photo appears next to the name when an administrator reviews the row.

On **My profile**, the person can update phone, address, emergency contact, and photo, and can change the password. The password fields use the same show and hide control as sign-in. A Supabase account updates Auth. A local account updates the hash in SQLite. The new password still needs 8 to 128 characters, at least one letter, and one number, and it must differ from the current password.

### Sick leave documents

For sick, maternity, or examination leave, a certificate can be uploaded as a PDF, JPEG, PNG, or WebP file of 5 MB or smaller. The record stores the file, the issuing medical authority, the certificate start and end, the verification status, HR notes, and the approval history. HR sets the status to Pending, Verified, or Rejected. Only HR Admin and Super Admin can download the file. The leave calendar and ordinary viewers do not see the medical reason.

### What the Leave page shows

**Company leave policy** is visible to a Super Admin only. It has four checkboxes: allow half-day permission, deduct that permission from annual leave, allow hourly permission, and deduct hourly permission from annual leave. **Save policy** sends the loaded policy back, so the approval path already stored on the server is kept. The page does not show a control for the approval path, the industrial sick-pay flag, or the overdue period.

A linked employee uses **New request**. An administrator or team leader sees **Approve** and **Reject** on a pending or documents-requested row that is not their own. Reject asks for a reason. The employee sees **Cancel** on their own pending row, and that button deletes the request. **Export CSV** is for HR Admin and Super Admin. Medical reasons are left blank for viewers who are not allowed to see them.

Annual or casual leave for someone who has been with this employer for less than six months is sent to a Super Admin. The Leave page shows **Six months with this employer are required before annual or casual leave.** on that row for the Super Admin only. **Approve** and **Reject** both open a reason box, and the reason must be at least 3 characters. An HR Admin or a Team Leader does not see that sentence and does not see those buttons. The API refuses their decision. The employee who submitted the request does not see the sentence either.

The starting approval path stored in the database is HR Admin, so an HR or Super Admin approval still finishes the request. The optional path is Team Leader, then HR Admin. A team leader is matched by username to the team-leader name. If the employee has no team leader, the request starts at the next step. Nobody can approve their own request. A finished approval writes On leave attendance for every calendar day that does not already have attendance, and records a balance transaction when the type uses annual leave.

### Leave actions that exist only on the API

These rules run when the API is called. The Leave page does not yet have a button for them.

| Action | Call | Who |
| --- | --- | --- |
| Change the approval path, half-day and hourly flags, industrial sick scale, or overdue days | `PUT /api/leaves/policy` | Super Admin. `approval_levels` is `hr_admin`, or `team_leader` then `hr_admin`. Overdue days are `escalate_after_days`, from 1 to 30, starting at 3 |
| Ask for documents | `POST /api/leaves/<id>/decision` with `decision` `request_documents` and a note of at least 3 characters | The current reviewer. Status becomes Documents requested |
| Change dates on an open request | same path, `decision` `amend`, with `start_date` and `end_date` | The employee or an administrator. The balance is checked again |
| Escalate an overdue request | same path, `decision` `escalate` | HR Admin or Super Admin, and only after the overdue period |
| Cancel an approved request | same path, `decision` `cancel` | HR. This removes On leave rows whose note starts with "Approved " and whose check-in is empty, and writes the days back |
| Delete an open request | `DELETE /api/leaves/<id>` | The employee, when the status is Pending or Documents requested. **Cancel** on the page is shown only for Pending, and it calls this delete |
| Manual balance adjustment | `POST /api/leaves/adjustments` | HR Admin or Super Admin. Days may be positive or negative. The reason is at least 5 characters |
| Article 125 settlement | `POST /api/leaves/settlements` | HR Admin or Super Admin. Year, days, and a reason of at least 5 characters. Days cannot exceed the carried balance. The current-year entitlement stays |
| Previous service and special entitlement | `PUT /api/leaves/employees/<id>/service` | HR Admin or Super Admin. Fields are `previous_service_years` from 0 to 60, `previous_service_verified`, `has_disability`, `short_stature`, and `hazardous_work`. Unverified years are ignored. The employee form has no fields for these |
| Delegate approval | `POST /api/leaves/delegations` | A reviewer, for a date range. Nobody can delegate to themselves |
| Upload a medical certificate | `POST /api/leaves/<id>/certificate` | The employee or an administrator, on sick, maternity, or examination leave |
| Download or verify that certificate | `GET` or `PUT /api/leaves/certificates/<id>` | HR Admin or Super Admin |
| Record work on a public holiday | `POST /api/leaves/holiday-work` | HR Admin or Super Admin. Compensatory day or double wage. It does not change payroll |
| Read approval history | `GET /api/leaves/<id>/history` | A signed-in user who is allowed to see that request |

Statuses are Pending, Documents requested, Approved, Rejected, and Cancelled. Every submit, approval, rejection, document request, date change, escalation, and cancellation is stored in the approval history. Balance changes are stored as transactions.

### Sick leave documents

For sick, maternity, or examination leave, the certificate API accepts a PDF, JPEG, PNG, or WebP file of 5 MB or smaller. The record stores the file, the issuing medical authority, the certificate start and end, the verification status, HR notes, and the approval history. HR sets the status to Pending, Verified, or Rejected. Only HR Admin and Super Admin can download the file. The Leave page has no upload control yet, so a person using only the screen cannot attach the file. The leave calendar and ordinary viewers do not see the medical reason.

### Balances, holidays, and settlement

Carried days from earlier years stay available. They are not wiped on a schedule. The balance panel says when a carried year is more than three years old and still needs an Article 125 settlement. It also shows the adjustment total. Recording the settlement or the adjustment uses the API calls above. The current-year entitlement stays in place.

**Leave calendar** is in the sidebar for every signed-in role. **Week** shows one Saturday–Friday row. **Month** shows the month grid. Each entry shows the employee photo and name, department, team leader, leave type, dates, and status. Medical notes stay off that grid.

The holiday list is seeded from the names in Ministerial Decision No. 294 of 2025: Coptic Christmas, 25 January Revolution and Police Day, Sham El-Nessim, Sinai Liberation Day, Labour Day, 30 June Revolution, 23 July Revolution, Armed Forces Day, Islamic New Year, Prophet's Birthday, Eid Al-Fitr, and Eid Al-Adha. HR can add a date on **Leave calendar**, including another non-Muslim religious holiday. Groups are National, Islamic, Christian, and Other. Lunar dates must be confirmed each year. Correcting an existing holiday date is `PUT /api/leaves/holidays/<id>`. The calendar page lists holidays and adds new ones; it does not edit a saved row in place.

### Workday

Workday sync is present and turned off. It does not contain a Workday address, tenant, or secret. `POST /api/leaves/workday/sync` accepts `employee`, `leave`, `balance`, or `cancellation`. The attempt is saved in `workday_sync_logs` as failed, and the failure row is committed before the error is returned. The call fails until `WORKDAY_ENABLED`, `WORKDAY_TENANT`, and `WORKDAY_CLIENT_ID` are set. Even then the code refuses to call an endpoint, because no endpoint is configured. `GET /api/leaves/workday/source` returns the current source map: this HR system is the source for the employee identity used by leave, the request, the balance, the approval, the cancellation, and public holidays. That map is the running behaviour. The later VXI evaluation proposes a different owner for employee master data, and that proposal is not switched on.

## Step 15. People operations

These pages sit under **People** in the sidebar. Each list has **Add**, **Edit**, and, for an administrator, **Delete**. The employee photo is shown next to the employee name. When Supabase is configured, records are stored in the matching Supabase tables and written to the activity log.

### Recruitment, onboarding, and offboarding

**Recruitment** holds vacancies, candidates, interviews, interview evaluations, and job offers. A vacancy carries department/requisition fields and a lifecycle of Draft, Pending approval, Open, On hold, or Closed (`openings` may be zero when closed). A candidate belongs to a vacancy and moves through Draft / Pending approval / Applied / Screening / Interview / Assessment / Offer / Hired / Rejected, with optional source, CV reference, and offer fields. An interview can store type, score, and recommendation; evaluations capture per-evaluator criteria. **Hire & onboard** creates the employee/onboarding path from a hired candidate (`POST /api/hr/candidates/<id>/hire`).

**Onboarding** starts an induction case for an employee, with a start date and In progress or Completed. Tasks belong to a case and can be marked done. Completing a course enrollment is available as a workflow action where configured.

**Offboarding** opens a resignation or termination. It stores the last day, Open, Clearance, or Closed, clearance notes, and whether assets were returned.

### Performance, training, documents, enrollment, and benefits

**Performance** uses performance cycles plus appraisals (self and manager ratings, confidential flag, complete workflow), objectives with KPI weight/due date, recognitions, performance improvement plans, and development recommendations.

**Training** stores courses (category, mandatory flag, cost, validity), scheduled **training sessions**, enrollments (session, attendance, assessment score), a skills catalogue with employee proficiency, training needs, and career development plans.

**Documents** is the personnel-document register plus the **external person enrollment** hub (not the medical-certificate store). The register holds Contract, ID, Certificate, or Other, a title, an optional reference, optional expiry / renewal reminder days, approval status, and version history. Downloads for private Storage objects use `GET /api/hr/documents/<id>/download-url` (role-gated signed URL + access audit). Enrollment flow:

1. Register an external person (separate from `employees`).
2. Generate a checklist from active `enrollment_document_requirements`.
3. Upload PDF/JPG/PNG to private Storage `external-person-documents`.
4. Verify or reject (rejection needs a reason); replacements create new versions.
5. When mandatory items are verified (or Not Applicable with reason), status becomes `ready_for_enrollment`.
6. Approve enrollment, then complete joining date, team leader, and photograph through employee creation.
7. Document metadata is preserved on `employee_documents`; verification history stays on the external-person tables.

Configure requirements under **Documents → Document requirements** or `/api/enrollment/requirements`. Full detail: `docs/EXTERNAL_PERSON_ENROLLMENT.md`.

**Benefits** stores plans (eligibility and contribution fields), enrollments with optional end date and costs, and **compensation reviews** (proposed salary, review type, approval status) that do not by themselves rewrite payroll rows.

### Expenses, letters, cases, and the manager desk

**Expenses** is open to every role. An employee submits the date, category, amount, and description for their own claim. The status starts as Submitted. An administrator sees every claim, chooses the employee, and decides Approved, Rejected, or Paid through the expense decision API / Manager desk. An employee can edit only their own open claim. Only an administrator can delete a claim.

**Cases** lets an employee or team leader open an HR / payroll / attendance / IT / facilities request with priority. Administrators move status through Open, In progress, Resolved, or Closed and can record a resolution.

**Self-service** shows the linked employee's photo, name, HR ID, job title, and email, with links to **My profile**, **Leave**, and **Expenses**. The person can request an employment, salary, experience, or other HR letter and enter the purpose. An administrator marks it Requested, Issued, or Declined. This page does not send email.

**Manager** is for Super Admin, HR Admin, and Team Leader. A team leader is matched by username to the team-leader name and sees that team's active employees, pending leave, and submitted expenses. Administrators see a wider list. The photo appears beside each pending name.

### Disciplinary, grievances, and lifecycle

**Disciplinary** opens a warning or an investigation, with the opened date, a summary, Open or Closed, and an outcome.

**Grievances** is a separate restricted register (Open, Under review, Closed) with subject, details, outcome, and a restricted-access flag. It is not the same workflow as disciplinary cases.

**Lifecycle** records a transfer, promotion, salary change, job change, probation, confirmation, contract end, or termination. Each row has an effective date, the previous value, the new value, Planned or Applied, and notes. Saving a row here does not by itself change the employee form or a payroll record.

### Sites, workforce, equipment, and schedule templates

**Sites** stores multi-site work locations (name, code, city, address, Active or Inactive) used for planning.

**Workforce planning** stores headcount plans by optional site, department name, period, target vs allocated headcount, and Draft / Approved / Closed. Administrators can open a headcount summary and **Sync from roster** to refresh allocated counts from the active weekly roster.

**Equipment** tracks uniform, laptop, headset, badge, or other issues: quantity, issued / returned dates, condition, and Issued / Returned / Written off.

**Schedule templates** (sidebar **Schedule templates**) stores named shift patterns with start/end times, preferred day off, and rotation length for coverage planning. Applying a template to the live weekly roster is a separate Schedules action; the template register itself does not rewrite agent weeks automatically.

## Step 16. Run payroll

Open **Payroll**. Only Super Admin and HR Admin can open the payroll desk. An employee or a team leader opens **Payslip** instead, described below. Nothing is sent to a bank while the finance pilot is active.

### Finance pilot (current gate)

Payroll is authorized for a **controlled finance pilot**, not for live bank payment. Full audit: `docs/PAYROLL_AUDIT_REPORT_2026-12-02.md`. Calculation reference: `docs/PAYROLL_CALCULATION.md`.

| Control | Behaviour |
| --- | --- |
| Pilot mode | `payroll_pilot_mode=1` by default |
| Designated period | **2027-03** (`payroll_pilot_year` / `payroll_pilot_month`) |
| Record tag | `is_pilot=true` and notes tagged `[FINANCE PILOT]` when the period matches |
| Finalize | Lock and Mark paid are refused for any other month while pilot mode is on |
| Bank | `payroll_bank_transfers_enabled=0`; `POST /api/payroll/bank-transfer` returns **409**. Mark paid uses channel `pilot_authorization_no_bank` |
| Accountant review | `GET /api/payroll/<id>/accountant-review` and the UI review modal before approval; snapshot stored on approve |
| Period recon | `GET /api/payroll/finance-reconciliation?year=&month=` |
| Legal rates | `GET /api/payroll/legal-rates` |

Turn on bank transfers only after the accountant checklist is documented and `payroll_pilot_checklist_complete=1` is set.

### Statutory rules the calculator uses

- Overtime day / night premiums Art. 121: ×**1.35** / ×**1.70** on the Art. 1 reference wage (basic + variable increase lines), not basic alone.
- Clock start/end on an overtime line can auto-split day vs night using an approximate Cairo sunrise/sunset table.
- Rest-day work pays cash and opens a **compensatory leave credit**; holiday work is cash ×2 or compensatory day. Lock/pay stay blocked while those credits are still pending.
- Social insurance allowance exclusion ≤ **30%** of contribution wage (Law 148). Representation is not excludable.
- Hourly divisor remains company policy **240** (30×8) unless contracts document another figure.
- Preview, stored row, payslip, and approved figures are checked to match in automated tests.

### Concurrent payroll for the same month

One payroll row is allowed per employee per month (SQLite unique `(employee_id, year, month)`; remote uses `payroll_period_id` + `employee_id`). Creating or advancing many different employees for the same month at the same time is safe: each calculation is independent, and a duplicate create returns **409**. Remote lifecycle transitions and accountant approval use guarded RPCs so a second concurrent Approve / Lock / Pay / accountant approve loses with **409** instead of double-applying. There is no bulk “generate all employees” button yet — create rows one by one (or via the API). Heavy simultaneous remote creates may queue on the Supabase HTTP pool (size 4) without corrupting amounts. See `docs/CONCURRENCY_AUDIT_REPORT_2026-12-06.md`.

### Lines of business

Open **Lines of business**. Only a Super Admin sees this page.

1. Click **Add LOB**.
2. Enter a name of 2 to 120 characters. Names are unique even when the letter case differs.
3. Enter **KPI score (%)** from 0 to 100. A leading plus or minus is rejected. 100% pays the full amount.
4. Enter **KPI amount**, the money paid when the score is 100%. The amount can be 0 to 10,000,000.
5. Click **Save**.

The table shows the name, the percentage, and the amount at 100%. **Edit** changes those fields. **Remove** deletes the line and clears it from any employee who was attached to it. An HR Admin can still choose an existing line on an employee or on a payroll row. That person cannot add or remove lines.

Paid KPI money is the amount multiplied by the percentage and divided by 100. A score of 80 on an amount of 5,000 pays 4,000. The paid amount is stored as a taxable and insurable increase named **Base incentive (KPIs)**. The payslip and the PDF show the percentage, the amount at 100%, and the amount paid.

### Add a payroll row

1. Click **Add payroll**.
2. Choose the employee. The basic salary is filled from the employee record, and you can change it.
3. Choose the month and year. One record is allowed per employee per month.
4. Choose a line of business if this month uses one. The KPI percentage and amount are copied from that line, and you can change them on this row. Leave the line blank when there is no KPI pay.
5. Leave the Egyptian deduction boxes checked, or clear one. The boxes are old age, disability and death, the end-of-service reward, sickness insurance, the martyr contribution, and salary tax. They start checked.
6. Add each increase. Choose the type, enter the amount and a reason, and note days or hours when you want them on the payslip. For overtime, rest day, and holiday lines, enter quantity and (when asked) work date / start / end so day–night split and compensatory credits can run. **Taxed** and **Insured** start on. Turn one off when that amount should stay out of salary tax or the insurable wage. Types cover allowances, overtime and shift pay, bonuses and commissions, and adjustments such as a raise or leave encashment.
7. Add each deduction. Attendance types ask for a quantity and a reason. The amount is calculated from the basic salary. Other types ask for an amount and a reason.
8. Read the payslip preview. It updates as you type and should match the amounts stored after save.
9. Click **Save**. The row is stored as **Draft** with payment status **Pending**. Paid is only set later through **Mark paid** after the lifecycle steps below — the create form does not mark a row paid. If the month is the designated pilot period, the row is tagged as a finance-pilot record.

The server calculates the amounts. A net salary sent by the browser is ignored. Saving again replaces the increase and deduction lines for that month while the row is still editable. When Supabase is configured, the row is written to `payroll_records` (and the month to `payroll_periods`) with a UUID id.

Absence, unpaid leave, and half days use a daily basic wage of the monthly basic salary divided by 30. Lateness and early leave use that day and an 8-hour working day, counted in minutes. Those five types reduce the wage before social insurance and salary tax. A penalty is a number of days of basic wage and is taken after tax. The penalty days in one month cannot exceed five, including when they are split across more than one line.

Gross pay is basic salary plus every increase, including the KPI line and any copied allowance types. The insurable wage is the basic salary after unpaid time, plus the insurable part of the increases, raised to the yearly minimum or cut at the yearly maximum. Those caps are stored for 2022 through 2027 and rise each January. Years outside that range use the nearest stored year.

| Line | Rule |
| --- | --- |
| Employee insurance | 11% of the insurable wage when all three employee shares stay on: 9% old age, disability and death, 1% end-of-service reward, and 1% sickness. A cleared box drops that share |
| Employer insurance | 18.75% of the insurable wage, shown only. It is not taken from the employee |
| Martyr contribution | 0.05% of gross salary under Law No. 16 of 2018, as amended by Law No. 4 of 2021. Taken after salary tax. It is separate from social insurance and can be turned off |
| Taxable pay | Earned basic salary plus the taxable part of the increases |
| Taxable income | `(taxable pay − employee insurance) × 12 − 20,000` personal exemption, or 30,000 when the employee has a disability |
| Monthly salary tax | The annual tax from Income Tax Law 91 of 2005, as amended by Law 7 of 2024, divided by 12. Clearing the salary-tax box stores zero |
| Net salary | Gross − unpaid wage − employee insurance − monthly salary tax − other deductions − martyr contribution |

The payroll table and the CSV export show gross pay, the insurable wage, both insurance shares, tax, other deductions, net salary, the lifecycle status, payment status, and payment date. **Payslip** opens the sheet for that row. **Edit** recalculates a draft or submitted row. **Delete** removes that month only while it is still draft or submitted. Approved, locked, and paid rows stay as they were saved.

### Open a payslip

On the payroll desk, **Payslip** opens the sheet. **Print** prints that sheet. **Download PDF** appears only when the payment status or the lifecycle status is paid. The file is built in the browser. The name looks like `payslip-EMP-0001-2026-03.pdf`.

The sheet names the company, the month, and the payment date when one is stored. Employee details are the name, HR ID, line of business, job, email, KPI percentage, KPI amount at 100%, KPI pay, and the annual leave balance for that year. Earnings list the basic salary and each increase with its reason. Deductions list each line, then social insurance and its three shares, salary tax, and the martyr contribution when those amounts are on. Net payment is at the bottom. Employer insurance is shown as a note and is not subtracted again.

An employee or a team leader uses **Payslip**:

1. Choose the month and year.
2. Enter the BP ID stored on their own employee record. A BP ID that belongs to someone else is rejected.
3. Click **Open payslip**.

The page shows that saved month, with the same print and PDF rules. There is no payslip until a payroll row exists for that person and month. The lookup does not open the payroll desk, and it does not list other employees.

Each new row starts as Draft. The Status column shows the lifecycle (`draft`, `submitted`, `approved`, `locked`, `paid`). Payment status can still show Pending until **Mark paid**. The buttons then move it one step at a time:

1. **Submit**
2. **Approve** — from Submitted for any administrator; a Super Admin also sees **Approve** on Draft and may approve a batch they prepared
3. **Accountant approval**, with a note (review the accountant-review package first). Prefer a different administrator from the HR approver. There is no separate accountant role. On remote, the note and figure snapshot are stored in the payroll calculation snapshot until dedicated accountant columns exist in Supabase
4. **Lock** — refused while pilot mode is on for any period other than **2027-03**, while compensatory leave credits are pending, or while statutory re-validation fails
5. **Mark paid** — same gates as Lock; does not send a bank file while transfers are disabled

Lock and Mark paid stay unavailable until accountant approval is recorded. They do not run by themselves. **Reopen** asks for a reason of at least 3 characters, returns the row to an earlier editable state, and clears accountant approval. Employer cost is stored on the row as basic salary plus allowances plus the employer insurance share. Activity text for these steps names the new status and does not include the salary amounts.

### Allowances

Open **Allowances**. A Super Admin or HR Admin can add a type with a name, a default amount, and two flags: taxable and insurable. Inactive types stay in the list and are not offered on a new payroll. When a payroll is saved, the chosen types are copied onto that payroll. Editing the type later changes future payroll only.

### Reconciliation

Open **Reconciliation**. This screen compares a file with the payroll calculated in this application. Workday, when a company already uses it, stays the official system. This application does not call a Workday API and does not replace Workday records. A file import is the only connection.

1. Download the Excel template.
2. Choose the month, year, and source. The source is **Workday file** or **Other payroll file**.
3. Choose a `.csv` or `.xlsx` file and click **Check file**.
4. Read the validation result. Missing required columns, unknown employee IDs, duplicate employee IDs, invalid numbers, and invalid dates are listed. **Import and compare** stays unavailable until the file passes.
5. Import the file. The original file is kept under `backend/uploads/payroll-imports`. The same file cannot be imported again for the same month, year, and source.
6. The comparison matches employee ID, basic salary, allowances, gross salary, employee insurance, employer insurance, income tax, other deductions, and net salary.

Each compared field keeps the internal amount, the imported amount, the difference, and a status: matched, difference, missing from the import, missing from the internal payroll, invalid data, or not compared. A blank amount is missing data. It is not treated as zero. Differences of 0.01 or less are treated as rounding. Net pay, income tax, and both insurance shares are critical when they differ by more than that.

Open **Discrepancy center** from the result. It shows how many employees were compared, how many matched, how many differ, how many are missing, how many critical items are still open, and how many are resolved. A reviewer can add a note, resolve an item, or reopen it. Those notes are a review history. They do not change the imported file or a payroll amount.

Locking payroll does not require a reconciliation report unless the setting `payroll_reconciliation_required` is `1`. It starts as `0`, so existing payroll can still be locked. When it is `1`, lock is refused until that period has a reconciliation run. An open critical discrepancy also blocks the lock while `payroll_block_critical` is `1`. Another authorized user can allow the lock by sending an exception reason of at least 3 characters. The person who ran the comparison cannot approve that exception. The exception is stored on its own and written to the activity log without the salary amounts.

**Export CSV** on the reconciliation result downloads the comparison. Team leaders and employees receive 403 on these routes.

The rates are the project's reading of Law 148 of 2019 and Law 7 of 2024. The calculation does not certify legal compliance. Reconciliation does not certify that a Workday file or this calculation is the legally correct payroll.

## Step 17. Read the dashboard and executive HR analytics

Sign in as an administrator and open **Dashboard**. The cards read the database:

- Attendance today, as a percentage of people whose shift has started
- Late today
- Working now, people who checked in and have not checked out
- Absent today
- On leave
- Overtime this month
- Payroll this month
- Total employees
- Pending leave requests

Below the cards:

- Today's roster of people who are late, still working, absent, or on leave
- Attendance for the last 7 days
- How many employees sit in each department, including anyone unassigned
- How many employees sit with each team leader
- The newest employees
- Recent activity, such as created employees, team-leader changes, attendance, leave decisions, and payroll. The acting person's profile photo sits beside the username when that account is linked to an employee

**Add employee** and **Review leave** jump to those pages.

An employee or team leader dashboard is personal. It shows that person's name, today's status, pending requests, approved leave days, the next leave date, and their own recent activity. When the account has no linked employee, the page asks a Super Admin to link it. **Attendance** and **Request leave** are the two actions on that dashboard.

For senior HR metrics, open **Executive HR Overview** or **HR Analytics** (Super Admin / HR Admin). Those pages call `/api/hr/analytics/executive` and show workforce, hiring, attendance/leave, and exception cards. A metric labelled unavailable means the remote source fields are missing or out of scope — it is not the same as a verified zero.

## Step 18. Export reports

Open **Reports**. Choose a tab:

- Employees, with department, team leader, and Active or Inactive
- Attendance, with a date range and status
- Leave, with status
- Payroll, with year, month, and payment status
- Departments
- Team Leaders

The page previews the matching rows. **Export CSV** downloads every matching row, not only the preview page. Salary appears in the employee and payroll files because this page is limited to administrators.

The same export buttons also exist on Employees, Departments, Attendance, Leave, and Payroll.

## Evaluation direction for VXI Egypt

Reviewed on 26 November 2026 and updated after the 30 November 2026 Supabase operational cutover, the 2 December 2026 payroll readiness / finance-pilot authorization, the 4–6 December 2026 schedule-exchange marketplace, enrollment documents, and multi-admin concurrency work, the 9 December 2026 email/theme/help delivery, the 12 December 2026 PayCare AI verification, and the 14 December 2026 HR management expansion / document security / executive analytics work. This section is the architecture review, the gap list, and the roadmap. It does not add a module. It is a proposal for a controlled pilot with an authorised VXI HR or HRIS team. It is not a VXI product, not a Workday connection, and not an approval.

Workday stays the system VXI already runs. This application keeps operational work that HR does beside it. Nothing in this section is switched on against a VXI tenant. Demo people, when they are added later, must be fictional. Do not load real VXI employee records.

### How it is built

The browser uses React 18 and Vite. Flask serves the API on port 5001. Sign-in for provisioned accounts uses Supabase Auth, including the exclusive Super Admin (`100045072`). A local username can still sign in against SQLite when Supabase has no matching account. With the keys set, directory, roster, attendance, leave, payroll, allowances, notifications, settings, people modules, corrections, door punches, and user provisioning read and write Supabase. SQLite remains for pytest and residual local helpers. Attendance math for a new punch uses the shared weekly roster when remote, or **Late after** in Settings when that person has no week saved.

Sessions last 8 hours, the cookie is HTTP-only, and changing data requires the CSRF token. Passwords are hashed. Profile photos and medical certificates are ordinary files on disk. The activity log records sensitive changes. Roles are Super Admin, HR Admin, Team Leader, and Employee, checked on the server. Only `100045072` may hold Super Admin. In-app notifications and the temporary-password gate sit on top of that session.

Several people can open the same Supabase project from different computers when each computer runs this API with the same Supabase keys. Operational writes are shared through PostgreSQL. Do not bulk-copy the local SQLite employee dump onto the live directory.

`backend/app/routes/backups.py` and `backend/app/services/backup.py` list and create a SQLite copy through `/api/backups`. Retention defaults to 14 copies via `BACKUP_RETENTION`. Settings has no backup button yet. Restore steps remain in `docs/RECOVERY.md`. Operation mode is described in `docs/OPERATION_MODE_CHECKLIST.md` and `docs/OPERATION_TESTING.md`.

### Source of truth today, and the proposal

Supabase is the source for passwords, roles, the employee directory, team leaders, the weekly roster, attendance punches, leave, departments, settings, notifications, people-module lists, lines of business, allowance types, and payroll records (including lifecycle approve / lock / pay when remote). Workday is not connected by an API. A payroll file can be imported and compared, and that import does not update Workday or a locked payroll row. Local employee rows that are not already in Supabase stay in SQLite and are not shown in the shared directory. Reconciliation import batches remain the most incomplete remote area.

The proposal, after VXI IT and HRIS name a sandbox, a worker id, and the fields Workday owns:

| Field | Owner before that approval | Owner after an approved read |
| --- | --- | --- |
| Worker id, job, manager, employment status | This app | Workday. This app would store a copy and would not overwrite it |
| Department name | This app | Workday for the official org. Site and client/program would stay here |
| Leave request in progress | This app | This app, until an Absence push is approved |
| Balances shown to employees | This app's entitlement draft | This app, unless HR maps them to Workday Absence |
| Medical files and case notes | This app | This app. They are not sent to Workday by default |
| Public holidays | This app, edited by HR | This app |
| Door punches and attendance corrections | This app | This app, until Time Tracking is in scope |

No tenant URL, client secret, or permission set is included, and none should be invented. Production sync stays off until that approval exists. `WORKDAY_ENABLED` must stay unset until then.

### What already covers the brief

| Area | What you can use now |
| --- | --- |
| Employee directory | The Supabase roster, with search. Excel import and admin employee edits write to Supabase when remote |
| Attendance | Check-in, check-out, missed punches, absences, grace, Excel import, correction approval, and door-card APIs by BP ID |
| Access and audit | Four roles on the API, HTTP-only sessions, CSRF, the activity log, and in-app notifications |
| Payroll controls | Draft through Paid with accountant approval; Super Admin may complete approve alone; Art. 1 / Art. 121 OT, compensatory leave gates, finance pilot (2027-03), bank transfer blocked |
| Schedule exchanges | Named-agent day/off/week swaps with TL forward + peer agree, TL/admin apply-now, and open marketplace (department-scoped auto-match + TL approve + 4-hour expiry) |
| Enrollment documents | External-person checklist, Storage uploads, verify/reject, ready → approve → complete into employees |
| HR lifecycle expansion | Vacancy/candidate/offer workflows, hire-and-onboard, performance cycles/PIPs, training sessions/skills, compensation reviews, employment history |
| Secure document downloads | Role-gated short-lived signed URLs + access audits for private `employee-documents` |
| Executive analytics | Live workforce / hiring / leave metrics with explicit unavailable markers (`/executive-hr`, `/hr-analytics`) |
| Concurrency guards | Leave decide / payroll transition / accountant approve RPCs; duplicate payroll → 409; employee `row_version` |
| AI assistant (optional) | Role-scoped Q&A with live retrieval; Super Admin AI Admin; Ollama optional |
| Workday left off | A sync attempt writes a failure log and calls no address |

### What is only partly there

| Area | What exists | What the pilot still needs |
| --- | --- | --- |
| Leave operations | Balances, holidays, calendar, cancel, and HR approval. Half-day and hourly flags are company settings | Day counts are a project reading of the law. They need an HR-editable policy that is labelled as not approved by VXI. Several leave actions are API-only, listed in Step 14 |
| People registers | Onboarding, offboarding, training (sessions/skills), benefits + compensation reviews, documents (versions + signed download), letters, discipline, grievances, sites, workforce plans with roster sync, equipment, cases, schedule templates, and lifecycle lists (including probation / contract types) | Lists still do not auto-confirm probation, renew a contract, or issue a letter file; client/program filters remain thin |
| Organisation | Department plus a team leader, plus a **Sites** register and headcount plans. A manager match is the username equal to that leader's name | Client/program on the employee, and deeper site filters on dashboards/reports |
| Documents and letters | Personnel register plus enrollment uploads to private Storage. Letters store Requested, Issued, or Declined. No email is sent | Broader employee personnel-file UX parity with medical certificates, and a draft letter that can be marked issued with a downloadable file |
| Social insurance | Payroll estimates the 11% employee share, split into 9%, 1%, and 1%, and the 18.75% employer share. A row can turn a share, the martyr contribution, or salary tax off. Reconciliation can show where a file disagrees | An insurance number and status on the employee. This app does not file with an authority |
| Payroll review | Draft through Paid on Supabase when remote, accountant approval and reopen, itemized increases and deductions, KPI shares, allowance snapshots, adjustments that the creator cannot approve (API), printed payslip / PDF when paid, file import comparison, finance-pilot period lock and no bank pay | A dedicated accountant role, NOSI-certified live rate tables, fuller remote line-item / reconciliation parity, bulk “generate all employees” for a month, and a Payroll-page form for standalone adjustments. Exit pilot only after the accountant checklist |
| Dashboards | One operations dashboard and a personal page: today's attendance, a 7-day trend, headcount, department, and team leader. Top-bar notifications for leave, corrections, schedule swaps, and document expiry | Leave use, attrition, probation, and contract dates, filtered by site, department, team, and client |
| Shifts | Supabase holds the roster; when remote, attendance math and punches use that roster / `attendance_records`. Named exchanges and the open marketplace (auto-match + TL approve + 4-hour expiry) update both agents’ weeks | One schedule rule everywhere, including offline fallback. Cross-team marketplace matching and calendar-date-only swaps beyond the weekly roster are not built |
| Security depth | Hashed passwords, role checks, medical files limited to HR, backup API with retention, health check for database and disk | A Settings backup button, restore UI, and finer access on personnel files. Files are not encrypted at rest |
| Overtime | Hours are calculated from the shift and shown on Attendance, the dashboard, and reports. An overtime **request** register exists in the people suite API (`overtime`) | A first-class Attendance/Payroll UI path so every OT hour on the payslip is tied to an approved request |
| Door cards | Swipe and door-log import APIs matched by BP ID | An Attendance-page import button |

### What is missing

- Probation / contract **reminder dashboards** and one-click confirmation that updates the employee record (lifecycle list types exist; automated alerts and form sync do not).
- A live Workday read of worker, organisation, job, manager, and status. The current sync log is a failure row only. File import on **Reconciliation** compares a spreadsheet. It is not that API.
- Deeper attrition / renewal drill-downs and export packs. **Executive HR Overview** / **HR Analytics** now cover live workforce and hiring metrics (with unavailable markers); classic **Reports** remain employees, attendance, leave requests, payroll, departments, team leaders, and headcount plans.
- Full Arabic UI localisation. Attendance Excel import already accepts Arabic marks such as حاضر and غياب; the AI Assistant and page-translate path can answer or translate in Arabic when configured.
- VXI branding. The sidebar mark is "HR" and the theme is navy, white, and cyan. Branding waits until VXI allows it.
- A fictional VXI Egypt dataset. The shared directory is the Supabase roster already stored for this project. The local SQLite file also has rows that are not in that roster.
- Production Supabase Realtime UI and a dedicated background worker for large payroll batches (job tables exist; operator UX is incomplete).

Legal leave rules stay configurable only for the four company checkboxes and the policy API fields. The 15, 21, 30, and 45 day amounts are code in `backend/app/services/leave_law.py`. They are not confirmed VXI policy.

### Roadmap

The stack stays React, Flask, session sign-in, and Supabase until a written cutover says otherwise. Each phase is meant to be shown on fictional data.

1. **Policy and organisation.** Put leave day-counts, carry-forward, and half-day rules in an HR-editable policy with a visible label that VXI has not approved them. Wire client/program and probation/contract end onto the employee card and alert list (sites and lifecycle types already exist as registers). Do not email a real workforce.
2. **Workflows HR can click through.** Turn lifecycle probation/confirmation/contract rows into actions that update the employee, deepen the grievance and enrollment UIs, and put remaining API-only leave actions onto the Leave page. Tie overtime requests to Attendance and Payroll.
3. **Four dashboards.** HR administrator, HR manager, team leader, and employee. Extend the new executive analytics with site/department/team/client filters, probation and contract-date alerts, and team-leader / employee personal views that match the admin cards.
4. **Workday sandbox design, still off.** A worker id on the employee, an idempotent read, the sync log, retry, and a list of local rows with no worker id. Production sync stays disabled. Supabase login and the roster stay until a cutover is written down.

The shared directory, roster, and operational writes are shared across computers that run this API against the same Supabase project. Local SQLite is for tests and fallback only.

## Where the data lives

| Item | Location |
| --- | --- |
| Local database | `backend/database/hr_system.db`. Writes, tests, and rows that are not in Supabase |
| Profile photos | `backend/uploads/photos` |
| Payroll import files | `backend/uploads/payroll-imports`. Kept with the import record. Cancelling an import marks it cancelled and does not delete the rows |
| Medical certificates | `backend/uploads/medical` |
| Door punches | Table `door_punches`, written by `POST /api/attendance/door` and `POST /api/attendance/door-log` |
| Notifications | Supabase `notifications` when remote; SQLite under `TESTING=1` |
| Identity links | SQLite table `employee_identity_links` for BP ID and optional Supabase directory id (legacy mapping) |
| Workday attempts | Table `workday_sync_logs`. Every current attempt is a failure |
| Backups | `backend/app/services/backup.py` and `backend/app/routes/backups.py`, registered at `/api/backups`. Local SQLite copies land under `backend/backups` unless `BACKUP_DIR` is set |
| Session signing key | `backend/instance/secret.key`, unless `SECRET_KEY` is set |
| Example environment file | `backend/.env.example` |
| Supabase Auth, roles, employees, team leaders, schedules, attendance, leave, payroll | Project `sazvbqyolopuvhxhvaom`, called only from Flask with the service role |
| Lines of business and payroll | Supabase `lines_of_business`, `payroll_periods`, `payroll_records` when remote. UUID IDs on API routes |
| Exclusive Super Admin | HR ID `100045072` only — Flask guards + `supabase/migrations/202611300002_exclusive_super_admin.sql` |
| Cutover / swap / enrollment / concurrency / HR expansion migrations | `supabase/migrations/202611300001_operational_cutover_align.sql`, `202611300002_exclusive_super_admin.sql`, `202612040001_schedule_swap_requests.sql`, `202612040002_schedule_swap_scope.sql`, `202612060001_schedule_marketplace.sql`, `202612060002_schedule_marketplace_department_scope.sql`, `202612060003_external_person_enrollment_documents.sql`, `202612060004_employee_hrid_format.sql`, `202612060005_concurrency_guards.sql`, `202612060006_concurrency_locks_jobs_version.sql`, `202612060007_external_person_delete_guard.sql`, `202612140001_hr_management_expansion.sql`, `202612140002_harden_rls_deny_clients.sql` (plus applied AI / help / dashboard migrations under `supabase/migrations/`) |
| Cutover docs | `docs/SUPABASE_OPERATIONAL_CUTOVER.md`, `docs/SUPABASE_CUTOVER_STATUS.md`, `docs/HR_EXPANSION_VERIFICATION.md` |
| Employee document downloads | Private Storage `employee-documents`; Flask `GET /api/hr/documents/<id>/download-url` (signed URL + audit) |
| Executive HR analytics | `backend/app/services/hr_analytics.py`; UI `/executive-hr`, `/hr-analytics` |
| AI assistant | `docs/PAYCARE_AI_PRODUCTION_VERIFICATION_V1.md`; UI `/ai-assistant`, `/ai-admin` |
| Payroll docs | `docs/PAYROLL_CALCULATION.md`, `docs/PAYROLL_AUDIT_REPORT_2026-12-02.md` |
| Schedule exchanges | Supabase `schedule_swap_requests` + `schedule_swap_matches`; Flask `schedule_swaps.py` / `schedule_marketplace.py`; UI on **Schedules**; `docs/SCHEDULE_MARKETPLACE.md` |
| Enrollment documents | Supabase external-person / checklist tables + Storage `external-person-documents`; Flask `enrollment_documents.py`; UI **Documents**; `docs/EXTERNAL_PERSON_ENROLLMENT.md` |
| Concurrency | RPCs + `row_version` / job / lock tables; Flask remote leave & payroll guards; `docs/CONCURRENCY_AUDIT_REPORT_2026-12-06.md` |
| Administrator, deployment, recovery, and operation notes | `docs/ADMINISTRATOR.md`, `docs/DEPLOYMENT.md`, `docs/RECOVERY.md`, `docs/OPERATION_MODE_CHECKLIST.md`, `docs/OPERATION_TESTING.md`, `docs/PRODUCTION_SECURITY_AUDIT.md`, and `docs/supabase-readiness/` |

Tables are created on first launch. Later launches add any missing columns and, when an older leave table is found, copy every existing leave request into the wider table. Nothing in that migration deletes employees, attendance, or payroll. Schema version 2 adds leave policy, transactions, adjustments, settlements, approval history, medical certificates, public holidays, holiday-work records, approval delegations, and Workday sync logs. Do not commit the database, the secret key, uploaded photos, medical files, or a `.env` file that contains a password.

Sessions last 8 hours of inactivity. The cookie is HTTP-only. Creating, changing, and deleting records require the CSRF token issued for that session. Failed sign-ins are limited to 8 attempts in 15 minutes for the same address and username. Unknown users and inactive users get the same invalid-credentials message. Unexpected errors are logged on the server and returned as a short message, without a stack trace.

Sensitive actions are written to the activity log: sign-in, employee changes, department changes, team-leader changes, schedules, schedule swaps, attendance, corrections, door imports, leave decisions, balance adjustments, settlements, holiday changes, people records, document download/access audits, payroll status changes including accountant approval and reopen, reconciliation imports, exception approvals, backups, user changes, and settings. Payroll and reconciliation log lines do not include salary amounts. When the account is linked to an employee, that person's profile photo is shown beside the username.

## Run the tests

From `backend`, with the virtual environment active:

```bash
pytest
```

The tests use a temporary database. They do not write to `backend/database/hr_system.db`, and they do not call the live Supabase project. Supabase sign-in and the roster are stubbed. The suite covers local sign-in and roles, an HR ID login that stores a role from Supabase and refuses the company user list, a wrong Supabase password that does not fall back to SQLite, a team leader blocked from payroll and the employee list, a local admin who still signs in when Supabase has no account, the 12-hour rest rule, a signed-in read of the roster, employees and departments, team leaders and their history, identity links and blank BP IDs, local overnight shifts, attendance hours, grace, absences, corrections, door punches, leave approval, the Egyptian annual-leave tiers, casual limits, holiday and rest-day exclusion, the six-day block, maternity, childbirth emergency leave, Hajj, half-day and hourly policy, approval and cancellation, a disabled Workday sync, registration approval, Egyptian payroll, payroll lines and KPI shares, accountant and reconciliation controls, notifications, the people-module routes, dashboard counts, CSV safety, photo checks, backup restore on a copy, and data that survives a second application start.

On 30 November 2026, `pytest -q` in `backend` reported 81 passed after the operational cutover work. The suite uses SQLite under `TESTING=1` and still does not open the live database or assert live Supabase row-level security. See `docs/supabase-readiness/10_TEST_RESULTS.md` and `docs/SUPABASE_CUTOVER_STATUS.md`.

On 5–6 December 2026, the focused payroll gate reported **28 passed** across `test_payroll_rules.py`, `test_payroll_lines.py`, `test_payroll_phase1.py`, `test_payroll_finance_pilot.py`, `test_payroll_production_readiness.py`, `test_egypt_statutory_pay.py`, and the payroll case in `test_phase2_controls.py`, plus **5 passed** in `test_reconciliation.py`. A local concurrency stress (20 parallel creates for different employees in one month, duplicate creates → 409, parallel submit/approve) also passed under `TESTING=1`. On 6 December 2026, `tests/test_concurrency_guards.py` reported **6 passed** (contested leave decide, stale payroll transition, duplicate insert races). Enrollment coverage lives in `tests/test_enrollment_documents.py`; marketplace coverage in `tests/test_schedule_marketplace.py` and `tests/test_schedule_swaps_named.py`. Prefer Python 3.12 for pytest if the machine’s Homebrew Python 3.13 `pyexpat` is broken.

On 14 December 2026, the HR expansion gate reported passes for `tests/test_hr_workflows.py`, `tests/test_hr_management_expansion.py`, and `tests/test_employee_document_security.py` (signed download authz / local Storage availability). AI-focused suites live under `tests/test_ai_*.py`; production AI harness notes are in `docs/PAYCARE_AI_PRODUCTION_VERIFICATION_V1.md`.

`tests/test_payroll_lines.py` stores each increase and deduction with its reason, reduces insurance when a day is unpaid, refuses a penalty above five days in the month, and pays a KPI amount in full at 100% and a smaller share when the score is lower. `tests/test_egypt_statutory_pay.py` and `tests/test_payroll_production_readiness.py` cover Art. 121 OT premiums, Art. 1 wage basis, night split, rest-day compensatory credits and lock gates, SI 30% exclusion, and preview↔store reconciliation. `tests/test_payroll_finance_pilot.py` covers pilot period lock, bank-transfer refusal, accountant review snapshot, and freeze after approve. `tests/test_egyptian_leave.py` covers an annual request before six months: the employee response hides the six-month sentence, the request is assigned to a Super Admin, approval without a reason is refused, and approval with a reason succeeds. `tests/test_phase4_notifications.py` covers the notification inbox. `tests/test_phase2_controls.py` covers identity links and payroll separation / reopen.

## Build the interface

For local use, `npm run dev` is the way to run the interface. To produce static files:

```bash
cd frontend
npm run build
```

The files are written to `frontend/dist`. For a coordinated backend-test + frontend build before production restart, use `./deploy/build_release.sh` from the repo root.

## Project layout

```text
backend/
  app/
    models/          users, employees, identity links, departments, team leaders, lines of business, schedules, attendance, corrections, door punches, leave, holidays, payroll, payroll lines, allowances, reconciliation, notifications, people / HR-suite records (recruitment, performance, training, documents, benefits, compensation, sites, headcount, equipment, cases, grievances, templates, overtime), activity
    routes/          one blueprint per module, all under /api. Includes payroll, schedules/swaps/marketplace, enrollment documents, HR suite workflows (hire, expenses, analytics, signed document URLs), AI, chat, lines of business, payslip lookup, allowances, reconciliation, notifications, jobs, backups, and attendance door routes
    services/        business rules plus remote_* writers (payroll, leave, attendance, HR suite, notifications, settings, users, corrections, door, excel), hr_analytics, employee_documents, egypt_payroll, pilot_payroll, supabase_schedules (roster list/edit/import + add/remove members), schedule_swaps, schedule_marketplace, enrollment_documents, ai/*, payroll_locks, background_jobs, supabase_repo / supabase_signed_url, Auth, backups, reconciliation
    utils/           validation, CSV, files, pagination
  database/          local hr_system.db for tests / fallback
  backups/           SQLite backup copies when created through the API
  scripts/           operation smoke, temporary-password reset, PayCare AI verification, sample seed, payslip stress
  tests/             pytest (TESTING=1 uses SQLite only), including payroll readiness / finance pilot / statutory / concurrency / enrollment / marketplace / HR expansion / document security / AI suites
  config.py
  init_admin.py
  run.py
  requirements.txt
frontend/
  src/
    components/      sidebar, top bar with notifications, forms, tables, dialogs
    context/         signed-in user, toasts, confirmation, page translate
    layouts/         the shell around every signed-in page
    pages/           one page per module, including ExecutiveHrOverview, DocumentsHub (enrollment), AiAssistant / AiAdmin, Workplace Chat, leave, the leave calendar, Applications, expanded people modules (grievances, sites, workforce, equipment, cases, schedule templates), the Supabase roster with add/remove membership + named + marketplace exchanges, lines of business, payroll and the agent payslip, allowances, reconciliation, the discrepancy center, Notifications, Help, Email outbox, and the temporary-password gate
    services/        API client, AI client, formatting, and the payslip PDF
    styles/          the navy, white, and cyan theme
deploy/
  build_release.sh   coordinated pytest subset + frontend production build
  nginx-hr.conf.example
supabase/
  migrations/        cutover, exclusive Super Admin, schedule swaps + marketplace, enrollment documents, HRID format, concurrency guards / locks / jobs / row_version, help/theme/email, AI tables, HR management expansion, RLS deny-client harden
docs/                administrator, deployment, recovery, cutover, HR expansion verification, payroll calculation / audit, schedule marketplace, enrollment, concurrency audit, PayCare AI verification, operation mode, security audit, and supabase-readiness notes
README.md
```

## Super Admin bulk temporary-password reset

A protected Supabase Edge Function is documented in [docs/ADMIN_BULK_PASSWORD_RESET.md](docs/ADMIN_BULK_PASSWORD_RESET.md). It validates the exclusive Super Admin, preflights existing provisioned accounts and their database roles, updates passwords through Supabase Auth Admin, and sets the profile password-change flag. No temporary credentials belong in Git. The full Flask forced-password-change gate still needs integration from the complete application source before this workflow is considered production-complete.
