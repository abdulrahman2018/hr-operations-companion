"""Read the shared HR records from Supabase.

The service-role key stays in this process. These calls do not insert, update, or delete rows.
"""

import re
from datetime import date, datetime, timedelta
from urllib.parse import quote

from flask import current_app, g, request, session

from app.constants import ADMIN_ROLES
from app.services.errors import ServiceError
from app.services.supabase_api import supabase_configured, supabase_request
from app.utils.timeutil import local_today
from app.utils.validators import UUID_RE

PERSONAL_FIELDS = (
    "address",
    "gender",
    "date_of_birth",
    "nationality",
    "external_ref",
    "emergency_contact_name",
    "emergency_contact_phone",
    "emergency_contact_relationship",
    "salary",
    "basic_salary",
    "kpi_amount",
    "national_id",
    "bank_account",
    "bank_name",
    "iban",
)
_SAFE_SEARCH = re.compile(r"^[\w\s@.'-]{1,100}$", re.UNICODE)


def using_remote():
    return supabase_configured() and not current_app.config.get("TESTING")


def _user():
    return getattr(g, "current_user", None)


def own_employee_id():
    user = _user()
    if user is None:
        return None
    return getattr(user, "remote_employee_id", None) or None


def own_basic_salary():
    employee_id = own_employee_id()
    if not employee_id or not using_remote():
        return None
    rows = _rows("/rest/v1/employees?select=basic_salary&id=eq." + quote(str(employee_id), safe=""))
    if not rows or rows[0].get("basic_salary") in (None, ""):
        return None
    return _number(rows[0].get("basic_salary"))


def own_bp_id():
    employee_id = own_employee_id()
    if not employee_id or not using_remote():
        return None
    rows = _rows("/rest/v1/employees?select=external_bp_id&id=eq." + quote(str(employee_id), safe=""))
    if not rows:
        return None
    return rows[0].get("external_bp_id") or None


def own_team_leader_id():
    """The team used for authorization on this request.

    A provisioned team leader is read from the shared directory again. The id
    stored in the session at sign-in is not reused after a team change.
    """
    user = _user()
    if user is None:
        return None
    if user.role != "team_leader" or not using_remote():
        return getattr(user, "remote_team_leader_id", None) or None
    if getattr(g, "_team_scope_ready", False):
        return g._team_scope_id or None
    leader_id = _directory_team_leader_id()
    g._team_scope_ready = True
    g._team_scope_id = leader_id or ""
    user.remote_team_leader_id = leader_id
    session["remote_team_leader_id"] = leader_id
    return leader_id


def _directory_team_leader_id():
    auth_id = str(session.get("auth_user_id") or "").strip()
    if not UUID_RE.match(auth_id):
        return None
    rows = _rows(
        "/rest/v1/login_accounts?select=team_leader_id,employees(team_leader_id)&auth_user_id=eq."
        + quote(auth_id, safe="")
    )
    if not rows:
        return None
    row = rows[0]
    employee = row.get("employees") or {}
    leader_id = row.get("team_leader_id")
    if not leader_id and isinstance(employee, dict):
        leader_id = employee.get("team_leader_id")
    if leader_id and UUID_RE.match(str(leader_id)):
        return str(leader_id)
    return None


def _rows(path):
    _status, rows = supabase_request("GET", path)
    if not isinstance(rows, list):
        raise ServiceError("The shared HR records could not be read.", 503)
    return rows


def _count(path):
    _status, _rows, headers = supabase_request(
        "GET",
        path,
        extra_headers={"Prefer": "count=exact", "Range": "0-0"},
        return_headers=True,
    )
    total = headers.get("Content-Range", "*/0").split("/")[-1]
    return int(total) if total.isdigit() else 0


def _page_bounds():
    page = max(request.args.get("page", 1, type=int) or 1, 1)
    per_page = min(max(request.args.get("per_page", 10, type=int) or 10, 1), 100)
    start = (page - 1) * per_page
    return page, per_page, start, start + per_page - 1


def _paged(path):
    page, per_page, start, end = _page_bounds()
    _status, rows, headers = supabase_request(
        "GET",
        path,
        extra_headers={"Prefer": "count=exact", "Range": f"{start}-{end}"},
        return_headers=True,
    )
    if not isinstance(rows, list):
        raise ServiceError("The shared HR records could not be read.", 503)
    total_text = headers.get("Content-Range", "*/0").split("/")[-1]
    total = int(total_text) if total_text.isdigit() else len(rows)
    pages = (total + per_page - 1) // per_page if total else 0
    return {"items": rows, "page": page, "per_page": per_page, "total": total, "pages": pages}


def _scope(column="id"):
    user = _user()
    if user is None or user.role in ADMIN_ROLES:
        return ""
    if user.role == "team_leader":
        leader_id = own_team_leader_id()
        if not leader_id:
            return "&id=eq.00000000-0000-0000-0000-000000000000"
        return f"&{column}=eq.{quote(str(leader_id), safe='')}"
    employee_id = own_employee_id()
    if not employee_id:
        return "&id=eq.00000000-0000-0000-0000-000000000000"
    field = "id" if column == "id" else column
    return f"&{field}=eq.{quote(str(employee_id), safe='')}"


def _truthy(value):
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in ("1", "true", "yes", "on")


def _leave_service_fields(data):
    try:
        years = float(data.get("previous_service_years") or 0)
    except (TypeError, ValueError):
        years = 0
    years = max(0, min(years, 60))
    return {
        "previous_service_years": years,
        "previous_service_verified": _truthy(data.get("previous_service_verified")),
        "has_disability": _truthy(data.get("has_disability")),
        "short_stature": _truthy(data.get("short_stature")),
        "hazardous_work": _truthy(data.get("hazardous_work")),
    }


def _employee_dict(row, include_sensitive):
    leader = row.get("team_leaders") or {}
    department = row.get("departments") or {}
    data = {
        "id": row.get("id"),
        "employee_code": row.get("employee_code"),
        "full_name": row.get("full_name"),
        "photo_path": row.get("photo_path"),
        "email": row.get("email"),
        "phone": row.get("phone"),
        "address": row.get("address"),
        "gender": row.get("gender"),
        "date_of_birth": row.get("date_of_birth"),
        "nationality": row.get("nationality"),
        "department_id": row.get("department_id"),
        "department_name": department.get("name") if isinstance(department, dict) else None,
        "team_leader_id": row.get("team_leader_id"),
        "team_leader_name": leader.get("name") if isinstance(leader, dict) else None,
        "job_title": row.get("job_title"),
        "employment_type": row.get("employment_type"),
        "joining_date": row.get("joining_date"),
        "employment_status": row.get("status") or "active",
        "source_status": None,
        "external_ref": row.get("external_bp_id"),
        "emergency_contact_name": row.get("emergency_contact_name"),
        "emergency_contact_phone": row.get("emergency_contact_phone"),
        "emergency_contact_relationship": row.get("emergency_contact_relationship"),
        "previous_service_years": float(row.get("previous_service_years") or 0),
        "previous_service_verified": bool(row.get("previous_service_verified")),
        "has_disability": bool(row.get("has_disability")),
        "short_stature": bool(row.get("short_stature")),
        "hazardous_work": bool(row.get("hazardous_work")),
        "has_account": bool(row.get("user_id")),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
        "row_version": int(row.get("row_version") or 1),
        "team_leader_changes": [],
        "team_leader_history": [],
    }
    if include_sensitive:
        data["salary"] = _number(row.get("basic_salary"))
    user = _user()
    if user is not None and user.role == "team_leader":
        if str(row.get("id")) != str(own_employee_id() or ""):
            for field in PERSONAL_FIELDS:
                data.pop(field, None)
        else:
            data.pop("salary", None)
            data.pop("basic_salary", None)
        return _scrub(data)
    return data


def _scrub(value):
    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            if str(key).lower() in PERSONAL_FIELDS:
                continue
            cleaned[key] = _scrub(item)
        return cleaned
    if isinstance(value, list):
        return [_scrub(item) for item in value]
    return value


def _empty_page(source):
    page, per_page, _start, _end = _page_bounds()
    return {"items": [], "page": page, "per_page": per_page, "total": 0, "pages": 0, "source": source}


def _uuid_filter(args, key):
    value = str(args.get(key) or "").strip()
    if not value:
        return None
    if not UUID_RE.match(value):
        return False
    return value


def _number(value):
    if value is None or value == "":
        return 0
    return float(value)


def list_employees(args, include_sensitive):
    user = _user()
    if user is not None and user.role == "employee":
        raise ServiceError("You do not have permission to view the employee directory.", 403)
    department_id = _uuid_filter(args, "department_id")
    leader_filter = _uuid_filter(args, "team_leader_id")
    if department_id is False or leader_filter is False:
        return _empty_page("supabase")
    filters = ["select=*,team_leaders(name),departments!employees_department_id_fkey(name)"]
    search = str(args.get("search") or "").strip()[:100]
    if search and not _SAFE_SEARCH.match(search):
        return _empty_page("supabase")
    if search:
        safe = quote(f"*{search}*", safe="")
        filters.append(
            f"or=(full_name.ilike.{safe},employee_code.ilike.{safe},email.ilike.{safe},phone.ilike.{safe},job_title.ilike.{safe})"
        )
    status = str(args.get("status") or "").strip()
    if status in ("active", "inactive"):
        filters.append(f"status=eq.{status}")
    if department_id:
        filters.append("department_id=eq." + quote(department_id, safe=""))
    if leader_filter:
        filters.append("team_leader_id=eq." + quote(leader_filter, safe=""))
    order = "desc" if str(args.get("order") or "") == "desc" else "asc"
    sort = {"code": "employee_code", "joining_date": "joining_date", "created_at": "created_at"}.get(
        str(args.get("sort") or ""), "full_name"
    )
    filters.append(f"order={sort}.{order}")
    scope = _scope("id")
    if user is not None and user.role == "team_leader":
        scope = _scope("team_leader_id")
    page = _paged("/rest/v1/employees?" + "&".join(filters) + scope)
    rows = page["items"]
    if user is not None and user.role == "team_leader":
        leader_id = str(own_team_leader_id() or "")
        kept = [row for row in rows if str(row.get("team_leader_id") or "") == leader_id and leader_id]
        if len(kept) != len(rows):
            page["total"] = len(kept)
            page["pages"] = 1 if kept else 0
        rows = kept
    page["items"] = [_employee_dict(row, include_sensitive) for row in rows]
    page["source"] = "supabase"
    return page


def get_employee(employee_id, include_sensitive):
    from app.services.remote_identity import resolve_employee_uuid

    employee_id = resolve_employee_uuid(employee_id)
    user = _user()
    if user and user.role not in ADMIN_ROLES:
        allowed = own_employee_id()
        if user.role == "team_leader":
            rows = _rows(
                "/rest/v1/employees?select=id&team_leader_id=eq."
                + quote(str(own_team_leader_id() or ""), safe="")
            )
            allowed_ids = {row["id"] for row in rows}
            if employee_id not in allowed_ids and employee_id != own_employee_id():
                raise ServiceError("Employee not found.", 404)
        elif employee_id != allowed:
            raise ServiceError("Employee not found.", 404)
    rows = _rows(
        "/rest/v1/employees?select=*,team_leaders(name),departments!employees_department_id_fkey(name)&id=eq."
        + quote(str(employee_id), safe="")
    )
    if not rows:
        raise ServiceError("Employee not found.", 404)
    payload = _employee_dict(rows[0], include_sensitive)
    if user and user.role in ADMIN_ROLES and include_sensitive:
        from app.services.temp_passwords import account_security

        payload["account_security"] = account_security(employee_id)
    return payload


def list_shared_departments(active_only=False):
    """Return shared departments with live employee counts from Supabase."""
    rows = _rows(
        "/rest/v1/departments?select=id,name,department_code,description,is_active,manager_employee_id"
        "&order=name.asc"
    )
    counted = _rows("/rest/v1/employees?select=department_id")
    counts = {}
    for item in counted:
        department_id = item.get("department_id")
        if department_id:
            counts[department_id] = counts.get(department_id, 0) + 1
    departments = []
    for row in rows:
        active = row.get("is_active") is not False
        if active_only and not active:
            continue
        departments.append(
            {
                "id": row["id"],
                "name": row.get("name"),
                "department_code": row.get("department_code") or "",
                "description": row.get("description"),
                "is_active": active,
                "manager_id": row.get("manager_employee_id"),
                "manager_name": None,
                "employee_count": int(counts.get(row["id"], 0)),
                "source": "supabase",
            }
        )
    return departments


def _assert_shared_department_id(department_id, *, allow_blank=True):
    value = str(department_id or "").strip()
    if not value:
        if allow_blank:
            return None
        raise ServiceError("Department not found.", 422, {"department_id": "Department not found."})
    if not UUID_RE.match(value):
        raise ServiceError("Department not found.", 422, {"department_id": "Department not found."})
    rows = _rows("/rest/v1/departments?select=id,is_active&id=eq." + quote(value, safe=""))
    if not rows:
        raise ServiceError("Department not found.", 422, {"department_id": "Department not found."})
    if rows[0].get("is_active") is False:
        raise ServiceError(
            "Please correct the highlighted fields.",
            422,
            {"department_id": "Choose an active department."},
        )
    return rows[0]["id"]


def update_shared_department(department_id, data):
    user = _user()
    if user is None or user.role not in ADMIN_ROLES:
        raise ServiceError("You do not have permission to manage departments.", 403)
    if not UUID_RE.match(str(department_id)):
        raise ServiceError("Department not found.", 404)
    name = str((data or {}).get("name") or "").strip()
    if len(name) < 2 or len(name) > 80:
        raise ServiceError(
            "Please correct the highlighted fields.",
            422,
            {"name": "Enter a department name of 2 to 80 characters."},
        )
    description = str((data or {}).get("description") or "").strip() or None
    if description and len(description) > 500:
        raise ServiceError(
            "Please correct the highlighted fields.",
            422,
            {"description": "Description must be 500 characters or fewer."},
        )
    payload = {"name": name, "description": description}
    if "is_active" in (data or {}):
        payload["is_active"] = str(data.get("is_active")).lower() not in ("false", "0", "no")
    code = str((data or {}).get("department_code") or "").strip()
    if code:
        if len(code) > 40:
            raise ServiceError(
                "Please correct the highlighted fields.",
                422,
                {"department_code": "Department code must be 40 characters or fewer."},
            )
        payload["department_code"] = code
    manager_id = str((data or {}).get("manager_id") or "").strip() or None
    if manager_id:
        if not UUID_RE.match(manager_id):
            raise ServiceError(
                "Please correct the highlighted fields.",
                422,
                {"manager_id": "Manager not found."},
            )
        manager = _rows("/rest/v1/employees?select=id,status&id=eq." + quote(manager_id, safe=""))
        if not manager or manager[0].get("status") != "active":
            raise ServiceError(
                "Please correct the highlighted fields.",
                422,
                {"manager_id": "Choose an active employee as the manager."},
            )
        payload["manager_employee_id"] = manager_id
    elif "manager_id" in (data or {}):
        payload["manager_employee_id"] = None
    _status, rows = supabase_request(
        "PATCH",
        "/rest/v1/departments?id=eq." + quote(str(department_id), safe=""),
        payload,
        {"Prefer": "return=representation"},
    )
    if not rows:
        raise ServiceError("Department not found.", 404)
    row = rows[0]
    counted = _rows(
        "/rest/v1/employees?select=id&department_id=eq." + quote(str(department_id), safe="")
    )
    return {
        "id": row.get("id"),
        "name": row.get("name"),
        "department_code": row.get("department_code") or "",
        "description": row.get("description"),
        "is_active": row.get("is_active") is not False,
        "manager_id": row.get("manager_employee_id"),
        "manager_name": None,
        "employee_count": len(counted),
        "source": "supabase",
    }


def delete_shared_department(department_id):
    user = _user()
    if user is None or user.role not in ADMIN_ROLES:
        raise ServiceError("You do not have permission to manage departments.", 403)
    if not UUID_RE.match(str(department_id)):
        raise ServiceError("Department not found.", 404)
    existing = _rows("/rest/v1/departments?select=id,name&id=eq." + quote(str(department_id), safe=""))
    if not existing:
        raise ServiceError("Department not found.", 404)
    assigned = _rows(
        "/rest/v1/employees?select=id&department_id=eq." + quote(str(department_id), safe="")
    )
    if assigned:
        raise ServiceError(
            "Reassign or remove this department's employees before deleting it.",
            409,
        )
    supabase_request("DELETE", "/rest/v1/departments?id=eq." + quote(str(department_id), safe=""))
    return {"message": "Department deleted."}


def assign_shared_department(employee_id, department_id):
    user = _user()
    if user is None or user.role not in ADMIN_ROLES:
        raise ServiceError("You do not have permission to assign departments.", 403)
    if not UUID_RE.match(str(employee_id)):
        raise ServiceError("Employee not found.", 404)
    current = _rows("/rest/v1/employees?select=id&id=eq." + quote(str(employee_id), safe=""))
    if not current:
        raise ServiceError("Employee not found.", 404)
    resolved = _assert_shared_department_id(department_id, allow_blank=True)
    _status, rows = supabase_request(
        "PATCH",
        "/rest/v1/employees?id=eq." + quote(str(employee_id), safe=""),
        {"department_id": resolved},
        {"Prefer": "return=representation"},
    )
    if not rows:
        raise ServiceError("Employee not found.", 404)
    refreshed = _rows(
        "/rest/v1/employees?select=*,team_leaders(name),departments!employees_department_id_fkey(name)&id=eq."
        + quote(str(employee_id), safe="")
    )
    return _employee_dict(refreshed[0] if refreshed else rows[0], include_sensitive=True)


def export_shared_employees(args, include_sensitive):
    """Build employee CSV rows from Supabase, including department names."""
    department_id = _uuid_filter(args, "department_id")
    leader_filter = _uuid_filter(args, "team_leader_id")
    if department_id is False or leader_filter is False:
        return []
    filters = ["select=*,team_leaders(name),departments!employees_department_id_fkey(name)"]
    search = str(args.get("search") or "").strip()[:100]
    if search and not _SAFE_SEARCH.match(search):
        return []
    if search:
        safe = quote(f"*{search}*", safe="")
        filters.append(
            f"or=(full_name.ilike.{safe},employee_code.ilike.{safe},email.ilike.{safe},phone.ilike.{safe},job_title.ilike.{safe})"
        )
    status = str(args.get("status") or "").strip()
    if status in ("active", "inactive"):
        filters.append(f"status=eq.{status}")
    if department_id:
        filters.append("department_id=eq." + quote(department_id, safe=""))
    if leader_filter:
        filters.append("team_leader_id=eq." + quote(leader_filter, safe=""))
    filters.append("order=full_name.asc")
    scope = _scope("id")
    user = _user()
    if user is not None and user.role == "team_leader":
        scope = _scope("team_leader_id")
    rows = _rows("/rest/v1/employees?" + "&".join(filters) + scope)
    if user is not None and user.role == "team_leader":
        leader_id = str(own_team_leader_id() or "")
        rows = [row for row in rows if str(row.get("team_leader_id") or "") == leader_id and leader_id]
    return [_employee_dict(row, include_sensitive) for row in rows]


def list_team_leaders():
    leaders = _rows("/rest/v1/team_leaders?select=id,name,is_active,phone,photo_path,created_at,updated_at&order=name.asc")
    user = _user()
    count_path = "/rest/v1/employees?select=team_leader_id"
    if user is not None and user.role == "team_leader":
        own = str(own_team_leader_id() or "")
        leaders = [row for row in leaders if str(row.get("id")) == own]
        count_path += "&team_leader_id=eq." + quote(own, safe="") if own else "&id=eq.00000000-0000-0000-0000-000000000000"
    counted = _rows(count_path)
    history_rows = _rows("/rest/v1/team_leader_history?select=previous_team_leader_id,new_team_leader_id&limit=5000")
    counts = {}
    history_counts = {}
    for row in counted:
        leader_id = row.get("team_leader_id")
        if leader_id:
            counts[leader_id] = counts.get(leader_id, 0) + 1
    for item in history_rows:
        for field in ("previous_team_leader_id", "new_team_leader_id"):
            leader_id = item.get(field)
            if leader_id:
                history_counts[leader_id] = history_counts.get(leader_id, 0) + 1
    return [
        {
            "id": row["id"],
            "name": row["name"],
            # Alias used by enrollment and some HR forms that expect full_name.
            "full_name": row["name"],
            "is_active": bool(row.get("is_active")),
            "phone": row.get("phone"),
            "photo_path": row.get("photo_path"),
            "created_at": row.get("created_at"),
            "updated_at": row.get("updated_at"),
            "agent_count": counts.get(row["id"], 0),
            "employee_count": counts.get(row["id"], 0),
            "history_count": history_counts.get(row["id"], 0),
        }
        for row in leaders
    ]


def _attendance_clock(value):
    """Normalize timestamptz / time values to HH:MM for the UI."""
    if not value:
        return None
    text = str(value)
    if "T" in text:
        text = text.split("T", 1)[1]
    text = text.split("+", 1)[0].split("Z", 1)[0]
    text = text[:5]
    return text or None


def _attendance_dict(row):
    employee = row.get("employees") or {}
    worked = row.get("worked_minutes")
    return {
        "id": row.get("id"),
        "employee_id": row.get("employee_id"),
        "employee_name": employee.get("full_name") if isinstance(employee, dict) else None,
        "employee_code": employee.get("employee_code") if isinstance(employee, dict) else None,
        "date": row.get("work_date"),
        "check_in": _attendance_clock(row.get("check_in")),
        "check_out": _attendance_clock(row.get("check_out")),
        "status": row.get("status"),
        "working_hours": round((worked or 0) / 60, 2),
        "notes": row.get("note"),
        "recorded_by": row.get("recorded_by"),
        "recorded_by_name": None,
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def list_attendance(_args):
    scope = _scope("employee_id")
    if _user() and _user().role == "team_leader":
        scope = _scope("employees.team_leader_id")
    page = _paged(
        "/rest/v1/attendance_records?select=*,employees(full_name,employee_code,team_leader_id)&order=work_date.desc"
        + scope
    )
    page["items"] = [_attendance_dict(row) for row in page["items"]]
    return page


def _leave_dict(row):
    employee = row.get("employees") or {}
    leave_type = row.get("leave_types") or {}
    start = row.get("start_date")
    end = row.get("end_date")
    return {
        "id": row.get("id"),
        "employee_id": row.get("employee_id"),
        "employee_name": employee.get("full_name") if isinstance(employee, dict) else None,
        "employee_photo_path": None,
        "employee_photo_updated_at": None,
        "department_name": None,
        "team_leader_name": None,
        "leave_type": leave_type.get("code") if isinstance(leave_type, dict) else None,
        "start_date": start,
        "end_date": end,
        "days": None,
        "calendar_days": None,
        "portion": "full",
        "hours": None,
        "status": row.get("status"),
        "approval_role": "hr_admin",
        "reviewed_by": row.get("decided_by"),
        "reviewer_name": None,
        "reviewer_photo_path": None,
        "reviewer_photo_updated_at": None,
        "reviewed_at": row.get("decided_at"),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
        "reason": row.get("reason"),
        "review_note": row.get("decision_note"),
    }


def list_leaves(_args):
    scope = _scope("employee_id")
    if _user() and _user().role == "team_leader":
        scope = _scope("employees.team_leader_id")
    page = _paged(
        "/rest/v1/leave_requests?select=*,employees(full_name,team_leader_id),leave_types(code)&order=created_at.desc"
        + scope
    )
    page["items"] = [_leave_dict(row) for row in page["items"]]
    return page


def list_payroll(_args):
    page = _paged(
        "/rest/v1/payroll_records?select=*,employees(full_name,employee_code),payroll_periods!payroll_records_payroll_period_id_fkey(year,month)&order=created_at.desc"
    )
    items = []
    for row in page["items"]:
        employee = row.get("employees") or {}
        period = row.get("payroll_periods") or {}
        items.append(
            {
                "id": row.get("id"),
                "employee_id": row.get("employee_id"),
                "employee_name": employee.get("full_name") if isinstance(employee, dict) else None,
                "employee_code": employee.get("employee_code") if isinstance(employee, dict) else None,
                "year": period.get("year") if isinstance(period, dict) else None,
                "month": period.get("month") if isinstance(period, dict) else None,
                "basic_salary": _number(row.get("basic_salary")),
                "allowances": _number(row.get("allowances")),
                "deductions": _number(row.get("other_deductions")),
                "gross_salary": _number(row.get("gross_salary")),
                "insurable_wage": _number(row.get("insurable_wage")),
                "employee_insurance": _number(row.get("employee_insurance")),
                "employer_insurance": _number(row.get("employer_insurance")),
                "income_tax": _number(row.get("income_tax")),
                "net_salary": _number(row.get("net_salary")),
                "payment_status": row.get("payment_status"),
                "payment_date": row.get("payment_date"),
                "lifecycle_status": row.get("lifecycle_status") or "draft",
                "accountant_approved": bool(
                    ((row.get("calculation_snapshot") or {}) if isinstance(row.get("calculation_snapshot"), dict) else {}).get(
                        "accountant_approved_at"
                    )
                ),
                "accountant_approved_at": (
                    ((row.get("calculation_snapshot") or {}) if isinstance(row.get("calculation_snapshot"), dict) else {}).get(
                        "accountant_approved_at"
                    )
                ),
                "notes": None,
                "created_by": row.get("created_by"),
                "created_by_name": None,
                "created_at": row.get("created_at"),
            }
        )
    page["items"] = items
    return page


def visible_hrids():
    """None means the signed-in person may see every weekly schedule."""
    user = _user()
    if not using_remote() or user is None or user.role in ADMIN_ROLES:
        return None
    if user.role == "team_leader":
        leader_id = own_team_leader_id()
        if not leader_id:
            return set()
        rows = _rows(
            "/rest/v1/employees?select=employee_code&team_leader_id=eq." + quote(str(leader_id), safe="")
        )
        return {str(row.get("employee_code") or "") for row in rows if row.get("employee_code")}
    # Agents can read their whole team's weekly roster (read-only) so they can
    # pick a teammate for day/off swaps. Writes stay blocked on the route.
    employee_id = own_employee_id()
    if not employee_id:
        return set()
    me = _rows("/rest/v1/employees?select=employee_code,team_leader_id&id=eq." + quote(str(employee_id), safe=""))
    if not me:
        return set()
    leader_id = me[0].get("team_leader_id")
    if not leader_id:
        code = me[0].get("employee_code")
        return {str(code)} if code else set()
    rows = _rows(
        "/rest/v1/employees?select=employee_code&team_leader_id=eq." + quote(str(leader_id), safe="")
    )
    return {str(row.get("employee_code") or "") for row in rows if row.get("employee_code")}


def _schedule_weekday(day):
    """Map a Python date to weekly_schedules.weekday (Sun=0 … Fri=5, Sat=6)."""
    return (day.weekday() + 1) % 7


def _parse_iso_date(value):
    if not value:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    text = str(value)[:10]
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _activity_is_important(action, entity_type):
    action = str(action or "").lower()
    entity = str(entity_type or "").lower().rstrip("s")
    if action in {"delete", "reject", "pay"} or "password" in action or "payment" in action:
        return True
    if entity in {"leave_request", "payroll_record", "attendance_record", "registration_request", "notification"}:
        return True
    if entity in {"employee", "team_leader"} and action in {"insert", "delete"}:
        return True
    return False


def _activity_where_to_look(entity_type):
    entity = str(entity_type or "").lower()
    mapping = {
        "leave_requests": "Open Leave from the left menu to review requests.",
        "leave_request": "Open Leave from the left menu to review requests.",
        "payroll_records": "Open Payroll from the left menu for payslips and payment sign-off.",
        "payroll_record": "Open Payroll from the left menu for payslips and payment sign-off.",
        "payroll_periods": "Open Payroll from the left menu for this month’s payroll period.",
        "attendance_records": "Open Attendance from the left menu for punches and lateness.",
        "attendance_record": "Open Attendance from the left menu for punches and lateness.",
        "employees": "Open Employees from the left menu for the full people directory.",
        "employee": "Open Employees from the left menu for the full people directory.",
        "team_leaders": "Open Team leaders from the left menu.",
        "team_leader": "Open Team leaders from the left menu.",
        "departments": "Open Departments from the left menu.",
        "department": "Open Departments from the left menu.",
        "weekly_schedules": "Open Schedules from the left menu for the weekly roster.",
        "weekly_schedule": "Open Schedules from the left menu for the weekly roster.",
        "registration_requests": "Open Users / registrations to approve new sign-ups.",
        "registration_request": "Open Users / registrations to approve new sign-ups.",
        "notifications": "Open the bell icon in the top bar for alerts.",
        "notification": "Open the bell icon in the top bar for alerts.",
    }
    return mapping.get(entity, "Open the matching page from the left menu for the full record.")


def _activity_age_days(created_at, today=None):
    day = _parse_iso_date(str(created_at or "")[:10])
    if not day:
        return 0
    base = today or local_today()
    return max(0, (base - day).days)


def _recent_activities(limit=40, employee_id=None):
    """Return dashboard activity from the last 14 days only."""
    today = local_today()
    since = (today - timedelta(days=14)).isoformat()
    cap = max(1, min(int(limit or 40), 80))
    path = (
        "/rest/v1/activity_logs?select=id,action,entity_type,entity_id,summary,metadata,actor_user_id,created_at"
        f"&created_at=gte.{since}T00:00:00Z&order=created_at.desc&limit={cap}"
    )
    if employee_id:
        path += "&entity_id=eq." + quote(str(employee_id), safe="")
    try:
        rows = _rows(path)
    except Exception:
        try:
            path = (
                "/rest/v1/dashboard_recent_activities?select=id,action,entity_type,entity_id,summary,metadata,actor_user_id,created_at,age_days"
                f"&order=created_at.desc&limit={cap}"
            )
            if employee_id:
                path += "&entity_id=eq." + quote(str(employee_id), safe="")
            rows = _rows(path)
        except Exception:
            return []
    actor_ids = sorted({row.get("actor_user_id") for row in rows if row.get("actor_user_id")})
    profiles = {}
    if actor_ids:
        try:
            quoted = ",".join(quote(str(item), safe="") for item in actor_ids)
            for profile in _rows(
                "/rest/v1/profiles?select=id,full_name,avatar_path,updated_at&id=in.(" + quoted + ")"
            ):
                profiles[profile["id"]] = profile
        except Exception:
            profiles = {}
    activities = []
    for row in rows:
        age_days = row.get("age_days")
        if age_days is None:
            age_days = _activity_age_days(row.get("created_at"), today)
        try:
            age_days = int(age_days)
        except (TypeError, ValueError):
            age_days = 0
        if age_days > 14:
            continue
        action = row.get("action") or ""
        entity_type = row.get("entity_type") or ""
        profile = profiles.get(row.get("actor_user_id")) or {}
        details = (row.get("summary") or "").strip() or f"{entity_type} {action}".strip()
        important = _activity_is_important(action, entity_type)
        activities.append(
            {
                "id": row.get("id"),
                "action": action,
                "entity_type": entity_type,
                "entity_id": row.get("entity_id"),
                "details": details,
                "created_at": row.get("created_at"),
                "age_days": age_days,
                "user_name": profile.get("full_name") or "System",
                "user_photo_path": profile.get("avatar_path"),
                "user_photo_updated_at": profile.get("updated_at"),
                "important": important,
                "where_to_look": _activity_where_to_look(entity_type),
            }
        )
    return activities


def _approved_leave_on(day, leave_rows):
    matched = set()
    for leave in leave_rows:
        start = _parse_iso_date(leave.get("start_date"))
        end = _parse_iso_date(leave.get("end_date"))
        if start and end and start <= day <= end:
            emp = leave.get("employee_id")
            if emp:
                matched.add(emp)
    return matched


def _attendance_day_bucket(day, attendance_by_day, leave_ids, scheduled_ids):
    rows = attendance_by_day.get(day.isoformat(), [])
    present = late = half = absent = 0
    seen = set()
    for row in rows:
        emp = row.get("employee_id")
        if emp:
            seen.add(emp)
        status = str(row.get("status") or "").lower()
        if status == "late" or (row.get("late_minutes") or 0) > 0:
            late += 1
        elif status == "half_day":
            half += 1
        elif status == "absent":
            absent += 1
        elif status in {"present", "working"} or row.get("check_in"):
            present += 1
        else:
            present += 1
    on_leave = 0
    for emp in leave_ids:
        if emp in seen:
            continue
        on_leave += 1
    for emp in scheduled_ids:
        if emp in seen or emp in leave_ids:
            continue
        absent += 1
    return {
        "date": day.isoformat(),
        "present": present,
        "late": late,
        "half_day": half,
        "on_leave": on_leave,
        "absent": absent,
    }


def organization_dashboard():
    today = local_today()
    employees = _rows(
        "/rest/v1/employees?select=id,full_name,employee_code,status,team_leader_id,department_id,created_at,photo_path"
        "&order=created_at.desc"
    )
    leaders = _rows("/rest/v1/team_leaders?select=id,name")
    departments = _rows("/rest/v1/departments?select=id,name")
    leader_names = {row["id"]: row["name"] for row in leaders}
    department_names = {row["id"]: row["name"] for row in departments}
    leader_counts = {}
    department_counts = {}
    unassigned_departments = 0
    for row in employees:
        leader_id = row.get("team_leader_id")
        leader_label = leader_names.get(leader_id, "Unassigned")
        leader_counts[leader_label] = leader_counts.get(leader_label, 0) + 1
        department_id = row.get("department_id")
        if not department_id:
            unassigned_departments += 1
            continue
        department_label = department_names.get(department_id, "Unknown")
        department_counts[department_label] = department_counts.get(department_label, 0) + 1
    department_distribution = [
        {"department": name, "count": count}
        for name, count in sorted(department_counts.items(), key=lambda item: (-item[1], item[0]))
    ]
    if unassigned_departments:
        department_distribution.append({"department": "Unassigned", "count": unassigned_departments})

    active_employees = [row for row in employees if row.get("status") == "active"]
    active_ids = {row["id"] for row in active_employees}
    active = len(active_employees)
    window_start = today - timedelta(days=6)

    try:
        attendance_rows = _rows(
            "/rest/v1/attendance_records?select=employee_id,work_date,status,late_minutes,overtime_minutes,check_in,check_out"
            f"&work_date=gte.{window_start.isoformat()}&work_date=lte.{today.isoformat()}&order=work_date.asc"
        )
    except Exception:
        attendance_rows = []
    attendance_by_day = {}
    for row in attendance_rows:
        day_key = str(row.get("work_date") or "")[:10]
        attendance_by_day.setdefault(day_key, []).append(row)

    leave_path = (
        "/rest/v1/leave_requests?select=id,employee_id,start_date,end_date,status"
        f"&status=eq.approved&start_date=lte.{today.isoformat()}&end_date=gte.{window_start.isoformat()}"
    )
    try:
        leave_rows = _rows(leave_path)
    except Exception:
        leave_rows = []

    try:
        schedule_rows = _rows(
            "/rest/v1/weekly_schedules?select=employee_id,weekday,is_rest_day"
            "&or=(effective_to.is.null,effective_to.gte." + today.isoformat() + ")"
        )
    except Exception:
        schedule_rows = []
    scheduled_by_weekday = {index: set() for index in range(7)}
    for row in schedule_rows:
        emp = row.get("employee_id")
        if not emp or emp not in active_ids:
            continue
        if row.get("is_rest_day"):
            continue
        try:
            weekday = int(row.get("weekday"))
        except (TypeError, ValueError):
            continue
        if weekday in scheduled_by_weekday:
            scheduled_by_weekday[weekday].add(emp)

    overview = []
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        leave_ids = _approved_leave_on(day, leave_rows) & active_ids
        scheduled_ids = scheduled_by_weekday.get(_schedule_weekday(day), set())
        overview.append(_attendance_day_bucket(day, attendance_by_day, leave_ids, scheduled_ids))

    today_key = today.isoformat()
    today_attendance = attendance_by_day.get(today_key, [])
    today_leave_ids = _approved_leave_on(today, leave_rows) & active_ids
    today_scheduled = scheduled_by_weekday.get(_schedule_weekday(today), set())
    checked_in_ids = {
        row.get("employee_id")
        for row in today_attendance
        if row.get("employee_id") and (row.get("check_in") or str(row.get("status") or "").lower() in {"present", "late", "half_day", "working"})
    }
    late_today = sum(
        1
        for row in today_attendance
        if str(row.get("status") or "").lower() == "late" or (row.get("late_minutes") or 0) > 0
    )
    working_now = sum(1 for row in today_attendance if row.get("check_in") and not row.get("check_out"))
    absent_today = sum(
        1
        for emp in today_scheduled
        if emp not in checked_in_ids and emp not in today_leave_ids
    ) + sum(1 for row in today_attendance if str(row.get("status") or "").lower() == "absent")
    on_leave_today = sum(1 for emp in today_leave_ids if emp not in checked_in_ids)
    attendance_expected = len(today_scheduled - today_leave_ids) or len(checked_in_ids)
    attendance_attended = len(checked_in_ids)
    attendance_percentage = (
        None if attendance_expected == 0 else round(attendance_attended * 100 / attendance_expected, 1)
    )

    month_start = today.replace(day=1).isoformat()
    try:
        month_attendance = _rows(
            "/rest/v1/attendance_records?select=overtime_minutes"
            f"&work_date=gte.{month_start}&work_date=lte.{today.isoformat()}"
        )
        overtime_hours = round(sum(int(row.get("overtime_minutes") or 0) for row in month_attendance) / 60, 2)
    except Exception:
        overtime_hours = 0

    monthly_payroll = 0
    try:
        periods = _rows(
            "/rest/v1/payroll_periods?select=id"
            f"&year=eq.{today.year}&month=eq.{today.month}&limit=1"
        )
        if periods:
            pays = _rows(
                "/rest/v1/payroll_records?select=net_salary"
                "&payroll_period_id=eq." + quote(str(periods[0]["id"]), safe="")
            )
            monthly_payroll = round(sum(_number(row.get("net_salary")) or 0 for row in pays), 2)
    except Exception:
        monthly_payroll = 0

    from app.services.remote_payroll import payment_board as remote_payment_board

    try:
        payments = remote_payment_board(limit=25)
    except Exception:
        payments = {"pending_payments": 0, "paid_payments": 0, "items": []}
    compensation_board = {"employees": [], "due_count": 0, "total_compensation_minutes": 0, "as_of": None}
    today_roster = []
    try:
        from app.services.remote_attendance import admin_compensation_today

        compensation_board = admin_compensation_today()
        for row in compensation_board.get("employees") or []:
            balance = row.get("balance") or {}
            if not row.get("checked_in") and not (balance.get("remaining_compensation_minutes") or 0):
                continue
            state = None
            if row.get("status") == "late" or (balance.get("late_minutes") or 0) > 0:
                state = "working_late" if balance.get("open") else "late"
            elif balance.get("open"):
                state = "working"
            elif row.get("checked_in"):
                state = row.get("status") or "present"
            today_roster.append(
                {
                    "employee_id": row["employee_id"],
                    "employee_name": row.get("employee_name"),
                    "employee_code": row.get("employee_code"),
                    "state": state,
                    "check_in": None,
                    "compensation_minutes": row.get("compensation_minutes") or 0,
                    "overtime_minutes": balance.get("overtime_minutes") or 0,
                    "morning_overtime_minutes": balance.get("morning_overtime_minutes") or 0,
                    "night_overtime_minutes": balance.get("night_overtime_minutes") or 0,
                    "balance": balance,
                }
            )
        if compensation_board.get("employees"):
            late_today = max(
                late_today,
                sum(1 for row in (compensation_board.get("employees") or []) if (row.get("balance") or {}).get("late_minutes")),
            )
            working_now = max(
                working_now,
                sum(1 for row in (compensation_board.get("employees") or []) if (row.get("balance") or {}).get("open")),
            )
            attendance_attended = max(
                attendance_attended,
                sum(1 for row in (compensation_board.get("employees") or []) if row.get("checked_in")),
            )
            if attendance_expected:
                attendance_percentage = round(attendance_attended * 100 / attendance_expected, 1)
    except Exception:
        compensation_board = {"employees": [], "due_count": 0, "total_compensation_minutes": 0, "as_of": None}
        today_roster = []

    return {
        "scope": "organization",
        "total_employees": len(employees),
        "active_employees": active,
        "inactive_employees": len(employees) - active,
        "present_today": attendance_attended,
        "absent_today": absent_today,
        "late_today": late_today,
        "working_now": working_now,
        "on_leave_today": on_leave_today,
        "attendance_percentage": attendance_percentage,
        "attendance_attended": attendance_attended,
        "attendance_expected": attendance_expected,
        "overtime_hours": overtime_hours,
        "monthly_payroll": monthly_payroll,
        "payroll_month": f"{today.year:04d}-{today.month:02d}",
        "pending_payments": payments.get("pending_payments") or 0,
        "paid_payments": payments.get("paid_payments") or 0,
        "payment_board": payments.get("items") or [],
        "pending_leaves": _count("/rest/v1/leave_requests?select=id&status=eq.pending"),
        "today_roster": today_roster,
        "compensation_board": compensation_board,
        "attendance_overview": overview,
        "department_distribution": department_distribution,
        "team_leader_distribution": [
            {"team_leader": name, "count": count} for name, count in sorted(leader_counts.items())
        ],
        "recent_activities": _recent_activities(40),
        "recent_employees": [_employee_dict(row, False) for row in employees[:5]],
        "live": True,
    }


def personal_dashboard():
    employee_id = own_employee_id()
    if not employee_id:
        return {
            "scope": "personal",
            "linked": False,
            "employee": None,
            "today_attendance": None,
            "on_leave_today": False,
            "pending_leaves": 0,
            "approved_leave_days": 0,
            "upcoming_leave": None,
            "recent_activities": [],
        }
    employee = get_employee(employee_id, include_sensitive=False)
    pending = _count(
        "/rest/v1/leave_requests?select=id&status=eq.pending&employee_id=eq." + quote(str(employee_id), safe="")
    )
    latest_payment = None
    try:
        from app.services.remote_payroll import list_my_payslips

        slips = list_my_payslips().get("items") or []
        latest_payment = slips[0] if slips else None
    except Exception:
        latest_payment = None
    from app.services.remote_attendance import today_status as remote_today_status

    today_state = remote_today_status()
    return {
        "scope": "personal",
        "linked": True,
        "employee": employee,
        "today_attendance": today_state.get("attendance"),
        "on_leave_today": bool(today_state.get("on_leave")) and not today_state.get("attendance"),
        "pending_leaves": pending,
        "approved_leave_days": 0,
        "upcoming_leave": None,
        "latest_payslip": latest_payment,
        "payroll_status": (latest_payment or {}).get("lifecycle_status"),
        "payment_status": (latest_payment or {}).get("payment_status"),
        "compensation_minutes": today_state.get("compensation_minutes") or 0,
        "balance": today_state.get("balance"),
        "can_check_in": today_state.get("can_check_in"),
        "can_check_out": today_state.get("can_check_out"),
        "recent_activities": _recent_activities(10, employee_id=employee_id),
        "live": True,
    }


def manager_desk():
    user = _user()
    if user and user.role in ADMIN_ROLES:
        team = [
            _employee_dict(row, False)
            for row in _rows(
                "/rest/v1/employees?select=*,team_leaders(name)&status=eq.active&order=full_name.asc&limit=100"
            )
        ]
        pending = [
            _leave_dict(row)
            for row in _rows(
                "/rest/v1/leave_requests?select=*,employees(full_name),leave_types(code)&status=eq.pending&limit=100"
            )
        ]
        return {"team": team, "pending_leaves": pending, "pending_expenses": []}
    leader_id = own_team_leader_id()
    team = []
    if leader_id:
        team = [
            _employee_dict(row, False)
            for row in _rows(
                "/rest/v1/employees?select=*,team_leaders(name)&team_leader_id=eq."
                + quote(str(leader_id), safe="")
                + "&status=eq.active&order=full_name.asc"
            )
        ]
    team_ids = [person["id"] for person in team]
    pending = []
    if team_ids:
        quoted = ",".join(team_ids)
        pending = [
            _leave_dict(row)
            for row in _rows(
                "/rest/v1/leave_requests?select=*,employees(full_name),leave_types(code)&status=eq.pending&employee_id=in.("
                + quoted
                + ")"
            )
        ]
    return {"team": team, "pending_leaves": pending, "pending_expenses": []}


def overlay_user(payload):
    employee_id = own_employee_id()
    if not employee_id:
        return payload
    rows = _rows(
        "/rest/v1/employees?select=id,full_name,employee_code,photo_path,updated_at&id=eq."
        + quote(str(employee_id), safe="")
    )
    if not rows:
        return payload
    row = rows[0]
    payload["employee_id"] = row["id"]
    payload["employee_name"] = row.get("full_name")
    payload["employee_code"] = row.get("employee_code")
    payload["photo_path"] = row.get("photo_path")
    payload["photo_updated_at"] = row.get("updated_at")
    payload["must_link_employee"] = False
    return payload


def _photo_upload(file_storage, person_id, folder="employees"):
    if file_storage is None or not getattr(file_storage, "filename", ""):
        return None
    content_type = (file_storage.mimetype or "").lower()
    extensions = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
    if content_type not in extensions:
        raise ServiceError("Choose a JPG, PNG, or WebP image.", 422, {"photo": "Only JPG, PNG, and WebP images are supported."})
    payload = file_storage.read(5 * 1024 * 1024 + 1)
    if not payload or len(payload) > 5 * 1024 * 1024:
        raise ServiceError("The photo must be smaller than 5 MB.", 422, {"photo": "Maximum photo size is 5 MB."})
    import uuid
    from app.services.supabase_api import supabase_storage_request

    object_path = f"{folder}/{person_id}/{uuid.uuid4().hex}.{extensions[content_type]}"
    supabase_storage_request("POST", object_path, payload, content_type)
    return object_path


def create_employee(data, photo_file=None):
    user = _user()
    if user is None or user.role not in (*ADMIN_ROLES, "team_leader"):
        raise ServiceError("You do not have permission to create shared employee records.", 403)
    from app.services.supabase_api import supabase_request

    team_leader_id = str(data.get("team_leader_id") or "").strip()
    if user.role == "team_leader":
        own_leader = str(own_team_leader_id() or "").strip()
        if not own_leader:
            raise ServiceError("Your account is not linked to a team leader record.", 403)
        team_leader_id = own_leader
    if not UUID_RE.match(team_leader_id):
        raise ServiceError("Choose a valid team leader.", 422, {"team_leader_id": "Choose an active team leader."})
    leader = _rows("/rest/v1/team_leaders?select=id,is_active&id=eq." + quote(team_leader_id, safe=""))
    if not leader or not leader[0].get("is_active"):
        raise ServiceError("Choose an active team leader.", 422, {"team_leader_id": "Choose an active team leader."})
    department_id = _assert_shared_department_id(data.get("department_id"), allow_blank=True)
    salary_value = 0 if user.role == "team_leader" else float(data.get("salary") or 0)
    payload = {
        "full_name": str(data.get("full_name") or "").strip(),
        "email": str(data.get("email") or "").strip() or None,
        "phone": str(data.get("phone") or "").strip() or None,
        "address": str(data.get("address") or "").strip() or None,
        "gender": str(data.get("gender") or "").strip() or None,
        "date_of_birth": data.get("date_of_birth") or None,
        "nationality": str(data.get("nationality") or "").strip() or None,
        "department_id": department_id,
        "team_leader_id": team_leader_id,
        "job_title": str(data.get("job_title") or "").strip() or None,
        "employment_type": data.get("employment_type") or "full_time",
        "joining_date": data.get("joining_date") or None,
        "basic_salary": salary_value,
        "status": data.get("employment_status") or "active",
        "emergency_contact_name": str(data.get("emergency_contact_name") or "").strip() or None,
        "emergency_contact_phone": str(data.get("emergency_contact_phone") or "").strip() or None,
        "emergency_contact_relationship": str(data.get("emergency_contact_relationship") or "").strip() or None,
        "external_bp_id": str(data.get("external_ref") or "").strip() or None,
    }
    if user.role in ADMIN_ROLES:
        payload.update(_leave_service_fields(data))
    if not payload["full_name"]:
        raise ServiceError("Enter the employee's full name.", 422, {"full_name": "Full name is required."})
    if not payload["phone"] or len(payload["phone"]) > 30:
        raise ServiceError("Enter the employee's phone number.", 422, {"phone": "A valid phone number is required."})
    if photo_file is None:
        raise ServiceError("Add an employee photograph.", 422, {"photo": "A profile photograph is required for a new employee."})
    if not payload["joining_date"]:
        raise ServiceError("Enter the joining date.", 422, {"joining_date": "Joining date is required."})
    if not payload["job_title"]:
        raise ServiceError("Enter the job title.", 422, {"job_title": "Job title is required."})
    if payload["email"] and "@" not in payload["email"]:
        raise ServiceError("Enter a valid email.", 422, {"email": "Enter a valid email address."})
    reason = str(data.get("team_leader_reason") or "").strip()
    if user.role == "team_leader" and len(reason) < 3:
        reason = "Assigned to own team by team leader."
    if len(reason) < 3 or len(reason) > 500:
        raise ServiceError("Enter a reason for the team leader assignment.", 422,
                           {"team_leader_reason": "Enter a reason of 3 to 500 characters."})
    # hr_create_employee inserts core directory fields; leave entitlement factors are patched after create.
    leave_keys = {
        "previous_service_years",
        "previous_service_verified",
        "has_disability",
        "short_stature",
        "hazardous_work",
    }
    create_payload = {key: value for key, value in payload.items() if key not in leave_keys}
    status, rows = supabase_request("POST", "/rest/v1/rpc/hr_create_employee", {"p": create_payload})
    if not isinstance(rows, list) or not rows:
        raise ServiceError("Supabase did not return the created employee.", 502)
    row = rows[0]
    photo_path = None
    try:
        history_payload = {
            "employee_id": row["id"], "new_team_leader_id": team_leader_id,
            "reason": reason, "changed_by": session.get("auth_user_id") or None,
        }
        supabase_request("POST", "/rest/v1/team_leader_history", history_payload)
        patch = {}
        if user.role in ADMIN_ROLES:
            patch.update(_leave_service_fields(data))
        photo_path = _photo_upload(photo_file, row["id"]) if photo_file else None
        if photo_path:
            patch["photo_path"] = photo_path
        if patch:
            _status, updated = supabase_request(
                "PATCH", "/rest/v1/employees?id=eq." + quote(str(row["id"]), safe=""),
                patch, {"Prefer": "return=representation"}
            )
            if updated:
                row = updated[0]
    except Exception:
        # Roll back the just-created directory row if its mandatory photo could not be stored.
        try:
            supabase_request("DELETE", "/rest/v1/team_leader_history?employee_id=eq." + quote(str(row["id"]), safe=""))
            supabase_request("DELETE", "/rest/v1/employees?id=eq." + quote(str(row["id"]), safe=""))
            if photo_path:
                from app.services.supabase_api import supabase_storage_request
                supabase_storage_request("DELETE", photo_path)
        except Exception:
            pass
        raise
    result = _employee_dict(row, True)
    # Optional admin login + temporary password at create time.
    raw_password = data.get("password") if isinstance(data, dict) else None
    if user.role in ADMIN_ROLES and isinstance(raw_password, str) and raw_password.strip():
        from app.services.temp_passwords import _provision_login_with_temporary_password

        provisioned = _provision_login_with_temporary_password(result, password=raw_password.strip())
        result["issued_temporary_password"] = provisioned.get("temporary_password")
        result["must_change_password"] = True
        result["login_created"] = True
        result["account_security"] = {
            **(result.get("account_security") or {}),
            "has_login": True,
            "must_change_password": True,
        }
    return result


def reassign_employee_by_bp(data):
    """Find an employee by BP ID / HR ID and move them to another team leader in Supabase."""
    user = _user()
    if user is None or user.role not in ADMIN_ROLES:
        raise ServiceError("You do not have permission to change team leaders.", 403)
    if not isinstance(data, dict):
        raise ServiceError("Enter the BP ID, new team leader, and reason.", 400)
    bp_id = str(data.get("bp_id") or data.get("external_ref") or data.get("employee_code") or "").strip()
    if not bp_id or len(bp_id) > 80 or not re.match(r"^[\w.@+-]+$", bp_id):
        raise ServiceError("Enter a valid BP ID.", 422, {"bp_id": "Enter the employee's BP ID or HR ID."})
    team_leader_id = str(data.get("team_leader_id") or "").strip()
    if not UUID_RE.match(team_leader_id):
        raise ServiceError("Choose a valid team leader.", 422, {"team_leader_id": "Choose an active team leader."})
    reason = str(data.get("team_leader_reason") or "").strip()
    if len(reason) < 3 or len(reason) > 500:
        raise ServiceError(
            "Enter a reason for this team leader change.",
            422,
            {"team_leader_reason": "Enter a reason of 3 to 500 characters."},
        )
    safe = quote(bp_id, safe="")
    rows = _rows(
        "/rest/v1/employees?select=*,team_leaders(name),departments!employees_department_id_fkey(name)"
        f"&or=(external_bp_id.eq.{safe},employee_code.eq.{safe})&limit=2"
    )
    if not rows:
        raise ServiceError("No employee was found with this BP ID.", 404, {"bp_id": "No employee was found with this BP ID."})
    if len(rows) > 1:
        raise ServiceError(
            "More than one employee matches this BP ID. Use the exact shared BP ID.",
            409,
            {"bp_id": "More than one employee matches this BP ID."},
        )
    old = rows[0]
    employee_id = old.get("id")
    leader = _rows("/rest/v1/team_leaders?select=id,name,is_active&id=eq." + quote(team_leader_id, safe=""))
    if not leader or not leader[0].get("is_active"):
        raise ServiceError("Choose an active team leader.", 422, {"team_leader_id": "Choose an active team leader."})
    previous_leader_id = old.get("team_leader_id")
    changing = str(previous_leader_id or "") != team_leader_id
    payload = {
        "team_leader_id": team_leader_id,
        "updated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
    }
    _status, updated = supabase_request(
        "PATCH",
        "/rest/v1/employees?id=eq." + quote(str(employee_id), safe=""),
        payload,
        {"Prefer": "return=representation"},
    )
    if not updated:
        raise ServiceError("Supabase did not confirm the team leader change.", 502)
    if changing:
        supabase_request(
            "POST",
            "/rest/v1/team_leader_history",
            {
                "employee_id": employee_id,
                "previous_team_leader_id": previous_leader_id,
                "new_team_leader_id": team_leader_id,
                "reason": reason,
                "changed_by": session.get("auth_user_id") or None,
            },
        )
    result = _employee_dict(updated[0], include_sensitive=False)
    # Re-read with embeds for names after the patch (representation may omit joins).
    refreshed = _rows(
        "/rest/v1/employees?select=*,team_leaders(name),departments!employees_department_id_fkey(name)&id=eq."
        + quote(str(employee_id), safe="")
    )
    if refreshed:
        result = _employee_dict(refreshed[0], include_sensitive=False)
    result["reassigned"] = changing
    result["previous_team_leader_id"] = previous_leader_id
    result["bp_id"] = old.get("external_bp_id") or old.get("employee_code")
    return result


def update_employee(employee_id, data, photo_file=None):
    user = _user()
    if user is None or user.role not in (*ADMIN_ROLES, "team_leader"):
        raise ServiceError("You do not have permission to update employee records.", 403)
    if not UUID_RE.match(str(employee_id)):
        raise ServiceError("Invalid shared employee id.", 404)
    current = _rows("/rest/v1/employees?select=*&id=eq." + quote(str(employee_id), safe=""))
    if not current:
        raise ServiceError("Employee not found.", 404)
    old = current[0]
    if user.role == "team_leader":
        own_leader = str(own_team_leader_id() or "").strip()
        if not own_leader or str(old.get("team_leader_id") or "") != own_leader:
            raise ServiceError("Employee not found.", 404)
        team_leader_id = own_leader
    else:
        team_leader_id = str(data.get("team_leader_id") or old.get("team_leader_id") or "")
    if not UUID_RE.match(team_leader_id):
        raise ServiceError("Choose a valid team leader.", 422, {"team_leader_id": "Choose an active team leader."})
    leader = _rows("/rest/v1/team_leaders?select=id,is_active&id=eq." + quote(team_leader_id, safe=""))
    if not leader or not leader[0].get("is_active"):
        raise ServiceError("Choose an active team leader.", 422, {"team_leader_id": "Choose an active team leader."})
    changing_leader = str(old.get("team_leader_id")) != team_leader_id
    if user.role == "team_leader" and changing_leader:
        raise ServiceError("Team leaders can only manage people on their own team.", 403, {"team_leader_id": "You cannot move this person to another team."})
    reason = str(data.get("team_leader_reason") or "").strip()
    if changing_leader and (len(reason) < 3 or len(reason) > 500):
        raise ServiceError("Enter a reason for the team leader change.", 422,
                           {"team_leader_reason": "Enter a reason of 3 to 500 characters."})
    salary_value = old.get("basic_salary") or 0
    if user.role in ADMIN_ROLES:
        salary_value = float(data.get("salary") or 0)
    if user.role in ADMIN_ROLES:
        department_id = _assert_shared_department_id(data.get("department_id"), allow_blank=True)
    else:
        # Team leaders may keep the existing department; they cannot reassign departments.
        incoming = str(data.get("department_id") or "").strip()
        current_department = str(old.get("department_id") or "").strip()
        if incoming and incoming != current_department:
            raise ServiceError(
                "You do not have permission to change departments.",
                403,
                {"department_id": "Only HR Admin or Super Admin can change departments."},
            )
        department_id = current_department or None
    payload = {
        "full_name": str(data.get("full_name") or old.get("full_name")).strip(),
        "email": str(data.get("email") or "").strip() or None,
        "phone": str(data.get("phone") or "").strip() or None,
        "address": str(data.get("address") or "").strip() or None,
        "gender": str(data.get("gender") or "").strip() or None,
        "date_of_birth": data.get("date_of_birth") or None,
        "nationality": str(data.get("nationality") or "").strip() or None,
        "department_id": department_id,
        "team_leader_id": team_leader_id,
        "job_title": str(data.get("job_title") or "").strip() or None,
        "employment_type": data.get("employment_type") or "full_time",
        "joining_date": data.get("joining_date") or None,
        "basic_salary": salary_value,
        "status": data.get("employment_status") or "active",
        "emergency_contact_name": str(data.get("emergency_contact_name") or "").strip() or None,
        "emergency_contact_phone": str(data.get("emergency_contact_phone") or "").strip() or None,
        "emergency_contact_relationship": str(data.get("emergency_contact_relationship") or "").strip() or None,
        "external_bp_id": str(data.get("external_ref") or "").strip() or None,
        "updated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
    }
    if user.role in ADMIN_ROLES:
        payload.update(_leave_service_fields(data))
    from app.services.supabase_api import supabase_request
    if photo_file:
        payload["photo_path"] = _photo_upload(photo_file, employee_id)
    elif str(data.get("remove_photo") or "").lower() in ("1", "true", "yes"):
        payload["photo_path"] = None

    # Optimistic concurrency: require the version the client originally read.
    expected_version = data.get("row_version", data.get("expected_version", old.get("row_version")))
    try:
        expected_version = int(expected_version if expected_version is not None else 1)
    except (TypeError, ValueError) as exc:
        raise ServiceError(
            "Employee version is missing or invalid. Refresh the record and try again.",
            409,
            {"row_version": "Refresh and retry."},
        ) from exc

    try:
        _status, rows = supabase_request(
            "POST",
            "/rest/v1/rpc/hr_update_employee_if_version",
            {
                "p_employee_id": employee_id,
                "p_expected_version": expected_version,
                "p_fields": payload,
            },
        )
    except ServiceError as exc:
        detail = ""
        if isinstance(exc.errors, dict):
            supabase = exc.errors.get("supabase") or {}
            detail = str((supabase.get("message") if isinstance(supabase, dict) else supabase) or exc.message)
        lowered = detail.lower()
        if "employee_version_conflict" in lowered or "p0001" in lowered:
            raise ServiceError(
                "This employee was updated by someone else. Refresh the record and try again.",
                409,
                {"row_version": "Stale version."},
            ) from exc
        if "employee_not_found" in lowered:
            raise ServiceError("Employee not found.", 404) from exc
        # Fallback: conditional PATCH on row_version when RPC unavailable.
        _status, rows = supabase_request(
            "PATCH",
            "/rest/v1/employees?id=eq."
            + quote(str(employee_id), safe="")
            + f"&row_version=eq.{expected_version}",
            payload,
            {"Prefer": "return=representation"},
        )
        if not rows:
            raise ServiceError(
                "This employee was updated by someone else. Refresh the record and try again.",
                409,
                {"row_version": "Stale version."},
            ) from exc
    if isinstance(rows, dict):
        rows = [rows]
    if not rows:
        raise ServiceError(
            "This employee was updated by someone else. Refresh the record and try again.",
            409,
            {"row_version": "Stale version."},
        )
    if changing_leader:
        supabase_request("POST", "/rest/v1/team_leader_history", {
            "employee_id": employee_id,
            "previous_team_leader_id": old.get("team_leader_id"),
            "new_team_leader_id": team_leader_id,
            "reason": reason,
            "changed_by": session.get("auth_user_id") or None,
        })
    new_path = rows[0].get("photo_path")
    if old.get("photo_path") and old.get("photo_path") != new_path:
        try:
            from app.services.supabase_api import supabase_storage_request
            supabase_storage_request("DELETE", old["photo_path"])
        except Exception:
            pass
    return _employee_dict(rows[0], True)


def create_team_leader(data, photo_file=None):
    user = _user()
    if user is None or user.role != "super_admin":
        raise ServiceError("Only the Super Admin can create team leaders.", 403)
    name = str(data.get("name") or "").strip()
    if len(name) < 2 or len(name) > 120:
        raise ServiceError("Enter a valid team leader name.", 422, {"name": "Name must be 2 to 120 characters."})
    from app.services.supabase_api import supabase_request
    phone = str(data.get("phone") or "").strip()
    if not phone or len(phone) > 30:
        raise ServiceError("Enter the team leader's phone number.", 422, {"phone": "A valid phone number is required."})
    if photo_file is None:
        raise ServiceError("Add a team leader photograph.", 422, {"photo": "A profile photograph is required for a new team leader."})
    payload = {"name": name, "is_active": str(data.get("is_active", "true")).lower() not in ("false", "0", "no"),
               "phone": phone}
    _status, rows = supabase_request("POST", "/rest/v1/team_leaders", payload, {"Prefer": "return=representation"})
    if not rows:
        raise ServiceError("Supabase did not return the new team leader.", 502)
    row = rows[0]
    if photo_file:
        path = _photo_upload(photo_file, row["id"], "team-leaders")
        _status, updated = supabase_request("PATCH", "/rest/v1/team_leaders?id=eq." + quote(row["id"], safe=""),
                                             {"photo_path": path}, {"Prefer": "return=representation"})
        if updated:
            row = updated[0]
    return {**row, "employee_count": 0, "agent_count": 0, "history_count": 0, "source": "supabase"}


def update_team_leader(leader_id, data, photo_file=None):
    user = _user()
    if user is None or user.role != "super_admin":
        raise ServiceError("Only the Super Admin can update team leaders.", 403)
    if not UUID_RE.match(str(leader_id)):
        raise ServiceError("Invalid team leader id.", 404)
    payload = {}
    if "name" in data:
        name = str(data.get("name") or "").strip()
        if len(name) < 2 or len(name) > 120:
            raise ServiceError("Enter a valid team leader name.", 422, {"name": "Name must be 2 to 120 characters."})
        payload["name"] = name
    if "is_active" in data:
        payload["is_active"] = str(data.get("is_active")).lower() not in ("false", "0", "no")
    if "phone" in data:
        payload["phone"] = str(data.get("phone") or "").strip() or None
    if photo_file:
        payload["photo_path"] = _photo_upload(photo_file, leader_id, "team-leaders")
    from app.services.supabase_api import supabase_request
    _status, rows = supabase_request("PATCH", "/rest/v1/team_leaders?id=eq." + quote(str(leader_id), safe=""),
                                     payload, {"Prefer": "return=representation"})
    if not rows:
        raise ServiceError("Team leader not found or update was not saved.", 404)
    return {**rows[0], "employee_count": 0, "agent_count": 0, "history_count": 0, "source": "supabase"}


def update_own_employee_contact(data, photo_file=None):
    employee_id = own_employee_id()
    if not employee_id:
        raise ServiceError("Your account is not linked to an employee record.", 404)
    payload = {
        "phone": str(data.get("phone") or "").strip() or None,
        "address": str(data.get("address") or "").strip() or None,
        "emergency_contact_name": str(data.get("emergency_contact_name") or "").strip() or None,
        "emergency_contact_phone": str(data.get("emergency_contact_phone") or "").strip() or None,
        "emergency_contact_relationship": str(data.get("emergency_contact_relationship") or "").strip() or None,
    }
    if photo_file:
        payload["photo_path"] = _photo_upload(photo_file, employee_id)
    if str(data.get("remove_photo") or "").lower() in ("1", "true", "yes"):
        payload["photo_path"] = None
    from app.services.supabase_api import supabase_request
    _status, rows = supabase_request("PATCH", "/rest/v1/employees?id=eq." + quote(str(employee_id), safe=""),
                                     payload, {"Prefer": "return=representation"})
    if not rows:
        raise ServiceError("Your profile update was not saved.", 502)
    return _employee_dict(rows[0], False)


def can_view_private_photo(object_path):
    user = _user()
    if user is None:
        return False
    if user.role in ADMIN_ROLES:
        return True
    parts = str(object_path).split("/")
    if len(parts) != 3:
        return False
    kind, record_id, _filename = parts
    if kind == "employees":
        if user.role == "employee":
            return str(own_employee_id() or "") == record_id
        if user.role == "team_leader":
            team_id = own_team_leader_id()
            if not team_id:
                return False
            rows = _rows("/rest/v1/employees?select=id&id=eq." + quote(record_id, safe="")
                         + "&team_leader_id=eq." + quote(str(team_id), safe=""))
            return bool(rows)
    if kind == "team-leaders" and user.role == "team_leader":
        return str(own_team_leader_id() or "") == record_id
    return False


def get_private_photo(object_path):
    from app.services.supabase_api import supabase_storage_request
    _status, content, headers = supabase_storage_request("GET", object_path)
    return content, headers.get("Content-Type", "application/octet-stream")


# Reporting chain levels from director down to agent.
ORG_CHAIN_LEVELS = (
    ("director", "Director"),
    ("manager", "Manager"),
    ("supervisor", "Supervisor"),
    ("team_leader", "Team Leader"),
    ("agent", "Agent"),
)
SENIOR_CHAIN_LEVELS = ("director", "manager", "supervisor")
_CHAIN_SETTING_PREFIX = "rc:"
_NAME_RE = re.compile(r"^[\w\s.'-]{2,120}$", re.UNICODE)


def _title_level(job_title):
    title = str(job_title or "").strip().casefold()
    if not title:
        return "agent"
    if "director" in title:
        return "director"
    if "manager" in title and "team" not in title:
        return "manager"
    if "supervisor" in title:
        return "supervisor"
    if title in ("tl", "team lead", "teamleader") or "team leader" in title:
        return "team_leader"
    if title == "agent" or "agent" in title:
        return "agent"
    return "agent"


def _level_label(level):
    for code, label in ORG_CHAIN_LEVELS:
        if code == level:
            return label
    return "Agent"


def _chain_setting_key(leader_id):
    return f"{_CHAIN_SETTING_PREFIX}{leader_id}"


def _load_chain_assignments(leader_id):
    rows = _rows(
        "/rest/v1/company_settings?select=setting_key,setting_value&setting_key=eq."
        + quote(_chain_setting_key(leader_id), safe="")
    )
    if not rows:
        return {level: None for level in SENIOR_CHAIN_LEVELS}
    value = rows[0].get("setting_value")
    if isinstance(value, str):
        import json

        try:
            value = json.loads(value)
        except ValueError:
            value = {}
    if not isinstance(value, dict):
        value = {}
    result = {}
    for level in SENIOR_CHAIN_LEVELS:
        person = value.get(level)
        result[level] = person if isinstance(person, dict) and person.get("full_name") else None
    return result


def _save_chain_assignments(leader_id, assignments):
    payload = {
        "setting_key": _chain_setting_key(leader_id),
        "setting_value": assignments,
        "description": f"Director→supervisor reporting chain for team leader {leader_id}",
    }
    status, rows = supabase_request(
        "POST",
        "/rest/v1/company_settings",
        payload,
        {"Prefer": "resolution=merge-duplicates,return=representation"},
    )
    if status >= 400 or not rows:
        # Fallback for schemas without a unique conflict target on POST upsert.
        existing = _rows(
            "/rest/v1/company_settings?select=setting_key&setting_key=eq."
            + quote(_chain_setting_key(leader_id), safe="")
        )
        if existing:
            status, rows = supabase_request(
                "PATCH",
                "/rest/v1/company_settings?setting_key=eq." + quote(_chain_setting_key(leader_id), safe=""),
                {"setting_value": assignments, "description": payload["description"]},
                {"Prefer": "return=representation"},
            )
        else:
            status, rows = supabase_request(
                "POST",
                "/rest/v1/company_settings",
                payload,
                {"Prefer": "return=representation"},
            )
    if status >= 400 or not rows:
        raise ServiceError("The reporting chain could not be saved in Supabase.", 502)
    return assignments


def _assigned_person(level, data):
    if not data:
        return None
    return {
        "id": data.get("employee_id") or data.get("id"),
        "full_name": data.get("full_name"),
        "employee_code": data.get("employee_code"),
        "external_ref": data.get("external_ref") or data.get("bp_id"),
        "job_title": data.get("job_title") or _level_label(level),
        "photo_path": data.get("photo_path"),
        "department_name": data.get("department_name"),
        "level": level,
        "employment_status": data.get("employment_status") or "active",
        "is_assigned": True,
    }


def _resolve_chain_person(level, raw):
    """Build one senior assignment from a name and optional BP / HR ID."""
    if raw is None or raw is False or raw == "":
        return None
    if not isinstance(raw, dict):
        raise ServiceError(f"Enter the {_level_label(level).lower()} details.", 422, {level: "Enter a name."})
    clear = str(raw.get("clear") or "").lower() in ("1", "true", "yes")
    if clear:
        return None
    name = str(raw.get("full_name") or raw.get("name") or "").strip()
    bp_id = str(raw.get("bp_id") or raw.get("external_ref") or raw.get("employee_code") or "").strip()
    if not name and not bp_id:
        return None
    employee = None
    if bp_id:
        if len(bp_id) > 80:
            raise ServiceError("Enter a valid BP ID.", 422, {f"{level}_bp_id": "Enter a valid BP ID or HR ID."})
        identity = quote(bp_id, safe="")
        matches = _rows(
            "/rest/v1/employees?select=id,full_name,employee_code,external_bp_id,job_title,photo_path,status"
            f"&or=(external_bp_id.eq.{identity},employee_code.eq.{identity})&limit=2"
        )
        if not matches:
            raise ServiceError(
                f"No employee was found with this BP ID for {_level_label(level).lower()}.",
                404,
                {f"{level}_bp_id": "No employee was found with this BP ID."},
            )
        if len(matches) > 1:
            raise ServiceError(
                "More than one employee matched this BP ID.",
                422,
                {f"{level}_bp_id": "More than one employee matched this BP ID."},
            )
        employee = matches[0]
        if not name:
            name = employee.get("full_name") or ""
    if not name or not _NAME_RE.match(name):
        raise ServiceError(
            f"Enter a valid {_level_label(level).lower()} name.",
            422,
            {f"{level}_name": "Name must be 2 to 120 characters."},
        )
    return {
        "full_name": name,
        "employee_id": employee.get("id") if employee else None,
        "employee_code": employee.get("employee_code") if employee else None,
        "external_ref": (employee.get("external_bp_id") if employee else None) or bp_id or None,
        "job_title": _level_label(level),
        "photo_path": employee.get("photo_path") if employee else None,
        "employment_status": (employee.get("status") if employee else None) or "active",
    }


def _chain_person(row, level=None, role_label=None):
    title = row.get("job_title")
    resolved = level or _title_level(title)
    return {
        "id": row.get("id"),
        "full_name": row.get("full_name") or row.get("name"),
        "employee_code": row.get("employee_code"),
        "external_ref": row.get("external_bp_id") or row.get("external_ref"),
        "job_title": title or role_label or _level_label(resolved),
        "photo_path": row.get("photo_path"),
        "department_name": (row.get("departments") or {}).get("name")
        if isinstance(row.get("departments"), dict)
        else row.get("department_name"),
        "level": resolved,
        "employment_status": row.get("status") or row.get("employment_status") or "active",
    }


def team_org_chain(leader_id):
    """Super-admin view: one team leader, their team, and the director→agent chain."""
    leader_id = str(leader_id or "").strip()
    if not UUID_RE.match(leader_id):
        raise ServiceError("Team leader not found.", 404)
    leaders = _rows(
        "/rest/v1/team_leaders?select=id,name,is_active,phone,photo_path&id=eq." + quote(leader_id, safe="")
    )
    if not leaders:
        raise ServiceError("Team leader not found.", 404)
    leader = leaders[0]

    team_rows = _rows(
        "/rest/v1/employees?select=id,full_name,employee_code,external_bp_id,job_title,photo_path,status,department_id,"
        "departments!employees_department_id_fkey(name)"
        "&team_leader_id=eq." + quote(leader_id, safe="")
        + "&order=full_name.asc&limit=500"
    )

    assignments = _load_chain_assignments(leader_id)
    buckets = {code: [] for code, _label in ORG_CHAIN_LEVELS}
    for level in SENIOR_CHAIN_LEVELS:
        person = _assigned_person(level, assignments.get(level))
        if person:
            buckets[level].append(person)

    buckets["team_leader"].append(
        {
            "id": leader.get("id"),
            "full_name": leader.get("name"),
            "employee_code": None,
            "external_ref": None,
            "job_title": "Team Leader",
            "photo_path": leader.get("photo_path"),
            "department_name": None,
            "level": "team_leader",
            "employment_status": "active" if leader.get("is_active") is not False else "inactive",
            "is_selected_leader": True,
        }
    )

    team = []
    for row in team_rows:
        person = _chain_person(row, level="agent", role_label="Agent")
        person["level"] = "agent"
        team.append(person)
        buckets["agent"].append(person)

    chain = [
        {
            "level": code,
            "label": label,
            "people": buckets[code],
            "editable": code in SENIOR_CHAIN_LEVELS,
        }
        for code, label in ORG_CHAIN_LEVELS
    ]
    return {
        "team_leader": {
            "id": leader.get("id"),
            "name": leader.get("name"),
            "is_active": leader.get("is_active") is not False,
            "phone": leader.get("phone"),
            "photo_path": leader.get("photo_path"),
            "employee_count": len(team),
        },
        "team": team,
        "assignments": {
            level: assignments.get(level)
            for level in SENIOR_CHAIN_LEVELS
        },
        "chain": chain,
    }


def update_team_org_chain(leader_id, data):
    """Add or update Director / Manager / Supervisor for one team leader. Saved in Supabase."""
    leader_id = str(leader_id or "").strip()
    if not UUID_RE.match(leader_id):
        raise ServiceError("Team leader not found.", 404)
    leaders = _rows("/rest/v1/team_leaders?select=id,name&id=eq." + quote(leader_id, safe=""))
    if not leaders:
        raise ServiceError("Team leader not found.", 404)
    if not isinstance(data, dict):
        raise ServiceError("Enter the director, manager, or supervisor to save.", 400)

    current = _load_chain_assignments(leader_id)
    next_assignments = dict(current)
    touched = False
    for level in SENIOR_CHAIN_LEVELS:
        if level not in data and f"{level}_name" not in data and f"{level}_bp_id" not in data:
            continue
        touched = True
        raw = data.get(level)
        if raw is None and (f"{level}_name" in data or f"{level}_bp_id" in data):
            raw = {
                "full_name": data.get(f"{level}_name"),
                "bp_id": data.get(f"{level}_bp_id"),
                "clear": data.get(f"{level}_clear"),
            }
        next_assignments[level] = _resolve_chain_person(level, raw)

    if not touched:
        raise ServiceError(
            "Enter a director, manager, or supervisor to save.",
            422,
            {"director_name": "Enter at least one level to update."},
        )

    saved = _save_chain_assignments(
        leader_id,
        {level: next_assignments.get(level) for level in SENIOR_CHAIN_LEVELS},
    )
    return team_org_chain(leader_id) | {"saved": saved}
