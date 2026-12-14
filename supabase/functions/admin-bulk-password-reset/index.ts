import "jsr:@supabase/functions-js/edge-runtime.d.ts";
import { createClient, type SupabaseClient } from "npm:@supabase/supabase-js@2.89.0";

type ResetAccount = {
  username: string;
  temporaryPassword: string;
  expectedRole: "super_admin" | "hr_admin" | "team_leader" | "employee";
};

type PreparedAccount = ResetAccount & {
  authUserId: string;
  previousMustChangePassword: boolean;
};

const MAX_ACCOUNTS = 50;
const MIN_PASSWORD_LENGTH = 12;
const CONFIRMATION_PHRASE = "RESET_EXISTING_ACCOUNT_PASSWORDS";
const ALLOWED_ROLES = new Set(["super_admin", "hr_admin", "team_leader", "employee"]);

function json(status: number, body: Record<string, unknown>, origin?: string | null) {
  const headers = new Headers({
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "Pragma": "no-cache",
    "Vary": "Origin",
  });
  if (origin) headers.set("Access-Control-Allow-Origin", origin);
  return new Response(JSON.stringify(body), { status, headers });
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Unexpected server error";
}

function getRequiredEnv(name: string): string {
  const value = Deno.env.get(name);
  if (!value) throw new Error(`Missing required function secret: ${name}`);
  return value;
}

async function roleCodesForUser(admin: SupabaseClient, userId: string): Promise<string[]> {
  const { data: assignments, error: assignmentError } = await admin
    .from("user_roles")
    .select("role_id")
    .eq("user_id", userId);

  if (assignmentError) throw new Error("Could not verify account roles.");
  const roleIds = [...new Set((assignments ?? []).map((row) => row.role_id))];
  if (!roleIds.length) return [];

  const { data: roles, error: rolesError } = await admin
    .from("roles")
    .select("code")
    .in("id", roleIds);

  if (rolesError) throw new Error("Could not verify account roles.");
  return (roles ?? []).map((row) => String(row.code));
}

export function validatePayload(payload: unknown): { accounts: ResetAccount[] } | { error: string } {
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    return { error: "Request body must be a JSON object." };
  }

  const body = payload as Record<string, unknown>;
  if (body.confirmation !== CONFIRMATION_PHRASE) {
    return { error: "The explicit confirmation phrase is missing or incorrect." };
  }
  if (!Array.isArray(body.accounts) || body.accounts.length < 1 || body.accounts.length > MAX_ACCOUNTS) {
    return { error: `accounts must contain between 1 and ${MAX_ACCOUNTS} entries.` };
  }

  const usernames = new Set<string>();
  const passwords = new Set<string>();
  const accounts: ResetAccount[] = [];

  for (const raw of body.accounts) {
    if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
      return { error: "Every account entry must be an object." };
    }
    const item = raw as Record<string, unknown>;
    const username = typeof item.username === "string" ? item.username.trim() : "";
    const temporaryPassword = typeof item.temporaryPassword === "string" ? item.temporaryPassword : "";
    const expectedRole = typeof item.expectedRole === "string" ? item.expectedRole : "";

    if (!username || username.length > 160 || /[\r\n\0]/.test(username)) {
      return { error: "Each account must have a valid username." };
    }
    if (usernames.has(username)) return { error: "Duplicate usernames are not allowed." };
    usernames.add(username);

    if (temporaryPassword.length < MIN_PASSWORD_LENGTH || temporaryPassword.length > 128) {
      return { error: `Temporary passwords must be ${MIN_PASSWORD_LENGTH}–128 characters.` };
    }
    if (passwords.has(temporaryPassword)) {
      return { error: "Each account must have a unique temporary password." };
    }
    passwords.add(temporaryPassword);

    if (!ALLOWED_ROLES.has(expectedRole)) {
      return { error: "Each account must specify a supported expectedRole." };
    }

    accounts.push({
      username,
      temporaryPassword,
      expectedRole: expectedRole as ResetAccount["expectedRole"],
    });
  }

  return { accounts };
}

Deno.serve(async (req: Request) => {
  const configuredOrigin = Deno.env.get("APP_ORIGIN");
  const requestOrigin = req.headers.get("Origin");

  if (req.method === "OPTIONS") {
    if (!configuredOrigin || (requestOrigin && requestOrigin !== configuredOrigin)) {
      return new Response(null, { status: 403, headers: { "Cache-Control": "no-store" } });
    }
    return new Response(null, {
      status: 204,
      headers: {
        "Access-Control-Allow-Origin": configuredOrigin,
        "Access-Control-Allow-Headers": "authorization, apikey, x-client-info, content-type",
        "Access-Control-Allow-Methods": "POST, OPTIONS",
        "Access-Control-Max-Age": "600",
        "Vary": "Origin",
      },
    });
  }

  if (req.method !== "POST") return json(405, { error: "Method not allowed." });
  if (requestOrigin && (!configuredOrigin || requestOrigin !== configuredOrigin)) {
    return json(403, { error: "Origin is not allowed." });
  }

  const contentLength = Number(req.headers.get("Content-Length") ?? "0");
  if (contentLength > 128_000) return json(413, { error: "Request body is too large." }, requestOrigin);

  try {
    const supabaseUrl = getRequiredEnv("SUPABASE_URL");
    const serviceRoleKey = getRequiredEnv("SUPABASE_SERVICE_ROLE_KEY");
    const anonKey = Deno.env.get("SUPABASE_ANON_KEY") ?? Deno.env.get("SUPABASE_PUBLISHABLE_KEY");
    if (!anonKey) throw new Error("Missing required function secret: SUPABASE_ANON_KEY or SUPABASE_PUBLISHABLE_KEY");

    const authorization = req.headers.get("Authorization");
    const token = authorization?.match(/^Bearer\s+(.+)$/i)?.[1];
    if (!token) return json(401, { error: "A signed-in Super Admin session is required." }, requestOrigin);

    const userClient = createClient(supabaseUrl, anonKey, {
      auth: { autoRefreshToken: false, persistSession: false },
      global: { headers: { Authorization: `Bearer ${token}` } },
    });
    const admin = createClient(supabaseUrl, serviceRoleKey, {
      auth: { autoRefreshToken: false, persistSession: false },
    });

    const { data: authData, error: authError } = await userClient.auth.getUser(token);
    if (authError || !authData.user) {
      return json(401, { error: "Your session is invalid or expired. Sign in again." }, requestOrigin);
    }
    const callerId = authData.user.id;

    const { data: callerProfile, error: callerProfileError } = await admin
      .from("profiles")
      .select("account_status")
      .eq("id", callerId)
      .maybeSingle();
    if (callerProfileError || callerProfile?.account_status !== "active") {
      return json(403, { error: "An active Super Admin account is required." }, requestOrigin);
    }

    const callerRoles = await roleCodesForUser(admin, callerId);
    const { data: callerLogin, error: callerLoginError } = await admin
      .from("login_accounts")
      .select("username")
      .eq("auth_user_id", callerId)
      .maybeSingle();

    // This project reserves Super Admin for HR ID 100045072. Check both the
    // database role assignment and the canonical login identifier.
    if (
      callerLoginError ||
      callerLogin?.username !== "100045072" ||
      !callerRoles.includes("super_admin")
    ) {
      return json(403, { error: "Only the exclusive Super Admin account can reset passwords." }, requestOrigin);
    }

    let payload: unknown;
    try {
      const rawBody = await req.text();
      if (new TextEncoder().encode(rawBody).byteLength > 128_000) {
        return json(413, { error: "Request body is too large." }, requestOrigin);
      }
      payload = JSON.parse(rawBody);
    } catch {
      return json(400, { error: "Request body must be valid JSON." }, requestOrigin);
    }
    const validated = validatePayload(payload);
    if ("error" in validated) return json(400, { error: validated.error }, requestOrigin);

    const usernames = validated.accounts.map((item) => item.username);
    const { data: loginRows, error: loginError } = await admin
      .from("login_accounts")
      .select("username, auth_user_id, provisioning_status")
      .in("username", usernames);

    if (loginError) return json(500, { error: "Could not verify the target accounts." }, requestOrigin);

    const loginByUsername = new Map((loginRows ?? []).map((row) => [row.username, row]));
    const prepared: PreparedAccount[] = [];
    const preflightErrors: Array<{ username: string; error: string }> = [];

    // Validate the entire batch before changing any password.
    for (const item of validated.accounts) {
      const login = loginByUsername.get(item.username);
      if (!login || login.provisioning_status !== "provisioned" || !login.auth_user_id) {
        preflightErrors.push({ username: item.username, error: "No provisioned Auth account is linked to this username." });
        continue;
      }

      const [targetRoles, profileResult] = await Promise.all([
        roleCodesForUser(admin, login.auth_user_id),
        admin.from("profiles")
          .select("account_status, must_change_password")
          .eq("id", login.auth_user_id)
          .maybeSingle(),
      ]);

      if (profileResult.error || !profileResult.data) {
        preflightErrors.push({ username: item.username, error: "The linked profile could not be verified." });
        continue;
      }
      if (profileResult.data.account_status !== "active") {
        preflightErrors.push({ username: item.username, error: "The account is not active." });
        continue;
      }
      if (!targetRoles.includes(item.expectedRole)) {
        preflightErrors.push({
          username: item.username,
          error: `Expected role ${item.expectedRole} does not match the assigned database role.`,
        });
        continue;
      }

      prepared.push({
        ...item,
        authUserId: login.auth_user_id,
        previousMustChangePassword: Boolean(profileResult.data.must_change_password),
      });
    }

    if (preflightErrors.length) {
      return json(422, {
        error: "Preflight validation failed. No passwords were changed.",
        failed: preflightErrors,
      }, requestOrigin);
    }

    const results: Array<{ username: string; status: "updated" | "failed"; error?: string }> = [];

    for (const item of prepared) {
      // Set the gate before changing Auth. If Auth rejects the password, restore
      // the previous flag; no plaintext credential is written to Postgres.
      const { error: flagError } = await admin
        .from("profiles")
        .update({ must_change_password: true })
        .eq("id", item.authUserId);
      if (flagError) {
        results.push({ username: item.username, status: "failed", error: "Could not enable the password-change requirement." });
        continue;
      }

      const { error: updateError } = await admin.auth.admin.updateUserById(
        item.authUserId,
        { password: item.temporaryPassword },
      );

      if (updateError) {
        if (!item.previousMustChangePassword) {
          await admin.from("profiles")
            .update({ must_change_password: false })
            .eq("id", item.authUserId);
        }
        results.push({ username: item.username, status: "failed", error: "Supabase Auth rejected the password update." });
        continue;
      }

      results.push({ username: item.username, status: "updated" });
    }

    const updated = results.filter((item) => item.status === "updated").length;
    const failed = results.length - updated;
    return json(failed ? 207 : 200, {
      success: failed === 0,
      requested: results.length,
      updated,
      failed,
      results,
      message: failed === 0
        ? "Temporary passwords were set. The application must enforce the profile password-change flag at sign-in."
        : "Some accounts were not updated. Review the per-account results before retrying.",
    }, requestOrigin);
  } catch (error) {
    // Never log request bodies, passwords, tokens, or Supabase keys.
    console.error("admin-bulk-password-reset failed:", errorMessage(error));
    return json(500, { error: "Password reset failed due to a server configuration or database error." }, requestOrigin);
  }
});
