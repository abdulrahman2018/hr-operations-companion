from sqlalchemy import func
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.models import Department, Employee
from app.services.activity import log_activity
from app.services.errors import ServiceError
from app.utils.csv_export import csv_response
from app.utils.timeutil import local_today
from app.utils.validators import UUID_RE, validate_department


def _get(department_id):
    department = db.session.get(Department, department_id)
    if department is None:
        raise ServiceError("Department not found.", 404)
    return department


def _counts():
    rows = db.session.query(Employee.department_id, func.count(Employee.id)).group_by(Employee.department_id).all()
    return {department_id: count for department_id, count in rows}


def _serialize(department, counts=None):
    if counts is None:
        counts = _counts()
    data = department.to_dict()
    data["employee_count"] = int(counts.get(department.id, 0) or 0)
    data["is_active"] = True
    return data


def _assert_name_available(name, current_id=None):
    query = Department.query.filter(func.lower(Department.name) == name.lower())
    if current_id:
        query = query.filter(Department.id != current_id)
    if query.first():
        raise ServiceError(
            "Please correct the highlighted fields.",
            422,
            {"name": "A department with this name already exists."},
        )


def _assert_manager(manager_id):
    if manager_id is None:
        return
    manager = db.session.get(Employee, manager_id)
    if manager is None:
        raise ServiceError("Please correct the highlighted fields.", 422, {"manager_id": "Manager not found."})
    if manager.employment_status != "active":
        raise ServiceError(
            "Please correct the highlighted fields.",
            422,
            {"manager_id": "Choose an active employee as the manager."},
        )


def list_departments(source=None):
    from flask import g

    from app.services.remote_hr import list_shared_departments, using_remote

    user = getattr(g, "current_user", None)
    requested = str(source or "").lower()
    remote = using_remote()

    # Shared directory is the source of truth whenever Supabase is configured,
    # unless an explicit local read is requested (tests / legacy tooling).
    if remote and requested != "local":
        active_only = requested == "shared" or (user is not None and user.role == "team_leader")
        return list_shared_departments(active_only=active_only)

    counts = _counts()
    if user is not None and user.role == "team_leader":
        from app.services.team_leaders import employee_ids_for_leader

        allowed = employee_ids_for_leader(user) or [-1]
        counts = dict(
            db.session.query(Employee.department_id, func.count(Employee.id))
            .filter(Employee.id.in_(allowed))
            .group_by(Employee.department_id)
            .all()
        )
    rows = Department.query.options(joinedload(Department.manager)).order_by(Department.name.asc()).all()
    return [_serialize(row, counts) for row in rows]


def create_department(data):
    from app.services.remote_hr import using_remote
    from app.services.supabase_repo import insert_row, require_remote_ops

    if using_remote():
        require_remote_ops("Departments")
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
        code = str((data or {}).get("department_code") or "").strip().upper()
        if not code:
            # Shared departments.department_code is NOT NULL in Supabase.
            slug = "".join(ch if ch.isalnum() else "-" for ch in name.upper()).strip("-")
            code = (slug or "DEPT")[:40]
        if len(code) > 40:
            raise ServiceError(
                "Please correct the highlighted fields.",
                422,
                {"department_code": "Department code must be 40 characters or fewer."},
            )
        payload = {
            "name": name,
            "description": description,
            "is_active": True,
            "department_code": code,
        }
        manager_id = str((data or {}).get("manager_id") or "").strip() or None
        if manager_id:
            if not UUID_RE.match(manager_id):
                raise ServiceError(
                    "Please correct the highlighted fields.",
                    422,
                    {"manager_id": "Manager not found."},
                )
            payload["manager_employee_id"] = manager_id
        row = insert_row("departments", payload)
        log_activity("create", "department", entity_id=None, details=f"Created shared department {row.get('name')}.")
        return {
            "id": row.get("id"),
            "name": row.get("name"),
            "department_code": row.get("department_code") or "",
            "description": row.get("description"),
            "is_active": bool(row.get("is_active", True)),
            "manager_id": row.get("manager_employee_id"),
            "manager_name": None,
            "employee_count": 0,
            "source": "supabase",
        }

    cleaned = validate_department(data)
    _assert_name_available(cleaned["name"])
    _assert_manager(cleaned["manager_id"])
    department = Department(**cleaned)
    db.session.add(department)
    db.session.flush()
    log_activity("create", "department", entity_id=department.id, details=f"Created department {department.name}.")
    db.session.commit()
    return _serialize(department)


def update_department(department_id, data):
    from app.services.remote_hr import update_shared_department, using_remote

    if using_remote() and UUID_RE.match(str(department_id)):
        return update_shared_department(department_id, data)

    try:
        local_id = int(department_id)
    except (TypeError, ValueError) as exc:
        raise ServiceError("Department not found.", 404) from exc

    department = _get(local_id)
    cleaned = validate_department(data)
    _assert_name_available(cleaned["name"], department.id)
    _assert_manager(cleaned["manager_id"])
    for key, value in cleaned.items():
        setattr(department, key, value)
    log_activity("update", "department", entity_id=department.id, details=f"Updated department {department.name}.")
    db.session.commit()
    return _serialize(department)


def export_departments_csv():
    rows = [
        [
            department.get("department_code") or "",
            department["name"],
            department.get("description") or "",
            "Active" if department.get("is_active", True) else "Inactive",
            department.get("manager_name") or "",
            department["employee_count"],
        ]
        for department in list_departments()
    ]
    return csv_response(
        f"departments-{local_today().isoformat()}.csv",
        ["Department ID", "Name", "Description", "Status", "Manager", "Employees"],
        rows,
    )


def delete_department(department_id):
    from app.services.remote_hr import delete_shared_department, using_remote

    if using_remote() and UUID_RE.match(str(department_id)):
        return delete_shared_department(department_id)

    try:
        local_id = int(department_id)
    except (TypeError, ValueError) as exc:
        raise ServiceError("Department not found.", 404) from exc

    department = _get(local_id)
    assigned = Employee.query.filter_by(department_id=department.id).count()
    if assigned:
        raise ServiceError(
            "Reassign or remove this department's employees before deleting it.",
            409,
        )
    name = department.name
    db.session.delete(department)
    log_activity("delete", "department", entity_id=local_id, details=f"Deleted department {name}.")
    db.session.commit()
