# Supabase employee and team-leader profile persistence

The live Supabase project `sazvbqyolopuvhxhvaom` has already been configured for this workflow. The migration in `supabase/migrations/` records the database changes for source control.

## New employee

- Super Admin and HR Admin create/edit employee records against Supabase, not SQLite.
- Phone number and photograph are required when creating a new employee.
- The backend allocates `employee_number` using the existing identity sequence and generates `employee_code`.
- The selected department and active team leader must be Supabase directory records.
- The employee row stores `phone` and the private Storage object path in `photo_path`.
- Team-leader assignment reason is recorded in `team_leader_history`.
- Existing employee editing can replace or remove the photo and update the phone.

## Team leaders

- The Team Leaders page reads the shared Supabase team-leader directory.
- Super Admin creates/edits team leaders with a required phone number and photograph.
- `team_leaders.phone` and `team_leaders.photo_path` are synchronized into the linked Auth profile when a login account is linked.

## Private photo storage

- Bucket: `employee-photos`
- Visibility: private
- Accepted content types: JPEG, PNG, WebP
- Maximum file size: 5 MB
- Upload/download happens through the Flask backend using the server-only service-role key.
- The service-role key must remain in `backend/.env`; it must never be copied into a `VITE_` variable or browser code.
- Authenticated photo reads are checked by the backend: administrators can view staff photos, team leaders can view their own team, and employees can view their own photo.

## Profile synchronization

- `employees.phone` and `employees.photo_path` sync to `profiles.phone` and `profiles.avatar_path` when the employee is linked to an Auth user.
- Team-leader phone/photo values sync to the linked profile through `login_accounts`.
- The Storage object path is saved, not a public URL.

## Connectivity

The backend previously overrode Python's global DNS resolver to force IPv4 for each request. That global override has been removed because it can cause request races and prevent normal DNS fallback. Supabase requests now use the standard resolver and write the underlying connection error to the Flask server log.

Keep the existing `backend/.env` values. The uploaded project copy was checked and its `SUPABASE_URL` points to the current project; the secret keys are intentionally not included in this patch.

## Existing records

This change does not fabricate phone numbers or photographs and does not bulk-copy the older local SQLite directory into Supabase. Existing shared records remain unchanged until their real contact details and photos are supplied through the form or another verified source.
