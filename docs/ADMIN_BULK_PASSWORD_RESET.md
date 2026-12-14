# Super Admin bulk temporary-password reset

This feature changes passwords for existing Supabase Auth users. It does not create, delete, or recreate accounts and does not store plaintext passwords in Postgres or Git.

## Files

- `supabase/functions/admin-bulk-password-reset/index.ts` — protected Edge Function.
- `supabase/sql/ensure_must_change_password.sql` — idempotent profile-flag prerequisite.
- Function name: `admin-bulk-password-reset`.

## Security model

- Supabase Edge Function JWT verification remains enabled (`verify_jwt = true`).
- The handler independently validates the caller's JWT with `auth.getUser`.
- The caller must be active, hold the database role `super_admin`, and map to the exclusive HR ID `100045072` in `login_accounts`.
- Every target must already exist in `login_accounts`, be provisioned and active, have a linked Auth UUID, and have the exact expected role in `user_roles` / `roles`.
- The complete batch is preflighted before any password is changed.
- Each password is applied with `auth.admin.updateUserById` using the server-side service-role client.
- The function sets `profiles.must_change_password = true` and never stores or logs the password.
- The function accepts at most 50 accounts, requires unique usernames and unique passwords, and requires passwords of at least 12 characters.
- CORS is restricted to the configured `APP_ORIGIN`. Requests without an Origin header (for example, a secure CLI invocation) still require a valid Super Admin JWT.
- The function returns usernames and statuses only; never credentials, internal Auth emails, UUIDs, or tokens.

## Deploy

From the repository root, after linking the intended Supabase project:

```bash
supabase link --project-ref sazvbqyolopuvhxhvaom
```

Run the SQL prerequisite in the Supabase SQL Editor for the intended project:

[Open the project's SQL Editor](https://supabase.com/dashboard/project/sazvbqyolopuvhxhvaom/sql/new)

Paste the contents of `supabase/sql/ensure_must_change_password.sql`. It is safe to run when the column already exists.

Configure the application origin (the exact browser origin, without a trailing slash):

```bash
supabase secrets set APP_ORIGIN="https://YOUR-HR-APP-ORIGIN"
```

The Edge Function runtime supplies `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, and `SUPABASE_ANON_KEY` for the linked project. Never place the service-role key in frontend code or a committed file.

Deploy with JWT verification enabled:

```bash
supabase functions deploy admin-bulk-password-reset
```

## Invoke

Create a local JSON payload outside the repository. Do not commit it, paste it into an issue, or put it in shell history. Use fresh temporary passwords; credentials previously shared in chat should be treated as exposed. Restrict the local file permissions:

```bash
chmod 600 /secure/path/password-reset-payload.json
```

Payload shape (replace the placeholders locally; do not commit real passwords):

```json
{
  "confirmation": "RESET_EXISTING_ACCOUNT_PASSWORDS",
  "accounts": [
    {
      "username": "100054169",
      "expectedRole": "employee",
      "temporaryPassword": "REPLACE_WITH_A_UNIQUE_RANDOM_PASSWORD"
    },
    {
      "username": "Ahmed Elfeky",
      "expectedRole": "team_leader",
      "temporaryPassword": "REPLACE_WITH_ANOTHER_UNIQUE_RANDOM_PASSWORD"
    }
  ]
}
```

Invoke using the signed-in Super Admin's current user access token (not the service-role key):

```bash
curl --fail-with-body \
  --request POST \
  --url "https://sazvbqyolopuvhxhvaom.supabase.co/functions/v1/admin-bulk-password-reset" \
  --header "Authorization: Bearer $SUPER_ADMIN_ACCESS_TOKEN" \
  --header "apikey: $SUPABASE_ANON_KEY" \
  --header "Content-Type: application/json" \
  --data-binary "@/secure/path/password-reset-payload.json"
```

The function requires all entries to pass preflight before it changes any password. A successful response reports one result per username. HTTP 207 means some updates failed; inspect the result and do not blindly rerun the whole batch. Remove the local payload securely after onboarding and never store it in the repository.

## Mandatory application integration

The Edge Function sets `profiles.must_change_password`; it cannot force a browser workflow by itself. The Flask sign-in/session flow must:

1. After Supabase Auth accepts credentials, read the authenticated user's `profiles.must_change_password` value through the trusted backend.
2. If true, issue only the restricted password-change session/response and block all normal HR APIs/pages until the password is changed.
3. Change the password using the authenticated user's Supabase Auth session (`auth.updateUser({ password })`) or a trusted backend equivalent.
4. Clear `profiles.must_change_password` to false only after Supabase confirms the password update succeeded.
5. Test that a flagged account cannot access normal HR APIs before changing its password, and can access them after a successful change.

The current GitHub `main` snapshot does not contain the complete Flask authentication/session source files, so this repository change cannot safely wire or test those application routes. Do not claim the forced-change gate is complete until it is integrated and verified in the full application source.

## Verification checklist

- [ ] Confirm the function is deployed with JWT verification enabled.
- [ ] Confirm a non-Super-Admin and any account other than HR ID `100045072` receives HTTP 403.
- [ ] Confirm an unknown, inactive, unprovisioned, duplicate, or role-mismatched target causes preflight failure and zero password changes.
- [ ] Test one dedicated non-production account first.
- [ ] Verify that account can sign in with its new temporary password.
- [ ] Verify the application blocks normal access and requires a password change.
- [ ] Verify the user can set a new password and the flag is then cleared.
- [ ] Only then run the remaining approved test accounts.

## Important existing role data

The live project has previously shown two intentional role/account-type distinctions: HR ID `100045072` is an `agent` account type with the `super_admin` application role, and HR ID `100083043` is an `agent` account type with the `hr_admin` application role. This function validates `user_roles` / `roles`, not `login_accounts.account_type`, and does not change either role assignment.
