from flask import g
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Department, Employee, TeamLeader, TeamLeaderHistory
from app.services.activity import log_activity
from app.services.errors import ServiceError
from app.utils.validators import _clean


def employee_ids_for_leader(user):
    """Employees on a team whose team-leader row is linked to this user account.

    The link is team_leaders.user_id. A matching name is not used.
    """
    if user is None:
        return []
    leader_ids = [
        row.id
        for row in TeamLeader.query.filter(TeamLeader.user_id == user.id, TeamLeader.is_active.is_(True)).all()
    ]
    if not leader_ids:
        return []
    return [row.id for row in Employee.query.filter(Employee.team_leader_id.in_(leader_ids)).all()]


def link_user_to_led_team(user):
    """Attach a team-leader account to the team of their linked employee, when that team has no account yet."""
    if user is None or user.role != "team_leader" or not user.employee_id:
        return
    employee = db.session.get(Employee, user.employee_id)
    if employee is None or employee.team_leader_id is None:
        return
    leader = db.session.get(TeamLeader, employee.team_leader_id)
    if leader is None or not leader.is_active:
        return
    if leader.user_id not in (None, user.id):
        return
    leader.user_id = user.id


def link_unassigned_leader_accounts():
    """One-time style link for accounts that already point at an employee on exactly one open team."""
    from app.models import User

    groups = {}
    accounts = User.query.filter_by(role="team_leader", is_active=True).all()
    for user in accounts:
        if not user.employee_id:
            continue
        employee = db.session.get(Employee, user.employee_id)
        if employee is None or employee.team_leader_id is None:
            continue
        groups.setdefault(employee.team_leader_id, set()).add(user.id)
    for leader_id, user_ids in groups.items():
        leader = db.session.get(TeamLeader, leader_id)
        if leader is None or leader.user_id is not None or len(user_ids) != 1:
            continue
        leader.user_id = next(iter(user_ids))


def is_agent(job_title):
    return str(job_title or "").strip().casefold() == "agent"


def _leader_name(value):
    name = _clean(value)
    if name is None:
        raise ServiceError("Team leader name contains invalid characters.", 422, {"name": "Name contains invalid characters."})
    if len(name) < 2 or len(name) > 120:
        raise ServiceError("Team leader name must be 2 to 120 characters.", 422, {"name": "Name must be 2 to 120 characters."})
    return name


def _get(leader_id):
    leader = db.session.get(TeamLeader, leader_id)
    if leader is None:
        raise ServiceError("Team leader not found.", 404)
    return leader


def _history_counts():
    counts = {}
    for column in (TeamLeaderHistory.previous_team_leader_id, TeamLeaderHistory.new_team_leader_id):
        for leader_id, count in db.session.query(column, func.count(TeamLeaderHistory.id)).group_by(column).all():
            if leader_id is not None:
                counts[leader_id] = counts.get(leader_id, 0) + int(count)
    return counts


def _serialize(leader, counts=None, history_counts=None):
    data = leader.to_dict()
    if counts is None:
        data["agent_count"] = Employee.query.filter_by(team_leader_id=leader.id).count()
    else:
        data["agent_count"] = int(counts.get(leader.id, 0) or 0)
    data["employee_count"] = data["agent_count"]
    if history_counts is None:
        data["history_count"] = (
            TeamLeaderHistory.query.filter(
                (TeamLeaderHistory.previous_team_leader_id == leader.id) | (TeamLeaderHistory.new_team_leader_id == leader.id)
            ).count()
        )
    else:
        data["history_count"] = int(history_counts.get(leader.id, 0) or 0)
    return data


def list_team_leaders(source=None):
    """Local team leaders are the records that can be assigned on an employee.

    The shared directory list is a separate identity space and is not copied here.
    """
    from app.services.remote_hr import list_team_leaders as remote_list
    from app.services.remote_hr import using_remote

    if str(source or "").lower() != "local" and using_remote():
        return [{**row, "source": "supabase"} for row in remote_list()]
    counts = dict(db.session.query(Employee.team_leader_id, func.count(Employee.id)).group_by(Employee.team_leader_id).all())
    history = _history_counts()
    leaders = TeamLeader.query.order_by(TeamLeader.name.asc(), TeamLeader.id.asc()).all()
    if g.current_user is not None and g.current_user.role == "team_leader":
        leaders = [leader for leader in leaders if leader.user_id == g.current_user.id]
    rows = [_serialize(leader, counts, history) for leader in leaders]
    for row in rows:
        row["source"] = "local"
    return rows


def create_team_leader(data, photo_file=None):
    from app.services.remote_hr import create_team_leader as remote_create, using_remote
    if using_remote():
        return remote_create(data, photo_file)
    if not isinstance(data, dict):
        raise ServiceError("Invalid team leader.", 400)
    name = _leader_name(data.get("name"))
    if TeamLeader.query.filter(func.lower(TeamLeader.name) == name.lower()).first():
        raise ServiceError("A team leader with this name already exists.", 409, {"name": "This team leader already exists."})
    leader = TeamLeader(name=name, is_active=True)
    db.session.add(leader)
    try:
        db.session.flush()
    except IntegrityError as exc:
        db.session.rollback()
        raise ServiceError("A team leader with this name already exists.", 409, {"name": "This team leader already exists."}) from exc
    log_activity("create", "team_leader", entity_id=leader.id, details=f"Added team leader {leader.name}.")
    db.session.commit()
    return _serialize(leader)


def update_team_leader(leader_id, data, photo_file=None):
    from app.services.remote_hr import update_team_leader as remote_update, using_remote
    if using_remote():
        return remote_update(leader_id, data, photo_file)
    if not isinstance(data, dict):
        raise ServiceError("Invalid team leader.", 400)
    leader = _get(leader_id)
    if "name" in data and str(data.get("name") or "").strip():
        name = _leader_name(data.get("name"))
        taken = TeamLeader.query.filter(func.lower(TeamLeader.name) == name.lower(), TeamLeader.id != leader.id).first()
        if taken:
            raise ServiceError("A team leader with this name already exists.", 409, {"name": "This team leader already exists."})
        leader.name = name
    if "is_active" in data:
        leader.is_active = bool(data.get("is_active"))
    log_activity("update", "team_leader", entity_id=leader.id, details=f"Updated team leader {leader.name}.")
    db.session.commit()
    return _serialize(leader)


def delete_team_leader(leader_id):
    from app.services.remote_hr import using_remote
    if using_remote():
        from app.services.remote_hr import _rows
        from app.services.supabase_api import supabase_request
        from urllib.parse import quote
        assigned = _rows("/rest/v1/employees?select=id&team_leader_id=eq." + quote(str(leader_id), safe="") + "&limit=1")
        if assigned:
            raise ServiceError("Move this team leader's employees before deactivating them.", 409)
        supabase_request("PATCH", "/rest/v1/team_leaders?id=eq." + quote(str(leader_id), safe=""),
                         {"is_active": False}, {"Prefer": "return=minimal"})
        return
    leader = _get(leader_id)
    assigned = Employee.query.filter_by(team_leader_id=leader.id).count()
    if assigned:
        raise ServiceError("Move this team leader's employees before deleting them.", 409)
    referenced = TeamLeaderHistory.query.filter(
        (TeamLeaderHistory.previous_team_leader_id == leader.id) | (TeamLeaderHistory.new_team_leader_id == leader.id)
    ).count()
    if referenced:
        raise ServiceError("This team leader is part of assignment history and cannot be deleted.", 409)
    name = leader.name
    db.session.delete(leader)
    log_activity("delete", "team_leader", entity_id=leader_id, details=f"Deleted team leader {name}.")
    db.session.commit()


def leader_changes(employee_id):
    rows = (
        TeamLeaderHistory.query.filter_by(employee_id=employee_id)
        .order_by(TeamLeaderHistory.changed_at.desc(), TeamLeaderHistory.id.desc())
        .all()
    )
    return [row.to_dict() for row in rows]


def reassign_by_bp(data):
    """Move an employee to a new team leader by BP ID / HR ID and persist the change.

    Looks up the shared Supabase directory first (external_bp_id, then employee_code).
    Falls back to the local employee table when Supabase is not configured.
    """
    from app.services.remote_hr import reassign_employee_by_bp as remote_reassign
    from app.services.remote_hr import using_remote

    if not isinstance(data, dict):
        raise ServiceError("Enter the BP ID, new team leader, and reason.", 400)
    if using_remote():
        return remote_reassign(data)

    bp_id = str(data.get("bp_id") or data.get("external_ref") or data.get("employee_code") or "").strip()
    if not bp_id or len(bp_id) > 80:
        raise ServiceError("Enter a valid BP ID.", 422, {"bp_id": "Enter the employee's BP ID or HR ID."})
    identity = bp_id.lower()
    employee = (
        Employee.query.filter(
            (func.lower(Employee.external_ref) == identity) | (func.lower(Employee.employee_code) == identity)
        )
        .order_by(Employee.id.asc())
        .first()
    )
    if employee is None:
        raise ServiceError("No employee was found with this BP ID.", 404, {"bp_id": "No employee was found with this BP ID."})
    leader_id = data.get("team_leader_id")
    reason = data.get("team_leader_reason")
    changed = apply_team_leader(employee, leader_id, reason, record_same=False)
    db.session.commit()
    payload = employee.to_dict(include_sensitive=False)
    payload["reassigned"] = bool(changed)
    payload["bp_id"] = employee.external_ref or employee.employee_code
    return payload


def apply_team_leader(employee, leader_id, reason, record_same=False):
    """Set an employee's team leader. A reason is stored in the same transaction as the change."""
    if not leader_id:
        raise ServiceError("Every employee needs an active team leader.", 422, {"team_leader_id": "Choose an active team leader."})
    try:
        leader_id = int(leader_id)
    except (TypeError, ValueError) as exc:
        raise ServiceError("Team leader not found.", 422, {"team_leader_id": "Choose an active team leader."}) from exc
    if leader_id == employee.team_leader_id and not record_same:
        return False
    leader = db.session.get(TeamLeader, leader_id)
    if leader is None:
        raise ServiceError("Team leader not found.", 422, {"team_leader_id": "Choose an active team leader."})
    if not leader.is_active:
        raise ServiceError(
            "Inactive team leaders cannot be assigned.",
            422,
            {"team_leader_id": "Choose an active team leader."},
        )
    text = _clean(reason)
    if text is None:
        raise ServiceError("Reason contains invalid characters.", 422, {"team_leader_reason": "Reason contains invalid characters."})
    if len(text or "") < 3 or len(text) > 500:
        raise ServiceError(
            "Enter a reason for this team leader.",
            422,
            {"team_leader_reason": "Enter a reason of 3 to 500 characters."},
        )
    previous = employee.team_leader
    employee.team_leader_id = leader.id
    db.session.add(
        TeamLeaderHistory(
            employee_id=employee.id,
            previous_team_leader_id=previous.id if previous else None,
            new_team_leader_id=leader.id,
            previous_name=previous.name if previous else None,
            new_name=leader.name,
            reason=text,
            changed_by_user_id=getattr(g, "current_user", None) and g.current_user.id,
        )
    )
    log_activity(
        "update",
        "team_leader",
        entity_id=leader.id,
        employee_id=employee.id,
        details=f"Set {employee.full_name}'s team leader to {leader.name}. Reason: {text}",
    )
    return True


def _was_team_leader_department(department):
    text = str(department.description or "").strip().casefold()
    return text in {"created from an employee import.", "team leader", "teamleader", "tl"}


def adopt_imported_team_leaders():
    """Turn departments that were created from the Team Leader column into team leaders."""
    departments = [department for department in Department.query.all() if _was_team_leader_department(department)]
    if not departments:
        return 0
    moved = 0
    for department in departments:
        leader = TeamLeader.query.filter(func.lower(TeamLeader.name) == department.name.lower()).first()
        if leader is None:
            leader = TeamLeader(name=department.name[:120], is_active=True)
            db.session.add(leader)
            db.session.flush()
        for employee in Employee.query.filter_by(department_id=department.id).all():
            employee.department_id = None
            if employee.team_leader_id is None:
                employee.team_leader_id = leader.id
                db.session.add(
                    TeamLeaderHistory(
                        employee_id=employee.id,
                        new_team_leader_id=leader.id,
                        new_name=leader.name,
                        reason="The Team Leader column had been stored as a department.",
                    )
                )
                moved += 1
        db.session.flush()
        if Employee.query.filter_by(department_id=department.id).count() == 0:
            db.session.delete(department)
    db.session.commit()
    return moved


def review_records():
    """Employees with no leader, and departments that share a name with a leader but were not migrated."""
    unassigned = Employee.query.filter(Employee.team_leader_id.is_(None)).order_by(Employee.full_name.asc()).all()
    leader_names = {leader.name.casefold(): leader.name for leader in TeamLeader.query.all()}
    ambiguous = []
    for department in Department.query.order_by(Department.name.asc()).all():
        if _was_team_leader_department(department):
            continue
        match = leader_names.get(department.name.casefold())
        if match:
            ambiguous.append(
                {
                    "department_id": department.id,
                    "department_name": department.name,
                    "team_leader_name": match,
                    "reason": "This department name matches a team leader. It was left as a department for manual review.",
                }
            )
    return {
        "unassigned_employees": [
            {
                "employee_id": employee.id,
                "employee_code": employee.employee_code,
                "full_name": employee.full_name,
                "department_name": employee.department.name if employee.department else None,
            }
            for employee in unassigned
        ],
        "ambiguous_departments": ambiguous,
    }


def org_chain(leader_id):
    """Super-admin org view for one team leader: team roster plus director→agent chain."""
    from app.services.remote_hr import team_org_chain as remote_org_chain
    from app.services.remote_hr import using_remote

    if using_remote():
        return remote_org_chain(leader_id)

    from app.models.setting import SystemSetting
    from app.services.remote_hr import ORG_CHAIN_LEVELS, SENIOR_CHAIN_LEVELS, _assigned_person
    import json

    leader = _get(leader_id)
    people = (
        Employee.query.filter_by(team_leader_id=leader.id)
        .order_by(Employee.full_name.asc(), Employee.id.asc())
        .all()
    )
    key = f"rc:{leader.id}"
    row = db.session.get(SystemSetting, key)
    assignments = {level: None for level in SENIOR_CHAIN_LEVELS}
    if row and row.value:
        try:
            stored = json.loads(row.value)
        except ValueError:
            stored = {}
        if isinstance(stored, dict):
            for level in SENIOR_CHAIN_LEVELS:
                person = stored.get(level)
                assignments[level] = person if isinstance(person, dict) and person.get("full_name") else None

    buckets = {code: [] for code, _label in ORG_CHAIN_LEVELS}
    for level in SENIOR_CHAIN_LEVELS:
        person = _assigned_person(level, assignments.get(level))
        if person:
            buckets[level].append(person)

    team = []
    for person in people:
        item = {
            "id": person.id,
            "full_name": person.full_name,
            "employee_code": person.employee_code,
            "external_ref": person.external_ref,
            "job_title": person.job_title or "Agent",
            "photo_path": person.photo_path,
            "department_name": person.department.name if person.department else None,
            "level": "agent",
            "employment_status": person.employment_status,
        }
        team.append(item)
        buckets["agent"].append(item)

    buckets["team_leader"] = [
        {
            "id": leader.id,
            "full_name": leader.name,
            "employee_code": None,
            "external_ref": None,
            "job_title": "Team Leader",
            "photo_path": None,
            "department_name": None,
            "level": "team_leader",
            "employment_status": "active" if leader.is_active else "inactive",
            "is_selected_leader": True,
        }
    ]
    return {
        "team_leader": {
            "id": leader.id,
            "name": leader.name,
            "is_active": bool(leader.is_active),
            "phone": None,
            "photo_path": None,
            "employee_count": len(team),
        },
        "team": team,
        "assignments": assignments,
        "chain": [
            {
                "level": code,
                "label": label,
                "people": buckets[code],
                "editable": code in SENIOR_CHAIN_LEVELS,
            }
            for code, label in ORG_CHAIN_LEVELS
        ],
    }


def update_org_chain(leader_id, data):
    """Add or update Director / Manager / Supervisor for a team leader."""
    from app.services.remote_hr import update_team_org_chain as remote_update
    from app.services.remote_hr import using_remote

    if using_remote():
        return remote_update(leader_id, data)

    from app.models.setting import SystemSetting
    from app.services.remote_hr import SENIOR_CHAIN_LEVELS, _NAME_RE, _level_label
    import json

    leader = _get(leader_id)
    if not isinstance(data, dict):
        raise ServiceError("Enter the director, manager, or supervisor to save.", 400)

    current = org_chain(leader_id).get("assignments") or {}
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
        if raw is None or raw is False or raw == "" or (
            isinstance(raw, dict) and str(raw.get("clear") or "").lower() in ("1", "true", "yes")
        ):
            next_assignments[level] = None
            continue
        if not isinstance(raw, dict):
            raise ServiceError(f"Enter the {_level_label(level).lower()} details.", 422, {level: "Enter a name."})
        name = str(raw.get("full_name") or raw.get("name") or "").strip()
        bp_id = str(raw.get("bp_id") or raw.get("external_ref") or raw.get("employee_code") or "").strip()
        employee = None
        if bp_id:
            identity = bp_id.lower()
            employee = (
                Employee.query.filter(
                    (func.lower(Employee.external_ref) == identity) | (func.lower(Employee.employee_code) == identity)
                )
                .order_by(Employee.id.asc())
                .first()
            )
            if employee is None:
                raise ServiceError(
                    f"No employee was found with this BP ID for {_level_label(level).lower()}.",
                    404,
                    {f"{level}_bp_id": "No employee was found with this BP ID."},
                )
            if not name:
                name = employee.full_name
        if not name or not _NAME_RE.match(name):
            raise ServiceError(
                f"Enter a valid {_level_label(level).lower()} name.",
                422,
                {f"{level}_name": "Name must be 2 to 120 characters."},
            )
        next_assignments[level] = {
            "full_name": name,
            "employee_id": employee.id if employee else None,
            "employee_code": employee.employee_code if employee else None,
            "external_ref": (employee.external_ref if employee else None) or bp_id or None,
            "job_title": _level_label(level),
            "photo_path": employee.photo_path if employee else None,
            "employment_status": employee.employment_status if employee else "active",
        }

    if not touched:
        raise ServiceError(
            "Enter a director, manager, or supervisor to save.",
            422,
            {"director_name": "Enter at least one level to update."},
        )

    key = f"rc:{leader.id}"
    compact = {}
    for level in SENIOR_CHAIN_LEVELS:
        person = next_assignments.get(level)
        if not person:
            compact[level] = None
            continue
        compact[level] = {
            "full_name": person.get("full_name"),
            "external_ref": person.get("external_ref"),
            "employee_id": person.get("employee_id"),
            "employee_code": person.get("employee_code"),
            "job_title": person.get("job_title") or _level_label(level),
        }
    payload = json.dumps(compact, separators=(",", ":"))
    if len(payload) > 200:
        raise ServiceError("The reporting chain details are too long to store locally.", 422)
    row = db.session.get(SystemSetting, key)
    if row is None:
        db.session.add(SystemSetting(key=key, value=payload))
    else:
        row.value = payload
    db.session.commit()
    return org_chain(leader_id)


def team_leader_report():
    from flask import g

    from app.services.remote_hr import list_employees as remote_list_employees
    from app.services.remote_hr import list_team_leaders as remote_list_team_leaders
    from app.services.remote_hr import using_remote

    user = getattr(g, "current_user", None)
    if using_remote():
        leaders = remote_list_team_leaders()
        if user is not None and user.role == "team_leader":
            leaders = [row for row in leaders if row.get("id")]
        result = []
        for leader in leaders:
            people = remote_list_employees({"team_leader_id": leader["id"], "per_page": "200"}, include_sensitive=False)
            items = people.get("items") if isinstance(people, dict) else []
            result.append(
                {
                    "id": leader["id"],
                    "name": leader["name"],
                    "is_active": bool(leader.get("is_active")),
                    "employee_count": int(leader.get("employee_count") or len(items) or 0),
                    "employees": [
                        {
                            "id": person.get("id"),
                            "employee_code": person.get("employee_code"),
                            "full_name": person.get("full_name"),
                            "department_name": person.get("department_name"),
                        }
                        for person in items
                    ],
                }
            )
        return {"leaders": result, "unassigned_count": 0, "unassigned": []}

    counts = dict(db.session.query(Employee.team_leader_id, func.count(Employee.id)).group_by(Employee.team_leader_id).all())
    leaders_query = TeamLeader.query.order_by(TeamLeader.name.asc(), TeamLeader.id.asc())
    if user is not None and user.role == "team_leader":
        leaders_query = leaders_query.filter(TeamLeader.user_id == user.id)
    leaders = []
    for leader in leaders_query.all():
        people = (
            Employee.query.filter_by(team_leader_id=leader.id).order_by(Employee.full_name.asc(), Employee.id.asc()).all()
        )
        leaders.append(
            {
                "id": leader.id,
                "name": leader.name,
                "is_active": bool(leader.is_active),
                "employee_count": int(counts.get(leader.id, 0) or 0),
                "employees": [
                    {
                        "id": person.id,
                        "employee_code": person.employee_code,
                        "full_name": person.full_name,
                        "department_name": person.department.name if person.department else None,
                    }
                    for person in people
                ],
            }
        )
    if user is not None and user.role == "team_leader":
        return {"leaders": leaders, "unassigned_count": 0, "unassigned": []}
    unassigned = Employee.query.filter(Employee.team_leader_id.is_(None)).order_by(Employee.full_name.asc()).all()
    return {
        "leaders": leaders,
        "unassigned_count": len(unassigned),
        "unassigned": [
            {"id": person.id, "employee_code": person.employee_code, "full_name": person.full_name} for person in unassigned
        ],
    }
