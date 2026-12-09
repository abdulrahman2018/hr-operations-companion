"""Notifications and preferences persisted in Supabase."""

from __future__ import annotations

from datetime import timedelta
from urllib.parse import quote

from flask import g, session

from app.constants import ADMIN_ROLES
from app.services.errors import ServiceError
from app.services.remote_hr import own_employee_id, using_remote
from app.services.supabase_repo import (
    insert_row,
    require_remote_ops,
    select_one,
    select_rows,
    update_one,
    update_rows,
)
from app.utils.timeutil import local_now, local_today
from app.utils.validators import UUID_RE


def _auth_user_id():
    value = str(session.get("auth_user_id") or getattr(g.current_user, "auth_user_id", "") or "").strip()
    if not UUID_RE.match(value):
        raise ServiceError("Your account is not linked to a Supabase Auth user.", 403)
    return value


def _row_dict(row):
    return {
        "id": row.get("id"),
        "user_id": row.get("user_id"),
        "kind": row.get("kind") or row.get("notification_type"),
        "title": row.get("title"),
        "body": row.get("body") or row.get("message"),
        "dedupe_key": row.get("dedupe_key"),
        "employee_id": row.get("employee_id"),
        "entity_type": row.get("entity_type") or row.get("related_entity_type"),
        "entity_id": row.get("entity_id") or row.get("related_entity_id"),
        "read_at": row.get("read_at"),
        "created_at": row.get("created_at"),
        "source": "supabase",
    }


def notify_user(user_id, kind, title, body, dedupe_key, employee_id=None, entity_type=None, entity_id=None):
    require_remote_ops("Notifications")
    if not user_id or not dedupe_key:
        return None
    user_id = str(user_id)
    if not UUID_RE.match(user_id):
        return None
    existing = select_one(
        "notifications",
        select="*",
        filters={"user_id": user_id, "dedupe_key": str(dedupe_key)[:120]},
    )
    if existing:
        return _row_dict(existing)
    payload = {
        "user_id": user_id,
        "notification_type": str(kind)[:40],
        "kind": str(kind)[:40],
        "title": str(title)[:160],
        "message": str(body)[:500],
        "body": str(body)[:500],
        "dedupe_key": str(dedupe_key)[:120],
        "employee_id": employee_id if employee_id and UUID_RE.match(str(employee_id)) else None,
        "entity_type": None if entity_type is None else str(entity_type)[:40],
        "entity_id": None if entity_id is None else str(entity_id)[:40],
        "related_entity_type": None if entity_type is None else str(entity_type)[:40],
        "related_entity_id": None if entity_id is None else str(entity_id)[:40],
    }
    row = insert_row("notifications", payload)
    return _row_dict(row)


def list_notifications():
    require_remote_ops("Notifications")
    user_id = _auth_user_id()
    queue_document_reminders()
    queue_lifecycle_reminders()
    rows = select_rows(
        "notifications",
        select="*",
        filters={"user_id": user_id},
        order="created_at.desc",
        limit=50,
    )
    unread = sum(1 for row in rows if not row.get("read_at"))
    return {"items": [_row_dict(row) for row in rows], "unread": unread}


def mark_notification_read(notification_id):
    require_remote_ops("Notifications")
    user_id = _auth_user_id()
    if not UUID_RE.match(str(notification_id)):
        raise ServiceError("Notification not found.", 404)
    row = select_one("notifications", select="*", filters={"id": notification_id, "user_id": user_id})
    if row is None:
        raise ServiceError("Notification not found.", 404)
    if not row.get("read_at"):
        row = update_one(
            "notifications",
            {"id": notification_id},
            {"read_at": local_now().isoformat()},
        )
    return _row_dict(row)


def mark_all_notifications_read():
    require_remote_ops("Notifications")
    user_id = _auth_user_id()
    rows = select_rows(
        "notifications",
        select="id,read_at",
        filters={"user_id": user_id},
        limit=200,
    )
    unread_ids = [row["id"] for row in rows if not row.get("read_at")]
    now = local_now().isoformat()
    for notification_id in unread_ids:
        update_one("notifications", {"id": notification_id}, {"read_at": now})
    return {"updated": len(unread_ids)}


def _preference_defaults():
    return {
        "leave_alerts": True,
        "attendance_alerts": True,
        "document_expiry": True,
        "lifecycle_alerts": True,
        "payroll_alerts": True,
        "schedule_alerts": True,
        "email_enabled": False,
        "email_payslip": True,
        "email_schedule": True,
        "reminder_days": 14,
    }


def _pref_dict(row):
    data = _preference_defaults()
    data.update(
        {
            "id": row.get("id"),
            "user_id": row.get("user_id"),
            "leave_alerts": bool(row.get("leave_alerts", True)),
            "attendance_alerts": bool(row.get("attendance_alerts", True)),
            "document_expiry": bool(row.get("document_expiry", True)),
            "lifecycle_alerts": bool(row.get("lifecycle_alerts", True)),
            "payroll_alerts": bool(row.get("payroll_alerts", True)),
            "schedule_alerts": bool(row.get("schedule_alerts", True)),
            "email_enabled": bool(row.get("email_enabled", False)),
            "email_payslip": bool(row.get("email_payslip", True)),
            "email_schedule": bool(row.get("email_schedule", True)),
            "reminder_days": int(row.get("reminder_days") or 14),
            "source": "supabase",
        }
    )
    return data


def get_preferences():
    require_remote_ops("Notification preferences")
    user_id = _auth_user_id()
    row = select_one("notification_preferences", select="*", filters={"user_id": user_id})
    if row is None:
        row = insert_row("notification_preferences", {"user_id": user_id, **_preference_defaults()})
    return _pref_dict(row)


def save_preferences(data):
    require_remote_ops("Notification preferences")
    if not isinstance(data, dict):
        raise ServiceError("Send preference details.", 400)
    user_id = _auth_user_id()
    current = get_preferences()
    payload = {}
    for field in (
        "leave_alerts",
        "attendance_alerts",
        "document_expiry",
        "lifecycle_alerts",
        "payroll_alerts",
        "schedule_alerts",
        "email_enabled",
        "email_payslip",
        "email_schedule",
    ):
        if field in data:
            payload[field] = bool(data.get(field))
    if "reminder_days" in data:
        try:
            days = int(data.get("reminder_days"))
        except (TypeError, ValueError) as exc:
            raise ServiceError("Enter reminder days between 1 and 90.", 422, {"reminder_days": "Enter a whole number."}) from exc
        if days < 1 or days > 90:
            raise ServiceError("Enter reminder days between 1 and 90.", 422, {"reminder_days": "Use 1 to 90 days."})
        payload["reminder_days"] = days
    if not payload:
        return current
    row = update_one("notification_preferences", {"user_id": user_id}, payload)
    return _pref_dict(row)


def queue_document_reminders():
    user = g.current_user
    if user.role not in ADMIN_ROLES:
        return
    user_id = _auth_user_id()
    today = local_today()
    horizon = (today + timedelta(days=30)).isoformat()
    rows = select_rows(
        "employee_documents",
        select="id,title,expires_on,employee_id",
        extra=[f"expires_on=lte.{horizon}", "expires_on=not.is.null"],
        order="expires_on.asc",
        limit=50,
    )
    for document in rows:
        when = str(document.get("expires_on") or "")[:10]
        if not when:
            continue
        state = "expired" if when < today.isoformat() else "expires"
        notify_user(
            user_id,
            "document_expiry",
            "Document expiry",
            f"{document.get('title')} {state} on {when}.",
            f"document-expiry-{document['id']}-{when}",
            employee_id=document.get("employee_id"),
            entity_type="document",
            entity_id=document.get("id"),
        )


def queue_lifecycle_reminders():
    user = g.current_user
    if user.role not in ADMIN_ROLES:
        return
    prefs = get_preferences()
    if not prefs.get("lifecycle_alerts", True):
        return
    user_id = _auth_user_id()
    today = local_today()
    horizon = (today + timedelta(days=int(prefs.get("reminder_days") or 14))).isoformat()
    employees = select_rows(
        "employees",
        select="id,full_name,probation_end,contract_end,status",
        filters={"status": "active"},
        limit=500,
    )
    for employee in employees:
        for field, label, prefix in (
            ("probation_end", "Probation ending", "probation-end"),
            ("contract_end", "Contract ending", "contract-end"),
        ):
            when = str(employee.get(field) or "")[:10]
            if not when or when > horizon:
                continue
            notify_user(
                user_id,
                "lifecycle_alert",
                label,
                f"{employee.get('full_name')} {label.lower()} on {when}.",
                f"{prefix}-{employee['id']}-{when}",
                employee_id=employee.get("id"),
                entity_type="employee",
                entity_id=employee.get("id"),
            )


def admin_auth_user_ids():
    """Auth user ids for active admin roles (for leave/correction wait notices)."""
    require_remote_ops("Notifications")
    role_rows = select_rows("roles", select="id,code")
    admin_ids = {row["id"] for row in role_rows if row.get("code") in ADMIN_ROLES}
    if not admin_ids:
        return []
    assignments = select_rows("user_roles", select="user_id,role_id", limit=2000)
    return sorted({row["user_id"] for row in assignments if row.get("role_id") in admin_ids and row.get("user_id")})
