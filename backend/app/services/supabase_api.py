import json
import os
import urllib.error
import urllib.request

from app.services.errors import ServiceError

def supabase_configured():
    return bool(os.environ.get("SUPABASE_URL") and os.environ.get("SUPABASE_SERVICE_ROLE_KEY"))


def supabase_request(method, path, body=None, extra_headers=None, return_headers=False):
    if not supabase_configured():
        raise ServiceError("Supabase is not configured on the server.", 503)
    url = os.environ["SUPABASE_URL"].rstrip("/") + path
    headers = {
        "apikey": os.environ["SUPABASE_SERVICE_ROLE_KEY"],
        "Authorization": "Bearer " + os.environ["SUPABASE_SERVICE_ROLE_KEY"],
        "Accept": "application/json",
    }
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    if extra_headers:
        headers.update(extra_headers)
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read()
            parsed = json.loads(raw) if raw else None
            if return_headers:
                return response.status, parsed, response.headers
            return response.status, parsed
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:800]
        raise ServiceError("Supabase rejected the request.", exc.code or 502, {"supabase": detail}) from exc
    except urllib.error.URLError as exc:
        from flask import current_app, has_app_context
        if has_app_context():
            current_app.logger.exception("Supabase request failed: %s", getattr(exc, "reason", exc))
        raise ServiceError("Could not reach Supabase. Check the backend server's DNS, internet access, and SUPABASE_URL.", 503) from exc


def supabase_storage_request(method, object_path, file_bytes=None, content_type="application/octet-stream"):
    """Upload/download a private Storage object using the server-only service role."""
    if not supabase_configured():
        raise ServiceError("Supabase is not configured on the server.", 503)
    from urllib.parse import quote

    clean_path = "/".join(quote(part, safe="") for part in str(object_path).strip("/").split("/"))
    url = os.environ["SUPABASE_URL"].rstrip("/") + "/storage/v1/object/employee-photos/" + clean_path
    key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    headers = {"apikey": key, "Authorization": "Bearer " + key}
    data = file_bytes
    if method.upper() == "POST":
        headers["Content-Type"] = content_type
        headers["x-upsert"] = "true"
    request = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            return response.status, response.read(), response.headers
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:800]
        raise ServiceError("Supabase photo storage rejected the request.", exc.code or 502, {"storage": detail}) from exc
    except urllib.error.URLError as exc:
        from flask import current_app, has_app_context
        if has_app_context():
            current_app.logger.exception("Supabase Storage request failed: %s", getattr(exc, "reason", exc))
        raise ServiceError("Could not reach Supabase photo storage. Check the backend server's DNS and internet access.", 503) from exc
