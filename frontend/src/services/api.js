export class ApiError extends Error {
  constructor(message, status, errors = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.errors = errors || {};
  }
}

let csrfToken = "";
let onUnauthorized = () => {};

export function setCsrfToken(token) {
  csrfToken = token || "";
}

export function setUnauthorizedHandler(handler) {
  onUnauthorized = handler || (() => {});
}

async function request(path, options = {}) {
  const method = options.method || "GET";
  const headers = { ...(options.headers || {}) };
  let body;
  if (options.formData) {
    body = options.formData;
  } else if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.body);
  }
  if (method !== "GET" && method !== "HEAD") {
    headers["X-CSRF-Token"] = csrfToken;
  }

  let response;
  try {
    response = await fetch(`/api${path}`, { method, credentials: "include", headers, body });
  } catch {
    throw new ApiError("Cannot reach the server. Start the backend and refresh this page.", 0);
  }

  const contentType = response.headers.get("content-type") || "";
  let payload = null;
  let rawText = "";
  if (contentType.includes("application/json")) {
    payload = await response.json();
  } else {
    rawText = await response.text();
  }
  if (
    payload &&
    response.status === 403 &&
    String(payload.error || "").toLowerCase().includes("token") &&
    !options._retried &&
    path !== "/auth/csrf"
  ) {
    const refreshed = await request("/auth/csrf");
    setCsrfToken(refreshed.data.csrf_token);
    return request(path, { ...options, _retried: true });
  }
  if (response.status === 401 && !["/auth/login", "/auth/me", "/auth/csrf", "/auth/setup-status"].includes(path)) {
    onUnauthorized();
  }
  if (!response.ok || payload?.ok === false) {
    const htmlHint = /requested url was not found/i.test(rawText)
      ? "That API route was not found. Restart the backend so the latest routes are loaded."
      : "";
    const fallback =
      response.status === 403
        ? "You do not have permission for that action."
        : response.status >= 500
          ? "The server hit a temporary problem. Refresh and try again."
          : "The server did not return a usable response. Refresh and try again.";
    throw new ApiError(
      payload?.error || htmlHint || rawText.slice(0, 180) || fallback,
      response.status,
      payload?.errors || {},
    );
  }
  return payload;
}

export const api = {
  get: (path) => request(path),
  post: (path, body) => request(path, { method: "POST", body }),
  put: (path, body) => request(path, { method: "PUT", body }),
  patch: (path, body) => request(path, { method: "PATCH", body }),
  delete: (path) => request(path, { method: "DELETE" }),
  form: (path, method, formData) => request(path, { method, formData }),
};

export async function downloadCsv(path, filename) {
  let response;
  try {
    response = await fetch(`/api${path}`, { credentials: "include" });
  } catch {
    throw new ApiError("Cannot reach the server. Start the backend and refresh this page.", 0);
  }
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json") || !response.ok) {
    const payload = contentType.includes("application/json") ? await response.json() : null;
    if (response.status === 401) onUnauthorized();
    throw new ApiError(payload?.error || "Export failed.", response.status, payload?.errors || {});
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
