import re
from datetime import date, datetime, timedelta
from io import BytesIO
from urllib.parse import quote

from flask import g, send_file, session
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

from app.constants import ADMIN_ROLES, ROLE_SUPER_ADMIN
from app.services.activity import log_activity
from app.services.errors import ServiceError
from app.services.supabase_api import supabase_request

DISPLAY_DAYS = (
    (6, "saturday", "Saturday"),
    (0, "sunday", "Sunday"),
    (1, "monday", "Monday"),
    (2, "tuesday", "Tuesday"),
    (3, "wednesday", "Wednesday"),
    (4, "thursday", "Thursday"),
    (5, "friday", "Friday"),
)
WEEK_START = datetime(2026, 11, 21)
UUID_RE = re.compile(r"^[0-9a-fA-F-]{36}$")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _clock(value):
    if not value:
        return None
    text = str(value)[:5]
    return datetime.strptime(text, "%H:%M").time()


def _day_date(weekday):
    if int(weekday) == 6:
        return WEEK_START
    return WEEK_START + timedelta(days=int(weekday) + 1)


def assert_twelve_hour_rest(days):
    """Reject a week that leaves less than 12 hours between one shift and the next, including across Friday and Saturday."""
    from app.services.shifts import assert_minimum_rest

    spans = []
    for day in days:
        if day["is_rest_day"]:
            continue
        start = datetime.combine(_day_date(day["weekday"]), _clock(day["start_time"]))
        end = datetime.combine(_day_date(day["weekday"]), _clock(day["end_time"]))
        if end <= start:
            end += timedelta(days=1)
        spans.append((start, end, day))
    assert_minimum_rest(spans, wrap_week=True)


def _label(row):
    if row.get("is_rest_day"):
        return "Day off"
    start = row.get("start_time_12h") or ""
    end = row.get("end_time_12h") or ""
    if start == "Day Off":
        return "Day off"
    return f"{start}–{end}"


def list_supabase_schedules(hrid=None):
    view_path = "/rest/v1/weekly_schedules_12h?select=id,agent_hrid,agent_name,weekday,day_name,is_rest_day,start_time_12h,end_time_12h,effective_from"
    if hrid is not None:
        if not re.fullmatch(r"\d{3,20}", str(hrid)):
            raise ServiceError("Schedule not found.", 404)
        view_path += f"&agent_hrid=eq.{hrid}"
    _status, rows = supabase_request("GET", view_path)
    _status, raw_rows = supabase_request("GET", "/rest/v1/weekly_schedules?select=id,employee_id,weekday,is_rest_day,start_time,end_time")
    raw_by_id = {row["id"]: row for row in raw_rows or []}
    grouped = {}
    for row in rows or []:
        raw = raw_by_id.get(row["id"], {})
        employee_id = raw.get("employee_id")
        bucket = grouped.setdefault(
            row["agent_hrid"],
            {
                "employee_id": employee_id,
                "hrid": row["agent_hrid"],
                "name": row["agent_name"],
                "effective_from": row.get("effective_from"),
                "days": {},
            },
        )
        key = next(name for number, name, _title in DISPLAY_DAYS if number == row["weekday"])
        bucket["days"][key] = {
            "id": row["id"],
            "weekday": row["weekday"],
            "is_rest_day": bool(row["is_rest_day"]),
            "start_time": (raw.get("start_time") or "")[:5],
            "end_time": (raw.get("end_time") or "")[:5],
            "label": _label(row),
        }
    agents = sorted(grouped.values(), key=lambda item: (item["name"] or "", item["hrid"]))
    from app.services.remote_hr import visible_hrids

    allowed = visible_hrids()
    if allowed is not None:
        agents = [agent for agent in agents if str(agent.get("hrid") or "") in allowed]
        entries = sum(len(agent.get("days") or {}) for agent in agents)
    else:
        entries = len(rows or [])
    return {
        "agents": len(agents),
        "entries": entries,
        "rows": agents,
    }


def _clean_days(payload, existing):
    if not isinstance(payload, dict) or not isinstance(payload.get("days"), list):
        raise ServiceError("Send the seven days of the week.", 422)
    by_id = {row["id"]: row for row in existing}
    if len(payload["days"]) != 7:
        raise ServiceError("A weekly schedule needs all seven days.", 422, {"days": "Include Saturday through Friday."})
    cleaned = []
    seen = set()
    for item in payload["days"]:
        row_id = str(item.get("id") or "")
        current = by_id.get(row_id)
        if current is None:
            raise ServiceError("One of these days is not part of this agent's schedule.", 422)
        seen.add(row_id)
        rest = bool(item.get("is_rest_day"))
        start = str(item.get("start_time") or "")[:5]
        end = str(item.get("end_time") or "")[:5]
        if rest:
            start = ""
            end = ""
        elif not TIME_RE.match(start) or not TIME_RE.match(end):
            raise ServiceError("Enter a start and end time, or mark the day off.", 422, {"days": "Enter a start and end time, or mark the day off."})
        cleaned.append(
            {
                "id": row_id,
                "weekday": current["weekday"],
                "is_rest_day": rest,
                "start_time": start,
                "end_time": end,
            }
        )
    if seen != set(by_id):
        raise ServiceError("A weekly schedule needs all seven days.", 422)
    return cleaned


def schedule_for_hrid(hrid):
    roster = list_supabase_schedules(hrid)
    if not roster["rows"]:
        raise ServiceError("No weekly schedule is saved for this employee yet.", 404)
    return roster["rows"][0]


def _assert_can_edit_employee(employee_id):
    user = getattr(g, "current_user", None)
    if user is None:
        raise ServiceError("Authentication required.", 401)
    if user.role in ADMIN_ROLES:
        return
    if user.role != "team_leader":
        raise ServiceError("Only admins and team leaders can change schedules.", 403)
    from urllib.parse import quote

    from app.services.remote_hr import own_team_leader_id

    leader_id = own_team_leader_id()
    if not leader_id:
        raise ServiceError("Your team leader profile is not linked.", 403)
    _status, employees = supabase_request(
        "GET",
        f"/rest/v1/employees?select=id,team_leader_id&id=eq.{quote(str(employee_id), safe='')}",
    )
    if not employees:
        raise ServiceError("Schedule not found.", 404)
    if str(employees[0].get("team_leader_id") or "") != str(leader_id):
        raise ServiceError("You can only change schedules for people on your team.", 403)


def update_supabase_schedule(employee_id, payload):
    if not UUID_RE.match(str(employee_id)):
        raise ServiceError("Schedule not found.", 404)
    _assert_can_edit_employee(employee_id)
    _status, existing = supabase_request(
        "GET",
        f"/rest/v1/weekly_schedules?select=id,employee_id,weekday,is_rest_day,start_time,end_time&employee_id=eq.{employee_id}",
    )
    if not existing:
        raise ServiceError("Schedule not found.", 404)
    cleaned = _clean_days(payload, existing)
    assert_twelve_hour_rest(cleaned)
    for day in cleaned:
        body = {
            "is_rest_day": day["is_rest_day"],
            "start_time": None if day["is_rest_day"] else day["start_time"] + ":00",
            "end_time": None if day["is_rest_day"] else day["end_time"] + ":00",
        }
        supabase_request(
            "PATCH",
            f"/rest/v1/weekly_schedules?id=eq.{day['id']}",
            body,
            {"Prefer": "return=minimal"},
        )
    _status, names = supabase_request(
        "GET",
        f"/rest/v1/weekly_schedules_12h?select=agent_name,agent_hrid&id=eq.{cleaned[0]['id']}",
    )
    name = names[0]["agent_name"] if names else "agent"
    hrid = names[0]["agent_hrid"] if names else ""
    log_activity("update", "schedule", entity_id=employee_id, details=f"Updated the weekly schedule for {name} ({hrid}).")
    from app.extensions import db

    db.session.commit()
    return next(row for row in list_supabase_schedules()["rows"] if row["employee_id"] == employee_id)


SHIFT_TEMPLATES = {
    "shift_pm": ("14:00", "23:00"),
    "shift_night": ("20:00", "05:00"),
}
DEFAULT_REST_WEEKDAY = 5  # Friday


def _assert_can_manage_roster():
    user = getattr(g, "current_user", None)
    if user is None:
        raise ServiceError("Authentication required.", 401)
    if user.role not in (ROLE_SUPER_ADMIN, "team_leader"):
        raise ServiceError("Only a super admin or team leader can add or remove agents on the weekly roster.", 403)
    return user


def _scoped_employee(employee_id=None, hrid=None):
    user = _assert_can_manage_roster()
    filters = ["select=id,full_name,employee_code,status,team_leader_id"]
    eid = str(employee_id or "").strip()
    code = str(hrid or "").strip()
    if eid:
        if not UUID_RE.match(eid):
            raise ServiceError("Employee not found.", 404)
        filters.append("id=eq." + quote(eid, safe=""))
    elif code:
        filters.append("employee_code=eq." + quote(code, safe=""))
    else:
        raise ServiceError("Choose an employee or enter an HRID.", 422)
    _status, rows = supabase_request("GET", "/rest/v1/employees?" + "&".join(filters))
    if not rows:
        raise ServiceError("No employee with that account or HRID was found.", 404)
    employee = rows[0]
    if user.role == "team_leader":
        from app.services.remote_hr import own_team_leader_id

        leader_id = str(own_team_leader_id() or "")
        if not leader_id or str(employee.get("team_leader_id") or "") != leader_id:
            raise ServiceError("You can only manage agents on your own team.", 403)
    return employee


def _rostered_employee_ids():
    _status, rows = supabase_request("GET", "/rest/v1/weekly_schedules?select=employee_id")
    return {str(row.get("employee_id")) for row in (rows or []) if row.get("employee_id")}


def list_roster_candidates(search=""):
    """Employees that already exist in the directory but are not on the weekly roster."""
    user = _assert_can_manage_roster()
    needle = str(search or "").strip()
    filters = [
        "select=id,full_name,employee_code,status,team_leader_id",
        "status=eq.active",
        "order=full_name.asc",
        "limit=40",
    ]
    if needle:
        safe = needle.replace("*", "").replace(",", " ").replace(")", " ").strip()[:100]
        if safe:
            encoded = quote(f"*{safe}*", safe="")
            filters.append(f"or=(full_name.ilike.{encoded},employee_code.ilike.{encoded})")
    if user.role == "team_leader":
        from app.services.remote_hr import own_team_leader_id

        leader_id = str(own_team_leader_id() or "")
        if not leader_id:
            return {"items": []}
        filters.append("team_leader_id=eq." + quote(leader_id, safe=""))
    _status, rows = supabase_request("GET", "/rest/v1/employees?" + "&".join(filters))
    rostered = _rostered_employee_ids()
    items = []
    for row in rows or []:
        employee_id = str(row.get("id") or "")
        if not employee_id or employee_id in rostered:
            continue
        items.append(
            {
                "employee_id": employee_id,
                "hrid": row.get("employee_code") or "",
                "name": row.get("full_name") or "",
            }
        )
        if len(items) >= 20:
            break
    return {"items": items}


def _default_week_rows(employee_id, template="shift_pm", rest_weekday=DEFAULT_REST_WEEKDAY):
    shift = SHIFT_TEMPLATES.get(str(template or "shift_pm"))
    if shift is None:
        raise ServiceError("Choose a valid shift template.", 422, {"template": "Choose the afternoon or night shift."})
    start, end = shift
    try:
        rest = int(rest_weekday)
    except (TypeError, ValueError) as exc:
        raise ServiceError("Choose a valid day off.", 422, {"rest_weekday": "Choose Saturday through Friday."}) from exc
    if rest not in {number for number, _name, _title in DISPLAY_DAYS}:
        raise ServiceError("Choose a valid day off.", 422, {"rest_weekday": "Choose Saturday through Friday."})
    created_by = str(session.get("auth_user_id") or "").strip() or None
    today = date.today().isoformat()
    days = []
    payload = []
    for number, _name, _title in DISPLAY_DAYS:
        is_rest = number == rest
        days.append(
            {
                "weekday": number,
                "is_rest_day": is_rest,
                "start_time": "" if is_rest else start,
                "end_time": "" if is_rest else end,
            }
        )
        payload.append(
            {
                "employee_id": employee_id,
                "weekday": number,
                "is_rest_day": is_rest,
                "start_time": None if is_rest else f"{start}:00",
                "end_time": None if is_rest else f"{end}:00",
                "effective_from": today,
                "created_by": created_by,
            }
        )
    assert_twelve_hour_rest(days)
    return payload


def add_roster_member(data):
    """Add an existing employee (by id or HRID) to weekly_schedules with a default week."""
    payload = data or {}
    employee = _scoped_employee(employee_id=payload.get("employee_id"), hrid=payload.get("hrid"))
    employee_id = str(employee["id"])
    _status, existing = supabase_request(
        "GET",
        f"/rest/v1/weekly_schedules?select=id&employee_id=eq.{quote(employee_id, safe='')}&limit=1",
    )
    if existing:
        raise ServiceError("That agent is already on the weekly roster.", 409)
    rows = _default_week_rows(
        employee_id,
        template=payload.get("template") or "shift_pm",
        rest_weekday=payload.get("rest_weekday", DEFAULT_REST_WEEKDAY),
    )
    supabase_request(
        "POST",
        "/rest/v1/weekly_schedules",
        rows,
        {"Prefer": "return=minimal"},
    )
    name = employee.get("full_name") or "agent"
    hrid = employee.get("employee_code") or ""
    log_activity(
        "create",
        "schedule",
        entity_id=employee_id,
        details=f"Added {name} ({hrid}) to the weekly roster.",
    )
    from app.extensions import db

    db.session.commit()
    roster = list_supabase_schedules()
    row = next((item for item in roster["rows"] if str(item.get("employee_id")) == employee_id), None)
    return {"message": f"Added {name} ({hrid}) to the weekly roster.", "row": row, "roster": roster}


def remove_roster_member(employee_id):
    """Remove an agent's weekly_schedules rows. Does not delete the employee account."""
    employee = _scoped_employee(employee_id=employee_id)
    employee_id = str(employee["id"])
    _status, existing = supabase_request(
        "GET",
        f"/rest/v1/weekly_schedules?select=id&employee_id=eq.{quote(employee_id, safe='')}&limit=1",
    )
    if not existing:
        raise ServiceError("That agent is not on the weekly roster.", 404)
    _status, open_swaps = supabase_request(
        "GET",
        (
            "/rest/v1/schedule_swap_requests?select=id&or=("
            f"requester_employee_id.eq.{quote(employee_id, safe='')},"
            f"target_employee_id.eq.{quote(employee_id, safe='')}"
            ")&status=in.(pending_tl,awaiting_peer)&limit=1"
        ),
    )
    if open_swaps:
        raise ServiceError("Resolve or cancel open schedule exchanges for this agent before removing them.", 422)
    supabase_request(
        "DELETE",
        f"/rest/v1/weekly_schedules?employee_id=eq.{quote(employee_id, safe='')}",
        None,
        {"Prefer": "return=minimal"},
    )
    name = employee.get("full_name") or "agent"
    hrid = employee.get("employee_code") or ""
    log_activity(
        "delete",
        "schedule",
        entity_id=employee_id,
        details=f"Removed {name} ({hrid}) from the weekly roster.",
    )
    from app.extensions import db

    db.session.commit()
    return {"message": f"Removed {name} ({hrid}) from the weekly roster."}


_HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
_OFF_FILL = PatternFill("solid", fgColor="BDD7EE")
_GREEN_FILL = PatternFill("solid", fgColor="C6EFCE")
_YELLOW_FILL = PatternFill("solid", fgColor="FFE699")
_RED_FILL = PatternFill("solid", fgColor="F4B183")
_VACATION_FILL = PatternFill("solid", fgColor="9BC2E6")


def _cell_fill(label):
    text = (label or "").strip().lower()
    if text in ("day off", "off"):
        return _OFF_FILL
    if "vacation" in text:
        return _VACATION_FILL
    if "08:00 pm" in text or "10:00 pm" in text or "03:00 pm" in text:
        return _RED_FILL
    if "07:00 am" in text or "06:00 pm" in text:
        return _GREEN_FILL
    if "02:00 pm" in text or "04:00 pm" in text:
        return _YELLOW_FILL
    if "–" in text or "-" in text:
        return _YELLOW_FILL
    return None


def export_supabase_schedules():
    roster = list_supabase_schedules()
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Weekly schedules"
    headers = ["HRID", "Employee"] + [title for _number, _key, title in DISPLAY_DAYS]
    sheet.append(headers)
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = _HEADER_FILL
        cell.alignment = Alignment(horizontal="center")
    for row in roster["rows"]:
        values = [row["hrid"], row["name"]] + [row["days"].get(key, {}).get("label", "") for _number, key, _title in DISPLAY_DAYS]
        sheet.append(values)
        excel_row = sheet.max_row
        for col_index, label in enumerate(values[2:], start=3):
            fill = _cell_fill(label)
            cell = sheet.cell(row=excel_row, column=col_index)
            cell.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")
            if fill is not None:
                cell.fill = fill
    for column in sheet.columns:
        sheet.column_dimensions[column[0].column_letter].width = 22
    output = BytesIO()
    workbook.save(output)
    output.seek(0)
    return send_file(
        output,
        as_attachment=True,
        download_name="weekly-schedules.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


_TIME_RANGE_RE = re.compile(
    r"^\s*(\d{1,2}:\d{2}\s*[AP]M)\s*[-–]\s*(\d{1,2}:\d{2}\s*[AP]M)\s*$",
    re.IGNORECASE,
)
_OFF_LABELS = {"off", "day off", "dayoff", "rest", "rest day"}


def _to_24h(token):
    text = re.sub(r"\s+", " ", str(token or "").strip().upper())
    for fmt in ("%I:%M %p", "%I:%M%p"):
        try:
            return datetime.strptime(text, fmt).strftime("%H:%M")
        except ValueError:
            continue
    if TIME_RE.match(text[:5]):
        return text[:5]
    raise ServiceError(f"Could not read time value '{token}'.", 422)


def _parse_day_label(label):
    text = str(label or "").strip()
    if not text or text.lower() in _OFF_LABELS:
        return {"is_rest_day": True, "start_time": "", "end_time": ""}
    if "vacation" in text.lower():
        return {"is_rest_day": True, "start_time": "", "end_time": ""}
    match = _TIME_RANGE_RE.match(text.replace("–", "-"))
    if not match:
        match24 = re.match(r"^\s*(\d{2}:\d{2})\s*[-–]\s*(\d{2}:\d{2})\s*$", text)
        if not match24:
            raise ServiceError(f"Could not read schedule cell '{text}'. Use OFF or a time range.", 422)
        return {"is_rest_day": False, "start_time": match24.group(1), "end_time": match24.group(2)}
    return {
        "is_rest_day": False,
        "start_time": _to_24h(match.group(1)),
        "end_time": _to_24h(match.group(2)),
    }


def import_supabase_schedules(file_storage):
    """Update the live weekly roster from an Excel sheet shaped like the export (HRID + 7 days)."""
    user = getattr(g, "current_user", None)
    if user is None or user.role not in (*ADMIN_ROLES, "team_leader"):
        raise ServiceError("Only admins and team leaders can import schedules.", 403)
    if file_storage is None or not getattr(file_storage, "filename", ""):
        raise ServiceError("Choose an Excel file to import.", 422)
    try:
        workbook = load_workbook(file_storage, data_only=True)
    except Exception as exc:  # noqa: BLE001 - openpyxl raises many format errors
        raise ServiceError("That file is not a readable Excel workbook.", 422) from exc
    sheet = workbook.active
    headers = [str(cell.value or "").strip().lower() for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
    if len(headers) < 9 or "hrid" not in headers[0]:
        raise ServiceError("Use the weekly schedule Excel template: HRID, Employee, then Saturday through Friday.", 422)

    roster = {str(row["hrid"]): row for row in list_supabase_schedules()["rows"]}
    updated = 0
    skipped = []
    errors = []
    for excel_row in sheet.iter_rows(min_row=2, values_only=True):
        if not excel_row or excel_row[0] in (None, ""):
            continue
        hrid = str(excel_row[0]).strip()
        agent = roster.get(hrid)
        if agent is None:
            skipped.append(hrid)
            continue
        try:
            _assert_can_edit_employee(agent["employee_id"])
        except ServiceError:
            skipped.append(hrid)
            continue
        try:
            day_payload = []
            for index, (_number, key, _title) in enumerate(DISPLAY_DAYS):
                current = agent["days"].get(key)
                if current is None:
                    raise ServiceError(f"Missing day data for {hrid}.", 422)
                parsed = _parse_day_label(excel_row[index + 2] if index + 2 < len(excel_row) else "")
                day_payload.append(
                    {
                        "id": current["id"],
                        "is_rest_day": parsed["is_rest_day"],
                        "start_time": parsed["start_time"],
                        "end_time": parsed["end_time"],
                    }
                )
            update_supabase_schedule(agent["employee_id"], {"days": day_payload})
            updated += 1
        except ServiceError as exc:
            errors.append({"hrid": hrid, "message": str(exc)})
    log_activity("import", "schedule", details=f"Imported weekly schedules for {updated} agents.")
    from app.extensions import db

    db.session.commit()
    return {"updated": updated, "skipped": skipped, "errors": errors}
