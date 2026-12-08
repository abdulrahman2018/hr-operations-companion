"""Realtime bootstrap for the authenticated browser session.

Returns the publishable Supabase URL/anon key plus the caller's user access token
from the Flask session. Never returns the service-role key.
"""

from __future__ import annotations

import os

from flask import Blueprint, session

from app.services.errors import ServiceError
from app.services import supabase_auth
from app.utils.decorators import login_required
from app.utils.responses import json_ok

bp = Blueprint("realtime", __name__)


@bp.get("/bootstrap")
@login_required
def bootstrap():
    url = (os.environ.get("SUPABASE_URL") or "").rstrip("/")
    anon = os.environ.get("SUPABASE_ANON_KEY") or os.environ.get("SUPABASE_PUBLISHABLE_KEY") or ""
    if not url or not anon:
        raise ServiceError("Realtime is not configured on the server.", 503)
    try:
        access_token = supabase_auth.ensure_access_token()
    except ServiceError:
        access_token = str(session.get("supabase_access_token") or "").strip()
    # Missing token falls back to API polling — do not block Super Admin with a hard error.
    return json_ok(
        {
            "supabase_url": url,
            "anon_key": anon,
            "access_token": access_token or "",
            "tables": [
                "dashboard_refresh_signals",
                "employees",
                "leave_requests",
                "attendance_records",
                "payroll_records",
                "activity_logs",
                "notifications",
                "external_person_checklist_items",
                "external_person_documents",
            ],
            "poll_fallback_seconds": 30,
            "realtime_ready": bool(access_token),
            "note": "Prefer dashboard_refresh_signals for live dashboard hints. Always refresh from the API after reconnect or conflict.",
        }
    )
