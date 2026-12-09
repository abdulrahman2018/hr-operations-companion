"""Payslip and weekly schedule email actions."""

from __future__ import annotations

from datetime import timedelta

from flask import g

from app.constants import ADMIN_ROLES
from app.services.email_service import send_email
from app.services.errors import ServiceError
from app.services.remote_hr import get_employee, own_employee_id, using_remote
from app.services.remote_notifications import get_preferences, notify_user
from app.services.supabase_repo import select_one, select_rows
from app.utils.timeutil import local_today
from app.utils.validators import EMAIL_RE, UUID_RE

WEEKDAY_NAMES = {
    6: "Saturday",
    0: "Sunday",
    1: "Monday",
    2: "Tuesday",
    3: "Wednesday",
    4: "Thursday",
    5: "Friday",
}


def _recipient_for_employee(employee):
    email = str((employee or {}).get("email") or "").strip()
    if EMAIL_RE.match(email):
        return email
    user_email = str(getattr(g.current_user, "email", "") or "").strip()
    if EMAIL_RE.match(user_email):
        return user_email
    raise ServiceError("No email address is on file for this person.", 422, {"email": "Add an email on the employee or account profile first."})


def email_payslip(payroll_id):
    if not using_remote():
        raise ServiceError("Payslip email needs Supabase payroll.", 503)
    if not UUID_RE.match(str(payroll_id)):
        raise ServiceError("Payroll record not found.", 404)
    row = select_one("payroll_records", select="*", filters={"id": payroll_id})
    if row is None:
        raise ServiceError("Payroll record not found.", 404)
    employee = get_employee(row["employee_id"], include_sensitive=False)
    user = g.current_user
    if user.role not in ADMIN_ROLES:
        mine = own_employee_id()
        if not mine or str(mine) != str(row["employee_id"]):
            raise ServiceError("You can only email your own payslip.", 403)
    prefs = None
    try:
        prefs = get_preferences()
    except Exception:
        prefs = {}
    if user.role not in ADMIN_ROLES and prefs and prefs.get("email_enabled") is False:
        raise ServiceError("Email delivery is turned off in your notification preferences.", 403)
    if user.role not in ADMIN_ROLES and prefs and prefs.get("email_payslip") is False:
        raise ServiceError("Payslip email is turned off in your notification preferences.", 403)

    period = select_one("payroll_periods", select="*", filters={"id": row.get("payroll_period_id")}) or {}
    month = period.get("month") or "?"
    year = period.get("year") or "?"
    net = row.get("net_salary") or 0
    status = row.get("lifecycle_status") or row.get("payment_status") or "draft"
    to_email = _recipient_for_employee(employee)
    subject = f"Payslip {month}/{year} · {employee.get('full_name') or 'Employee'}"
    body = (
        f"Hello {employee.get('full_name') or ''},\n\n"
        f"Your payslip for {month}/{year} is ready in the HR system.\n"
        f"Net pay: {net}\n"
        f"Status: {status}\n\n"
        "Sign in, open Payroll / Payslip, and choose Print or Download PDF for the full sheet.\n"
        "This message does not replace the official payslip PDF.\n"
    )
    result = send_email(
        "payslip",
        to_email,
        subject,
        body,
        related_entity_type="payroll_records",
        related_entity_id=payroll_id,
        metadata={"month": month, "year": year, "net_salary": net},
    )
    auth_id = str(getattr(user, "auth_user_id", "") or "")
    if UUID_RE.match(auth_id):
        notify_user(
            auth_id,
            "payroll_alert",
            "Payslip emailed",
            f"Payslip {month}/{year} was sent to {to_email}.",
            f"payslip-email-{payroll_id}",
            employee_id=row.get("employee_id"),
            entity_type="payroll_records",
            entity_id=payroll_id,
        )
    return {**result, "to_email": to_email}


def _week_bounds(today=None):
    day = today or local_today()
    # Saturday-start week used by the roster.
    # Python weekday: Mon=0 ... Sun=6. Saturdays are weekday 5.
    offset = (day.weekday() - 5) % 7
    start = day - timedelta(days=offset)
    end = start + timedelta(days=6)
    return start, end


def email_weekly_schedule(employee_id=None):
    if not using_remote():
        raise ServiceError("Schedule email needs Supabase schedules.", 503)
    user = g.current_user
    target_id = employee_id or own_employee_id()
    if user.role not in ADMIN_ROLES:
        target_id = own_employee_id()
    if not target_id or not UUID_RE.match(str(target_id)):
        raise ServiceError("Link this account to an employee record first.", 422)
    if user.role not in ADMIN_ROLES:
        prefs = get_preferences()
        if prefs.get("email_enabled") is False or prefs.get("email_schedule") is False:
            raise ServiceError("Schedule email is turned off in your notification preferences.", 403)
    employee = get_employee(target_id, include_sensitive=False)
    to_email = _recipient_for_employee(employee)
    rows = select_rows(
        "weekly_schedules",
        select="weekday,is_rest_day,start_time,end_time",
        filters={"employee_id": target_id},
        order="weekday.asc",
        limit=14,
    )
    if not rows:
        raise ServiceError("This person has no weekly schedule rows yet.", 404)
    start, end = _week_bounds()
    lines = [f"Weekly schedule for {employee.get('full_name')} ({employee.get('employee_code')})", f"Week of {start.isoformat()} to {end.isoformat()}", ""]
    # Prefer Saturday-first display order.
    ordered = sorted(rows, key=lambda row: {6: 0, 0: 1, 1: 2, 2: 3, 3: 4, 4: 5, 5: 6}.get(int(row.get("weekday") or 0), 9))
    for row in ordered:
        try:
            weekday = int(row.get("weekday"))
        except (TypeError, ValueError):
            continue
        name = WEEKDAY_NAMES.get(weekday, f"Day {weekday}")
        if row.get("is_rest_day"):
            lines.append(f"{name}: Off")
        else:
            start_t = str(row.get("start_time") or "")[:5]
            end_t = str(row.get("end_time") or "")[:5]
            lines.append(f"{name}: {start_t}–{end_t}")
    body = "\n".join(lines) + "\n\nOpen Schedules in the HR system for the live roster and any swaps.\n"
    result = send_email(
        "weekly_schedule",
        to_email,
        f"Weekly schedule · {employee.get('full_name')}",
        body,
        related_entity_type="weekly_schedules",
        related_entity_id=target_id,
        metadata={"week_start": start.isoformat(), "week_end": end.isoformat()},
    )
    auth_id = str(getattr(user, "auth_user_id", "") or "")
    if UUID_RE.match(auth_id):
        notify_user(
            auth_id,
            "schedule_alert",
            "Weekly schedule emailed",
            f"Schedule for {start.isoformat()}–{end.isoformat()} was sent to {to_email}.",
            f"schedule-email-{target_id}-{start.isoformat()}",
            employee_id=target_id,
            entity_type="weekly_schedules",
            entity_id=target_id,
        )
    return {**result, "to_email": to_email, "week_start": start.isoformat(), "week_end": end.isoformat()}
