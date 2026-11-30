# HR Management System

A local HR system for employees, departments, team leaders, lines of business, weekly schedules, attendance, Egyptian leave, people operations, payroll, payslips, reconciliation, and reports. The React interface talks to a Flask API. When Supabase is configured, the shared directory, team leaders, dashboard counts, manager desk, and the lists for attendance and leave are read from the Supabase project `sazvbqyolopuvhxhvaom`. Super Admin and HR Admin employee creation and editing now write directly to Supabase; phone numbers and profile photographs are required for new employee records. Team leader contact details and photographs are also saved in Supabase. Profile images are uploaded by the Flask server to the private `employee-photos` Storage bucket, and only the object path is stored in the database. Checking in, submitting leave, the people pages, users, settings, departments, and every payroll, allowance, and reconciliation record still write to SQLite at `backend/database/hr_system.db`. The Supabase `payroll_records` table is not the payroll screen and is left unchanged.

Staff sign in through Supabase Auth. An agent signs in with an HR ID. A team leader signs in with their full name. A new account receives a random temporary password, and the first sign-in stops until that person chooses a different password. The temporary password is not derived from the person's name. The browser never sees the internal Auth email. A local username still signs in against SQLite when that identifier has no Supabase account. A known Supabase account with the wrong password stays rejected and does not fall through to the local password. The role comes from `user_roles`. Flask keeps a local user row for the session cookie and stores a random hash there. That hash is not the password the person typed, and sign-in does not copy the employee into SQLite.

The **Schedules** page reads `weekly_schedules_12h` and saves edits to `weekly_schedules`. Each agent already has seven rows, Saturday through Friday, one shift type for the week, and one day off. The two shift labels are `02:00 PM–11:00 PM` and `08:00 PM–05:00 AM`. Saving a week is refused when the same agent would have less than 12 hours between shifts, including the gap from Friday night into Saturday. A Super Admin or HR Admin sees every agent. A team leader sees the people on their team. An employee sees their own row. Check-in, lateness, absences, and overtime still use the local SQLite schedule, or the **Late after** time in Settings when that person has no local week saved. The shared attendance list reads `attendance_records`. That table is empty until punches are stored there, so the shared Attendance page does not show the older SQLite punches.

Employees can submit a registration from the sign-in page. It stays pending and has no access until a Super Admin approves it as an employee account. Nobody can register themselves as an administrator. The first Super Admin is still created with a setup command, and every local password is hashed before it is stored.

This copy can be shown to an authorised VXI HR or HRIS team as a local evaluation of an Egypt operations companion that would sit beside Workday. VXI has not approved it, and Workday is not connected. The direction, the gaps, and the order of later work are in [Evaluation direction for VXI Egypt](#evaluation-direction-for-vxi-egypt). No VXI screen, site, client, probation date, or contract-renewal date was added for that review.

## What is already built

- Sign-in with a session cookie, hashed local passwords, CSRF checks, and an 8-hour inactivity timeout.
- Supabase Auth for provisioned Super Admin, HR Admin, team leader, and employee accounts. Flask resolves the HR ID or team-leader name with the service role, then Supabase checks the password. The role comes from `user_roles`, and the API enforces it. Hiding a sidebar link is not the permission check.
- A show-password control on sign-in, registration, and **My profile**. It toggles the field between hidden and visible on this browser only.
- Employee self-registration that stays pending until a Super Admin approves it and, when a record exists, links it to that employee. The approved role is always Employee.
- Four roles, enforced on the server: Super Admin, HR Admin, Team Leader, and Employee.
- A shared employee directory and team-leader list read from Supabase. People who exist only in the local SQLite file are not added to that directory and do not appear on these screens.
- A dashboard whose headcount and team-leader counts come from Supabase. Today's attendance, lateness, absences, overtime, and the payroll card stay at zero on that shared dashboard, including when SQLite already has payroll rows. Open **Payroll** for those figures. The personal dashboard is used for a team leader and an employee. A team leader who has no employee row in Supabase sees an unlinked personal page and still opens Manager for their team.
- Departments, with a manager, member counts, and assignment.
- Team leaders, kept separate from departments. Every employee must have an active team leader, and every change stores a reason and a history.
- Employees, with Supabase-generated IDs, required phone numbers and profile photos on creation, private photo storage, search, filters, CSV export, and Excel import.
- A Saturday–Friday roster on **Schedules**, loaded from Supabase, with agent and HR ID search, a shift filter, an agent count, an entry count, inline edit for administrators, a 12-hour rest check, and an Excel download. The download and the table use the same role limit as the page.
- The older local schedule store, still used when attendance compares punches with a shift. Overnight shifts such as 3:00 PM to 12:00 AM remain valid in that store.
- Attendance compared with that schedule: check in, check out, late and early grace, missing punches, absences, overtime, Excel import, and correction requests.
- Leave under this project's reading of Egyptian Labour Law No. 14 of 2025: annual entitlement, balances, casual leave, sick leave, maternity, childbirth emergency leave, examination leave, Hajj or Jerusalem leave, public holidays, unpaid leave, and company half-day and hourly permissions. A medical certificate can be stored through the API. The Leave page does not yet upload it.
- A month and week leave calendar. The Leave page can submit a request, approve it, reject it, and let the employee cancel a pending one. Multi-step approval, balance adjustments, Article 125 settlements, delegations, medical-file upload, and holiday-work records are API actions and do not yet have their own controls. Statutory balances are not deleted automatically.
- A profile photo on My profile, in the top bar while the person is signed in, and beside that person's name on activity, leave, letters, expenses, and other records. Employee and team-leader photo paths point to private Supabase Storage objects and are served through authenticated Flask routes.
- Recruitment, onboarding, offboarding, performance, training, documents, benefits, expenses, self-service letters, a manager desk, disciplinary cases, and lifecycle changes.
- Monthly payroll using Egyptian social insurance, the martyr contribution, and salary tax. Nothing is sent to a bank. Each row moves Draft, Submitted, Approved, Locked, then Paid. Approved, locked, and paid rows cannot be edited or deleted. Marking a row paid is a separate action. Nothing is marked paid automatically.
- Lines of business. A Super Admin adds, renames, and removes them. Each line stores a KPI percentage from 0 to 100 and the money paid when that score is 100%. A lower score pays a smaller share of that amount. An administrator can attach one line of business to an employee and to a payroll row.
- Itemized payroll. Each increase and each deduction is stored with its own reason. Absence, unpaid leave, half days, lateness, and early leave reduce the wage before insurance and tax. A penalty cannot exceed five days of basic wage in the month. The form can turn off old-age insurance, the end-of-service reward, sickness insurance, the martyr contribution, or salary tax for that row.
- A payslip on every payroll row. Super Admin and HR Admin open it from **Payroll**, can print it, and can download a PDF when the row is paid. An employee or a team leader opens **Payslip**, chooses the month, and enters their own BP ID. The sheet shows the KPI percentage, the amount at 100%, and the amount actually paid.
- Allowance types with a name, amount, and taxable and insurable flags. A payroll row stores a copy of the allowances used that month, so a later change to the allowance type does not rewrite an older payroll.
- Payroll adjustments. The person who creates an adjustment cannot approve it.
- Payroll reconciliation from a CSV or Excel file. The file can be a Workday export or a file from another provider. Columns can be mapped. The import is validated, compared with the internal calculation, and reviewed in the discrepancy center. Imported amounts and locked payroll figures are not overwritten. There is no live Workday API.
- User accounts that a Super Admin creates and links to employees.
- Reports for employees, attendance, leave, payroll, departments, and team leaders, each with CSV export.
- Company settings for the name, currency, and attendance rules.
- An activity log for sensitive changes.
- Automated backend tests that use a temporary database.

## Technology

| Part | Choice |
| --- | --- |
| Interface | React 18 and Vite |
| Styling | Bootstrap 5 and custom CSS |
| API | Python Flask |
| Database | Supabase for the shared directory, roster, and list reads. SQLite through SQLAlchemy for local writes and for the automated tests |
| Passwords | Werkzeug hashes |
| Spreadsheets | openpyxl |

The database file, upload folder, and session secret stay on this computer. Supabase holds Auth accounts, `login_accounts`, `profiles`, `roles`, `user_roles`, `employees`, `team_leaders`, `departments`, `weekly_schedules`, `attendance_records`, `leave_requests`, `leave_types`, and `payroll_records`. Flask calls Supabase with `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and `SUPABASE_SERVICE_ROLE_KEY` from `backend/.env`. Those keys stay on the server. They are never placed in a `VITE_` variable, and the service-role key is never sent to the browser. A request that sends only the anon key is rejected. `DATABASE_URL` is reserved in `.env.example` and is not the connection the API uses. SQLAlchemy still opens the local SQLite file for the writes listed above and for tests. The app does not use Firebase or a payment gateway.

`docs/ADMINISTRATOR.md`, `docs/DEPLOYMENT.md`, and `docs/RECOVERY.md` cover accounts, a Gunicorn layout, and restoring a SQLite backup. The Settings screen in this build saves company rules only. Backup files and the restore steps live in those guides and in `backend/app/services/backup.py`.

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

You can copy `backend/.env.example` to `backend/.env` if you want to set `SECRET_KEY`, `FLASK_DEBUG`, `PORT`, the first admin values, or the Supabase keys. Leave the password fields and the Supabase keys empty in any file you might share. Sign-in, the shared directory, and the Schedules page need `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and `SUPABASE_SERVICE_ROLE_KEY` in that file. Without them, a local username can still sign in, the screens read SQLite, and **Schedules** reports that Supabase is not configured.

## Step 2. Create the Super Admin

Stay in `backend` with the virtual environment active.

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

Use a password you choose. The command stores only the hash. If you lose the only Super Admin, reset it from this machine:

```bash
ADMIN_USERNAME=admin ADMIN_PASSWORD='another-password-1' python init_admin.py --reset
```

`--reset` updates the existing Super Admin password. It does not create a second one, and it does not print the password back.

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

The API listens on http://127.0.0.1:5001. Port 5000 is avoided because macOS often reserves it for AirPlay.

Terminal 2, from `frontend`:

```bash
npm run dev
```

Open http://127.0.0.1:5173. Vite proxies `/api` to Flask, so the session cookie stays on the same address. Keep both terminals open while you use the system.

## Step 5. Sign in

1. Open http://127.0.0.1:5173.
2. Enter the Super Admin username and password from Step 2.
3. Click **Sign in**.

You land on the dashboard. A Super Admin sidebar shows Dashboard, then **Payroll** and **Lines of business**. After those it shows Employees, Departments, Team Leaders, Attendance, Schedules, Leave, and Leave calendar. Under **People** it shows Recruitment, Onboarding, Offboarding, Performance, Training, Documents, Benefits, Expenses, Self-service, Manager, Disciplinary, and Lifecycle. Under **Administration** it shows Allowances, Reconciliation, Discrepancy center, Reports, Users, Applications, and Settings. An employee or a team leader sees the same payroll link labeled **Payslip**. The top bar has employee search, the signed-in person's profile photo when one is saved, and the account menu, which contains **My profile** and **Sign out**. The password field has an eye button labeled **Show password** and **Hide password**.

An agent can also sign in on the same form:

1. Enter the HR ID in **HR ID**.
2. Enter the temporary password you were given. The first successful sign-in asks for a new password before any other page opens.
3. Click **Sign in**.

A team leader enters their full name in the same HR ID field and uses the temporary password issued for that account. After a successful Supabase sign-in, Flask creates or updates the local session user and copies the role from `user_roles`. If the password is still temporary, the session can change that password and sign out, and every other request is refused until the password changes. It does not create a second Auth account, and it does not insert an employee. Changing that password from **My profile** updates Supabase Auth. The local hash is replaced with a random value, so the next sign-in still uses the Supabase password. The same four roles can sign in from another computer when that computer runs this API against the same Supabase project.

If no Super Admin exists yet, the login page tells you to run `python init_admin.py`. An employee can open **Register** from the sign-in page, but that request cannot choose a role and cannot sign in until a Super Admin approves it.

## Step 5a. Register as an employee

1. On the sign-in page, click **Register**.
2. Enter full name, email, phone, and a password. Employee ID is optional. Use it when an employee record such as `EMP-0001` already exists.
3. Click **Submit registration**.
4. The application is stored as Pending. The password is hashed. No account is created yet, so sign-in says the registration is waiting for review.
5. Sign in as Super Admin and open **Applications**.
6. Click **Approve as employee**. Link the account to the matching employee record when one exists, or leave it unlinked and connect it later from **Users**.
7. To refuse the application, click **Reject** and enter a reason of at least 3 characters.
8. The approved person signs in with the email and password they submitted. The role is Employee. A Super Admin can later change that role from **Users**.

An HR Admin cannot review applications. Sending a role such as Super Admin with the registration is rejected.

Change the password later from **My profile**: enter the current password, enter the new one, and save.

## Roles

| Role | What that person can open |
| --- | --- |
| Super Admin | Everything, including lines of business, users, applications, settings, leave policy, early leave decisions, and creating team leaders |
| HR Admin | Employees, departments, team-leader assignment, schedules, attendance, ordinary leave decisions, the people pages, the payroll desk, allowances, reconciliation, the discrepancy center, and reports |
| Team Leader | Own dashboard, own profile when an employee row is linked, own payslip, Employees limited to that leader's team with salary and home address hidden, the team's weekly roster, the team's attendance and leave lists, the leave calendar, expenses, self-service, and the manager desk |
| Employee | Own dashboard, own profile, own payslip, own attendance, own weekly schedule, own leave, the leave calendar, expenses, and self-service |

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
- Phone, address, gender, date of birth, and nationality
- Department
- Team leader, which is required
- Reason for this team leader, which is required and stored in the history
- Line of business, which is optional. The form shows that line's KPI percentage and the money paid at 100%
- Job title
- Employment type: Full time, Part time, Contract, or Intern
- Joining date
- Salary
- Status: Active or Inactive
- Emergency contact name, phone, and relationship
- Profile photo, optional

Click **Save employee**. The system assigns the next ID, such as `EMP-0001`. Duplicate emails are rejected. Photos must be JPEG, PNG, or WebP and no larger than 2 MB. A photo can be viewed by an administrator or by that employee. The round picture is shown on the employee list, the employee record, **My profile**, and the top bar of a signed-in account that is linked to that employee. The same picture is the identifier next to that person's name on activity, leave, the leave calendar, HR letters, expenses, and the other people records.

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

This import writes to the local SQLite file. The shared employee directory still reads Supabase, and this import does not insert or update those Supabase rows. The result on **Employees** shows how many rows were detected, created, and updated, plus duplicate HRIDs, skipped rows, invalid rows, and the reason for each one. If nothing is imported, the message is that reason.

## Step 10. Create a login for that employee

Open **Users**. This page is Super Admin only.

1. Click **Create account**.
2. Enter a username and an email. Both are stored in lowercase.
3. Enter a temporary password, or click **Generate**.
4. Choose the role: Employee, Team Leader, HR Admin, or Super Admin. Employee accounts must be linked to an employee, and each employee can have only one account. A Team Leader created here is a local account. The Supabase team-leader sign-in is separate and uses the full name.
5. Choose the linked employee.
6. Leave **Account is active** checked.
7. Click **Save**.

**Edit** can change the role, the link, and whether the account is active. You cannot deactivate your own account, and you cannot demote or deactivate the last Super Admin. **Reset password** sets a new password without showing the old one. Give the temporary password to the person and ask them to change it from **My profile**.

## Step 11. Read and edit the weekly roster

Open **Schedules**. The page loads the saved Supabase roster. It does not ask you to type the 33 agents again.

The two cards show how many agents are in the roster the signed-in person is allowed to see, and how many schedule entries came back. An administrator sees 33 agents and 231 entries, seven days each. A team leader or employee sees a smaller count. The table columns are HR ID, employee name, then Saturday through Friday. A working day shows a label such as `02:00 PM–11:00 PM` or `08:00 PM–05:00 AM`. A rest day shows **Day off**.

Anyone who can open the page can search and filter the rows they are allowed to see, and can click **Export to Excel**. The workbook `weekly-schedules.xlsx` has HR ID, employee, and one column per day. The export contains the same people as the table: every agent for an administrator, the team for a team leader, and one row for an employee.

A Super Admin or HR Admin can click **Edit** on a row. The form lists Saturday through Friday. For each day, tick **Day off** or enter a start and an end in 24-hour time. **Save schedule** writes those seven rows back to `weekly_schedules`. The save is refused unless all seven existing days are included, the times are `HH:MM`, and the agent still has at least 12 hours between one shift and the next. The activity log records the agent name and HR ID. The **Edit** button is hidden for a Team Leader or Employee, and the save route rejects them.

Attendance on the **Attendance** page still measures late minutes, early departure, absences, and overtime from the local SQLite week. When that local week is missing, it uses **Late after** in Settings. Editing a row on **Schedules** changes the Supabase roster. It does not by itself change those attendance calculations.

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

BP ID on an employee is the external badge reference, filled from an Excel column named `BP ID`, `BPID`, or `BP`. The employee form has no BP ID field, and creating an employee through the API ignores `external_ref`. The employee page shows the value when Excel stored one. `backend/app/services/door_cards.py` can read a come-and-go door log into `door_punches`, and the tests expect `POST /api/attendance/door`. That route is not registered, and Attendance has no door-log button.

## Step 13. Profile photo

On **My profile**, a linked employee sees the saved photo beside the name. Choose a JPEG, PNG, or WebP file of 2 MB or smaller, then click **Save contact details**. The new picture replaces the old file. The top bar loads it from the signed-in user and, when that copy is missing, from the linked employee. The image address includes the update time, so the new file replaces a cached one. It stays in the top bar for the rest of the session and comes back after sign-out and sign-in.

The file is stored under `backend/uploads/photos` with a random name. The browser loads it through `/api/uploads/photos/…` only while the session belongs to an administrator or to that employee. Another employee receives an access error.

Medical certificates are a different file. They live under `backend/uploads/medical` and are opened only by HR Admin and Super Admin.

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

These pages sit under **People** in the sidebar. Each list has **Add**, **Edit**, and, for an administrator, **Delete**. The employee photo is shown next to the employee name. Records are stored in SQLite and written to the activity log.

### Recruitment, onboarding, and offboarding

**Recruitment** holds vacancies, candidates, and interviews. A vacancy has a title, department, number of openings, Open or Closed, and a description. A candidate belongs to a vacancy and moves through Applied, Screening, Interview, Offer, Hired, or Rejected. An interview has a date and time, an interviewer, and an outcome of Scheduled, Completed, No show, Passed, or Failed.

**Onboarding** starts an induction case for an employee, with a start date and In progress or Completed. Tasks belong to a case and can be marked done.

**Offboarding** opens a resignation or termination. It stores the last day, Open, Clearance, or Closed, clearance notes, and whether assets were returned.

### Performance, training, documents, and benefits

**Performance** stores appraisals with a period, a rating from 1 to 5, Draft or Completed, and a summary. Objectives store a title, a target, a progress percentage, and Open, Met, or Missed.

**Training** stores courses with a provider and hours, then enrollments of Enrolled, Completed, or Cancelled.

**Documents** is a register, not the medical-certificate store. Each row has Contract, ID, Certificate, or Other, a title, an optional reference, and an optional expiry date.

**Benefits** stores plans, Medical or Other, and enrollments with a start date of Active or Ended.

### Expenses, letters, and the manager desk

**Expenses** is open to every role. An employee submits the date, category, amount, and description for their own claim. The status starts as Submitted. An administrator sees every claim, chooses the employee, and can set Approved, Rejected, or Paid. An employee can edit only their own open claim. Only an administrator can delete a claim.

**Self-service** shows the linked employee's photo, name, HR ID, job title, and email, with links to **My profile**, **Leave**, and **Expenses**. The person can request an employment, salary, experience, or other HR letter and enter the purpose. An administrator marks it Requested, Issued, or Declined. This page does not send email.

**Manager** is for Super Admin, HR Admin, and Team Leader. A team leader is matched by username to the team-leader name and sees that team's active employees, pending leave, and submitted expenses. Administrators see a wider list. The photo appears beside each pending name.

### Disciplinary cases and lifecycle

**Disciplinary** opens a warning or an investigation, with the opened date, a summary, Open or Closed, and an outcome.

**Lifecycle** records a transfer, promotion, salary change, or job change. Each row has an effective date, the previous value, the new value, Planned or Applied, and notes. Saving a row here does not by itself change the employee form or a payroll record.

## Step 16. Run payroll

Open **Payroll**. Only Super Admin and HR Admin can open the payroll desk. An employee or a team leader opens **Payslip** instead, described below. Nothing is sent to a bank.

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
6. Add each increase. Choose the type, enter the amount and a reason, and note days or hours when you want them on the payslip. **Taxed** and **Insured** start on. Turn one off when that amount should stay out of salary tax or the insurable wage. Types cover allowances, overtime and shift pay, bonuses and commissions, and adjustments such as a raise or leave encashment.
7. Add each deduction. Attendance types ask for a quantity and a reason. The amount is calculated from the basic salary. Other types ask for an amount and a reason.
8. Read the payslip preview. It updates as you type.
9. Choose Pending or Paid. Paid can include a payment date.
10. Click **Save**.

The server calculates the amounts. A net salary sent by the browser is ignored. Saving again replaces the increase and deduction lines for that month.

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

Each new row starts as Draft. The buttons then move it one step at a time:

1. **Submit**
2. **Approve**
3. **Lock**
4. **Mark paid**

Lock and Mark paid do not run by themselves. Employer cost is stored on the row as basic salary plus allowances plus the employer insurance share. Activity text for these steps names the new status and does not include the salary amounts.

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

## Step 17. Read the dashboard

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

Reviewed on 26 November 2026 from the running React, Flask, and SQLite application. This section is the architecture review, the gap list, and the roadmap. It does not add a module. It is a proposal for a controlled pilot with an authorised VXI HR or HRIS team. It is not a VXI product, not a Workday connection, and not an approval.

Workday stays the system VXI already runs. This application keeps operational work that HR does beside it. Nothing in this section is switched on against a VXI tenant. Demo people, when they are added later, must be fictional. Do not load real VXI employee records.

### How it is built

The browser uses React 18 and Vite. Flask serves the API on port 5001. SQLite is `backend/database/hr_system.db` and still receives local writes. Sign-in for provisioned accounts uses Supabase Auth, including the existing Super Admin and HR Admin. A local username still signs in against SQLite when Supabase has no matching account. With the keys set, the directory, team leaders, dashboard, manager desk, and the attendance and leave lists read Supabase. Payroll, allowances, and reconciliation stay in SQLite. Attendance math for a new punch still uses the local schedule, or **Late after** in Settings when that person has no local week.

Sessions last 8 hours, the cookie is HTTP-only, and changing data requires the CSRF token. Passwords are hashed. Profile photos and medical certificates are ordinary files on disk. The activity log records sensitive changes. Roles are Super Admin, HR Admin, Team Leader, and Employee, checked on the server.

Several people can open the same Supabase directory and roster from different computers, as long as each computer runs this API with the same Supabase keys. SQLite is still the store for edits, punches, leave submissions, users, and settings, so those changes stay on the computer that made them. A full move of those writes onto the existing Supabase tables is not done. Those tables were not dropped, recreated, or filled with a second copy of the local employees.

`backend/app/routes/backups.py` and `backend/app/services/backup.py` can list and create a SQLite copy. The blueprint is not registered, so `/api/backups` returns 404 and Settings has no backup button. Restore steps remain in `docs/RECOVERY.md`. There is no retention schedule.

### Source of truth today, and the proposal

Supabase is the source for passwords, roles, the employee directory, team leaders, and the weekly roster. The attendance and leave lists also read Supabase. SQLite remains the source for new punches, leave submissions, balances, departments, users, settings, the people-module lists, lines of business, payroll calculations, payroll lines, allowance types, payroll approval, and reconciliation. Supabase `payroll_records` is not written by these screens. Workday is not connected by an API. A payroll file can be imported and compared, and that import does not update Workday or a locked payroll row. Local employee rows that are not already in Supabase stay in SQLite and are not shown in the shared directory.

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
| Employee directory | The Supabase roster, with search. Excel import and team-leader history still write to SQLite |
| Attendance | Check-in, check-out, missed punches, absences, grace, Excel import, and correction approval |
| Access and audit | Four roles on the API, HTTP-only sessions, CSRF, and the activity log |
| Workday left off | A sync attempt writes a failure log and calls no address |

### What is only partly there

| Area | What exists | What the pilot still needs |
| --- | --- | --- |
| Leave operations | Balances, holidays, calendar, cancel, and HR approval. Half-day and hourly flags are company settings | Day counts are a project reading of the law. They need an HR-editable policy that is labelled as not approved by VXI. Several leave actions are API-only, listed in Step 14 |
| People registers | Onboarding, offboarding, training, benefits, documents, letters, discipline, and lifecycle lists | Lists do not confirm probation, renew a contract, or issue a letter file |
| Organisation | Department plus a team leader. A manager match is the username equal to that leader's name | Site and client/program. Keep department and team leader |
| Documents and letters | A register of title, category, reference, and expiry. Letters store Requested, Issued, or Declined. No email is sent | A personnel-file upload with the same restriction already used for medical certificates, and a draft letter that can be marked issued |
| Social insurance | Payroll estimates the 11% employee share, split into 9%, 1%, and 1%, and the 18.75% employer share. A row can turn a share, the martyr contribution, or salary tax off. Reconciliation can show where a file disagrees | An insurance number and status on the employee. This app does not file with an authority |
| Payroll review | Draft through Paid, itemized increases and deductions, a KPI percentage with the money paid at 100%, allowance snapshots, adjustments that the creator cannot approve, a printed payslip, a PDF when the row is paid, file import with a column-mapping screen, comparison, and a discrepancy review that leaves the source amounts unchanged | A dashboard of monthly variance |
| Dashboards | One operations dashboard and a personal page: today's attendance, a 7-day trend, headcount, department, and team leader | Leave use, attrition, probation, and contract dates, filtered by site, department, team, and client |
| Shifts | Supabase holds the roster, and each role sees only the rows it is allowed to open. SQLite still drives late, absence, and overtime math | One schedule rule for attendance, and punches stored in `attendance_records` |
| Security depth | Hashed passwords, role checks, medical files limited to HR | Retention, a registered backup route, and finer access on personnel files. Files are not encrypted at rest |
| Overtime | Hours are calculated from the shift and shown on Attendance, the dashboard, and reports | A request and an approval. The number alone is not an approval workflow |

### What is missing

- Probation end, confirmation, contract end, and a reminder list.
- A grievance path. Disciplinary cases are a warning or an investigation, Open or Closed.
- A live Workday read of worker, organisation, job, manager, and status. The current sync log is a failure row only. File import on **Reconciliation** compares a spreadsheet. It is not that API.
- Attrition, leave-utilisation, and renewal reports. Reports today are employees, attendance, leave requests, payroll, departments, and team leaders.
- Arabic. The interface is English. Attendance Excel import already accepts Arabic marks such as حاضر and غياب.
- VXI branding. The sidebar mark is "HR" and the theme is navy, white, and cyan. Branding waits until VXI allows it.
- A fictional VXI Egypt dataset. The shared directory is the Supabase roster already stored for this project. The local SQLite file also has rows that are not in that roster.

Legal leave rules stay configurable only for the four company checkboxes and the policy API fields. The 15, 21, 30, and 45 day amounts are code in `backend/app/services/leave_law.py`. They are not confirmed VXI policy.

### Roadmap

The stack stays React, Flask, session sign-in, and Supabase until a written cutover says otherwise. Each phase is meant to be shown on fictional data.

1. **Policy and organisation.** Put leave day-counts, carry-forward, and half-day rules in an HR-editable policy with a visible label that VXI has not approved them. Add site, client/program, probation end, and contract end on the employee. Show an alert list inside the app. Do not email a real workforce.
2. **Workflows HR can click through.** Probation confirmation, contract renewal, a grievance path separate from discipline, personnel-file upload, and a draft letter marked issued. Put the API-only leave actions that HR needs onto the Leave page. Overtime becomes a request with approval.
3. **Four dashboards.** HR administrator, HR manager, team leader, and employee. Headcount, absence, attrition from inactive or offboarding dates, leave use, attendance trend, and upcoming probation and contract dates. Filters: site, department, team, and client.
4. **Workday sandbox design, still off.** A worker id on the employee, an idempotent read, the sync log, retry, and a list of local rows with no worker id. Production sync stays disabled. Supabase login and the roster stay until a cutover is written down.

The shared directory and roster can be shown from more than one computer. PostgreSQL is not a separate step for that read path. Writes that still use SQLite are not shared.

## Where the data lives

| Item | Location |
| --- | --- |
| Local database | `backend/database/hr_system.db`. Writes, tests, and rows that are not in Supabase |
| Profile photos | `backend/uploads/photos` |
| Payroll import files | `backend/uploads/payroll-imports`. Kept with the import record. Cancelling an import marks it cancelled and does not delete the rows |
| Medical certificates | `backend/uploads/medical` |
| Door punches | Table `door_punches`, written only if a door route is registered later |
| Workday attempts | Table `workday_sync_logs`. Every current attempt is a failure |
| Backup code | `backend/app/services/backup.py` and `backend/app/routes/backups.py`. The route is not registered |
| Session signing key | `backend/instance/secret.key`, unless `SECRET_KEY` is set |
| Example environment file | `backend/.env.example` |
| Supabase Auth, roles, employees, team leaders, schedules, and the attendance and leave lists | Project `sazvbqyolopuvhxhvaom`, called only from Flask |
| Lines of business, payroll lines, and the KPI percentage and amount | SQLite tables `lines_of_business` and `payroll_lines`, plus columns on `employees` and `payroll`. Removing a line of business clears it from the employees who used it |
| Payroll, allowances, adjustments, imports, comparisons, discrepancies, and exception approvals | SQLite tables created on launch. No production Supabase migration was applied for these |
| Administrator, deployment, and recovery notes | `docs/ADMINISTRATOR.md`, `docs/DEPLOYMENT.md`, `docs/RECOVERY.md` |

Tables are created on first launch. Later launches add any missing columns and, when an older leave table is found, copy every existing leave request into the wider table. Nothing in that migration deletes employees, attendance, or payroll. Schema version 2 adds leave policy, transactions, adjustments, settlements, approval history, medical certificates, public holidays, holiday-work records, approval delegations, and Workday sync logs. Do not commit the database, the secret key, uploaded photos, medical files, or a `.env` file that contains a password.

Sessions last 8 hours of inactivity. The cookie is HTTP-only. Creating, changing, and deleting records require the CSRF token issued for that session. Failed sign-ins are limited to 8 attempts in 15 minutes for the same address and username. Unknown users and inactive users get the same invalid-credentials message. Unexpected errors are logged on the server and returned as a short message, without a stack trace.

Sensitive actions are written to the activity log: sign-in, employee changes, department changes, team-leader changes, schedules, attendance, corrections, leave decisions, balance adjustments, settlements, holiday changes, people records, payroll status changes, reconciliation imports, exception approvals, user changes, and settings. Payroll and reconciliation log lines do not include salary amounts. When the account is linked to an employee, that person's profile photo is shown beside the username.

## Run the tests

From `backend`, with the virtual environment active:

```bash
pytest
```

The tests use a temporary database. They do not write to `backend/database/hr_system.db`, and they do not call the live Supabase project. Supabase sign-in and the roster are stubbed. The suite covers local sign-in and roles, an HR ID login that stores a role from Supabase and refuses the company user list, a wrong Supabase password that does not fall back to SQLite, a team leader blocked from payroll and the employee list, a local admin who still signs in when Supabase has no account, the 12-hour rest rule, a signed-in read of the roster, employees and departments, team leaders and their history, local overnight shifts, attendance hours, grace, absences, corrections, leave approval, the Egyptian annual-leave tiers, casual limits, holiday and rest-day exclusion, the six-day block, maternity, childbirth emergency leave, Hajj, half-day and hourly policy, approval and cancellation, a disabled Workday sync, registration approval, Egyptian payroll, the people-module routes, dashboard counts, CSV safety, photo checks, and data that survives a second application start.

On 26 November 2026, `pytest` in `backend` reported 37 passed and 8 failed. The failures match gaps already described above:

- The door-card test sends `external_ref` on employee create and then calls `POST /api/attendance/door`. Create ignores that field, and the door route is not registered.
- Production configuration does not raise when `SECRET_KEY` is short. The test expects a `RuntimeError`.
- Backup create and backup failure both receive 404 because the backup blueprint is not registered.
- `/api/health` returns `status: up` and does not include a `database` key.
- The frozen production-database test expects an older snapshot. The live file has since gained employees, attendance, schedules, team leaders, and history. The test only reads the file.
The payroll-phase failure in that 26 November run is out of date. Allowance types, the payroll lifecycle, and reconciliation are now registered. On 27 November 2026, `pytest -q tests/test_reconciliation.py tests/test_payroll_phase1.py` reported 7 passed. Those tests cover allowance snapshots, the draft-to-paid steps, a creator who cannot approve their own adjustment, activity text without salary amounts, a CSV match, a net-pay difference, a duplicate file, missing columns, duplicate employee IDs, an invalid number, an Excel import, an employee refused on the template, and a critical discrepancy that blocks lock until a different user records an exception. The full `pytest` suite was not re-run that day, so the other 26 November failures are unchanged.

`tests/test_payroll_lines.py` covers the later payroll sheet. It stores each increase and deduction with its reason, reduces insurance when a day is unpaid, refuses a penalty above five days in the month, and pays a KPI amount in full at 100% and a smaller share when the score is lower. `tests/test_egyptian_leave.py` covers an annual request before six months: the employee response hides the six-month sentence, the request is assigned to a Super Admin, approval without a reason is refused, and approval with a reason succeeds.

## Build the interface

For local use, `npm run dev` is the way to run the interface. To produce static files:

```bash
cd frontend
npm run build
```

The files are written to `frontend/dist`.

## Project layout

```text
backend/
  app/
    models/          users, employees, departments, team leaders, lines of business, schedules, attendance, corrections, door punches, leave, holidays, payroll, payroll lines, allowances, reconciliation, people records, activity
    routes/          one blueprint per module, all under /api. Payroll routes include lines of business, the payslip lookup, allowances, and reconciliation. Backup routes exist and are not registered
    services/        the rules, Excel import, shifts, Egyptian leave, Egyptian payroll, itemized payroll lines, reconciliation, door logs, Supabase Auth, the shared Supabase reads, the weekly roster, and the disabled Workday log
    utils/           validation, CSV, files, pagination
  database/          hr_system.db is created here
  tests/             pytest
  config.py
  init_admin.py
  run.py
  requirements.txt
frontend/
  src/
    components/      sidebar, top bar, forms, tables, dialogs
    context/         signed-in user, toasts, confirmation
    layouts/         the shell around every signed-in page
    pages/           one page per module, including leave, the leave calendar, Applications, the people pages, the Supabase roster, lines of business, payroll and the agent payslip, allowances, reconciliation, and the discrepancy center
    services/        API client, formatting, and the payslip PDF
    styles/          the navy, white, and cyan theme
docs/                administrator, deployment, and recovery notes
README.md
```
