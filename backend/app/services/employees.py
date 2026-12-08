from flask import g
from sqlalchemy import func, or_, text
from sqlalchemy.exc import IntegrityError

from app.constants import ADMIN_ROLES
from app.extensions import db
from app.models import ActivityLog, Attendance, Department, Employee, LeaveRequest, LineOfBusiness, Payroll
from app.services.team_leaders import apply_team_leader, leader_changes
from app.services.activity import log_activity
from app.services.common import like_pattern, query_int
from app.services.errors import ServiceError
from app.utils.csv_export import csv_response
from app.utils.files import remove_photo, save_photo
from app.utils.money import quantize_money
from app.utils.pagination import paginate
from app.utils.timeutil import local_today
from app.utils.validators import _optional_int, truthy, validate_contact, validate_employee

CONTACT_FIELDS = (
    "phone",
    "address",
    "emergency_contact_name",
    "emergency_contact_phone",
    "emergency_contact_relationship",
)


def _get(employee_id):
    if isinstance(employee_id, str) and employee_id.isdigit():
        employee_id = int(employee_id)
    employee = db.session.get(Employee, employee_id)
    if employee is None:
        raise ServiceError("Employee not found.", 404)
    return employee


def _assert_lob(lob_id):
    if lob_id is None:
        return
    if db.session.get(LineOfBusiness, lob_id) is None:
        raise ServiceError("Please correct the highlighted fields.", 422, {"lob_id": "Choose a line of business."})


def _assert_department(department_id):
    if department_id is None:
        return
    if db.session.get(Department, department_id) is None:
        raise ServiceError("Please correct the highlighted fields.", 422, {"department_id": "Department not found."})


def _assert_bp(bp_id, current_id=None):
    if not bp_id:
        return
    query = Employee.query.filter(func.lower(Employee.external_ref) == bp_id.lower())
    if current_id:
        query = query.filter(Employee.id != current_id)
    if query.first():
        raise ServiceError(
            "Please correct the highlighted fields.",
            422,
            {"external_ref": "This BP ID is already used by another employee."},
        )


def _assert_email(email, current_id=None):
    query = Employee.query.filter(func.lower(Employee.email) == email.lower())
    if current_id:
        query = query.filter(Employee.id != current_id)
    if query.first():
        raise ServiceError(
            "Please correct the highlighted fields.",
            422,
            {"email": "An employee with this email already exists."},
        )


def allocate_employee_code():
    updated = db.session.execute(
        text(
            "UPDATE system_settings SET value = CAST(CAST(value AS INTEGER) + 1 AS TEXT) "
            "WHERE key = 'employee_seq'"
        )
    )
    if updated.rowcount != 1:
        raise ServiceError("Employee numbering is not initialized.", 500)
    value = db.session.execute(text("SELECT value FROM system_settings WHERE key = 'employee_seq'")).scalar()
    return f"EMP-{int(value):04d}"


def filtered_employees(args):
    query = Employee.query
    search = str(args.get("search") or "").strip()[:100]
    if search:
        pattern = like_pattern(search)
        query = query.filter(
            or_(
                Employee.full_name.ilike(pattern, escape="\\"),
                Employee.email.ilike(pattern, escape="\\"),
                Employee.employee_code.ilike(pattern, escape="\\"),
                Employee.phone.ilike(pattern, escape="\\"),
                Employee.job_title.ilike(pattern, escape="\\"),
            )
        )
    department_id = query_int(args, "department_id")
    if department_id:
        query = query.filter(Employee.department_id == department_id)
    team_leader_id = query_int(args, "team_leader_id")
    if team_leader_id:
        query = query.filter(Employee.team_leader_id == team_leader_id)
    status = str(args.get("status") or "").strip()
    if status:
        if status not in ("active", "inactive"):
            raise ServiceError("Invalid status filter.", 422, {"status": "Choose active or inactive."})
        query = query.filter(Employee.employment_status == status)
    sort = str(args.get("sort") or "name")
    order = str(args.get("order") or "asc")
    columns = {
        "name": Employee.full_name,
        "code": Employee.employee_code,
        "joining_date": Employee.joining_date,
        "created_at": Employee.created_at,
    }
    column = columns.get(sort, Employee.full_name)
    direction = column.desc() if order == "desc" else column.asc()
    return query.order_by(direction, Employee.id.asc())


def _for_viewer(data, own=False):
    from app.services.remote_hr import PERSONAL_FIELDS

    user = g.current_user
    if user.role == "team_leader":
        data.pop("salary", None)
        if not own:
            for field in PERSONAL_FIELDS:
                data.pop(field, None)
    elif user.role not in ADMIN_ROLES and not own:
        data.pop("salary", None)
    return data


def _assert_directory_reader():
    if g.current_user.role == "employee":
        raise ServiceError("You do not have permission to view the employee directory.", 403)


def _assert_can_view(employee):
    user = g.current_user
    if user.role in ADMIN_ROLES:
        return
    if user.role == "team_leader":
        from app.services.team_leaders import employee_ids_for_leader

        allowed = set(employee_ids_for_leader(user))
        if employee.id == user.employee_id or employee.id in allowed:
            return
        raise ServiceError("Employee not found.", 404)
    if user.role == "employee" and employee.id == user.employee_id:
        return
    raise ServiceError("You do not have permission to view this employee.", 403)


def _directory_query(args):
    query = filtered_employees(args)
    if g.current_user.role == "team_leader":
        from app.services.team_leaders import employee_ids_for_leader

        allowed = employee_ids_for_leader(g.current_user) or [-1]
        query = query.filter(Employee.id.in_(allowed))
    return query


def own_profile():
    from app.services.remote_hr import own_basic_salary, own_employee_id, using_remote

    user = g.current_user
    employee_id = own_employee_id() if using_remote() else user.employee_id
    if not employee_id:
        raise ServiceError("Your account is not linked to an employee record.", 404)
    data = get_employee(employee_id, include_sensitive=True)
    if user.role == "employee":
        amount = own_basic_salary()
        if amount is not None:
            data["salary"] = amount
        elif "salary" not in data:
            data["salary"] = None
    return data


def list_employees(args, include_sensitive):
    from app.services.remote_hr import list_employees as remote_list
    from app.services.remote_hr import using_remote

    _assert_directory_reader()
    show_salary = include_sensitive and g.current_user.role in ADMIN_ROLES
    if using_remote():
        return remote_list(args, show_salary)
    return paginate(_directory_query(args), lambda employee: _for_viewer(employee.to_dict(include_sensitive=show_salary)))


def employee_options():
    from app.services.remote_hr import using_remote, _rows, _employee_dict
    if using_remote():
        rows = _rows("/rest/v1/employees?select=*,team_leaders(name)&order=full_name.asc&limit=2000")
        return [
            {
                "id": row.get("id"), "full_name": row.get("full_name"),
                "employee_code": row.get("employee_code"), "department_id": row.get("department_id"),
                "team_leader_id": row.get("team_leader_id"),
                "team_leader_name": (row.get("team_leaders") or {}).get("name"),
                "job_title": row.get("job_title"), "employment_status": row.get("status"),
                "email": row.get("email"), "has_account": bool(row.get("user_id")),
            } for row in rows
        ]
    from app.models import User

    linked_ids = {
        row[0]
        for row in db.session.query(User.employee_id).filter(User.employee_id.isnot(None)).all()
    }
    rows = Employee.query.order_by(Employee.full_name.asc()).limit(2000).all()
    return [
        {
            "id": employee.id,
            "full_name": employee.full_name,
            "employee_code": employee.employee_code,
            "department_id": employee.department_id,
            "team_leader_id": employee.team_leader_id,
            "team_leader_name": employee.team_leader.name if employee.team_leader else None,
            "job_title": employee.job_title,
            "employment_status": employee.employment_status,
            "email": employee.email,
            "has_account": employee.id in linked_ids,
        }
        for employee in rows
    ]


def get_employee(employee_id, include_sensitive):
    from app.services.remote_hr import get_employee as remote_get
    from app.services.remote_hr import using_remote

    if using_remote():
        from app.services.remote_hr import own_employee_id

        own = str(employee_id) == str(own_employee_id() or "")
        show_salary = include_sensitive and (g.current_user.role in ADMIN_ROLES or (own and g.current_user.role == "employee"))
        return remote_get(str(employee_id), show_salary)
    from app.services.identity import identity_fields

    employee = _get(employee_id)
    _assert_can_view(employee)
    own = employee.id == g.current_user.employee_id
    show_salary = include_sensitive and (g.current_user.role in ADMIN_ROLES or (own and g.current_user.role == "employee"))
    data = _for_viewer(employee.to_dict(include_sensitive=show_salary), own=own)
    data.update(identity_fields(employee.id))
    history = leader_changes(employee_id)
    data["team_leader_changes"] = history
    data["team_leader_history"] = history
    return data


def _leader_from_request(data, errors):
    if "team_leader_id" not in data and "team_leader_reason" not in data:
        return None, None, False
    leader_id = _optional_int(data.get("team_leader_id"), "team_leader_id", errors)
    return leader_id, data.get("team_leader_reason"), True


def _apply_fields(employee, cleaned):
    changed = []
    for key, value in cleaned.items():
        current = getattr(employee, key)
        if key == "salary":
            current = quantize_money(current)
        if current != value:
            changed.append(key)
            setattr(employee, key, value)
    return changed


def _own_local_leader_ids():
    from app.models import TeamLeader

    user = g.current_user
    if user is None or user.role != "team_leader":
        return []
    return [
        row.id
        for row in TeamLeader.query.filter(TeamLeader.user_id == user.id, TeamLeader.is_active.is_(True)).all()
    ]


def create_employee(data, photo_file=None):
    from app.services.remote_hr import create_employee as remote_create, using_remote
    if using_remote():
        return remote_create(data, photo_file)
    if g.current_user.role not in (*ADMIN_ROLES, "team_leader"):
        raise ServiceError("You do not have permission to create employees.", 403)
    data = dict(data or {})
    if g.current_user.role == "team_leader":
        own_leaders = _own_local_leader_ids()
        if not own_leaders:
            raise ServiceError("Your account is not linked to a team leader record.", 403)
        data["team_leader_id"] = own_leaders[0]
        if not str(data.get("team_leader_reason") or "").strip():
            data["team_leader_reason"] = "Assigned to own team by team leader."
        data["salary"] = data.get("salary") or 0
    cleaned = validate_employee(data)
    errors = {}
    leader_id, reason, sent = _leader_from_request(data, errors)
    if errors:
        raise ServiceError("Please correct the highlighted fields.", 422, errors)
    if g.current_user.role == "team_leader":
        own_leaders = _own_local_leader_ids()
        leader_id = own_leaders[0]
        if not reason or len(str(reason).strip()) < 3:
            reason = "Assigned to own team by team leader."
        cleaned["salary"] = 0
    if not leader_id:
        raise ServiceError("Every employee needs an active team leader.", 422, {"team_leader_id": "Choose an active team leader."})
    _assert_department(cleaned["department_id"])
    _assert_lob(cleaned.get("lob_id"))
    _assert_email(cleaned["email"])
    _assert_bp(cleaned.get("external_ref"))
    directory_id = cleaned.pop("supabase_employee_id", None)
    photo_name = save_photo(photo_file) if photo_file else None
    try:
        from app.services.identity import remember_identity

        employee = Employee(employee_code=allocate_employee_code(), photo_path=photo_name, **cleaned)
        db.session.add(employee)
        db.session.flush()
        remember_identity(employee, directory_id, update_supabase=True)
        apply_team_leader(employee, leader_id, reason)
        log_activity(
            "create",
            "employee",
            entity_id=employee.id,
            employee_id=employee.id,
            details=f"Created employee {employee.employee_code} ({employee.full_name}).",
        )
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        remove_photo(photo_name)
        message = str(getattr(exc, "orig", exc)).lower()
        field = "external_ref" if "external_ref" in message or "identity" in message else "email"
        label = "This BP ID is already used by another employee." if field == "external_ref" else "An employee with this email already exists."
        raise ServiceError("Please correct the highlighted fields.", 422, {field: label}) from exc
    except Exception:
        db.session.rollback()
        remove_photo(photo_name)
        raise
    return employee.to_dict(include_sensitive=True)


def update_employee(employee_id, data, photo_file=None):
    from app.services.remote_hr import update_employee as remote_update, using_remote
    if using_remote():
        return remote_update(employee_id, data, photo_file)
    if g.current_user.role not in (*ADMIN_ROLES, "team_leader"):
        raise ServiceError("You do not have permission to update employees.", 403)
    employee = _get(employee_id)
    if g.current_user.role == "team_leader":
        from app.services.team_leaders import employee_ids_for_leader

        allowed = set(employee_ids_for_leader(g.current_user))
        if employee.id not in allowed:
            raise ServiceError("Employee not found.", 404)
        own_leaders = _own_local_leader_ids()
        if not own_leaders:
            raise ServiceError("Your account is not linked to a team leader record.", 403)
        data = dict(data or {})
        data["team_leader_id"] = own_leaders[0]
        data["team_leader_reason"] = data.get("team_leader_reason") or "Kept on own team by team leader."
        data["salary"] = employee.salary
    cleaned = validate_employee(data)
    errors = {}
    leader_id, reason, sent = _leader_from_request(data, errors)
    if errors:
        raise ServiceError("Please correct the highlighted fields.", 422, errors)
    _assert_department(cleaned["department_id"])
    _assert_lob(cleaned.get("lob_id"))
    _assert_email(cleaned["email"], employee.id)
    _assert_bp(cleaned.get("external_ref"), employee.id)
    directory_id = cleaned.pop("supabase_employee_id", None)
    changed = _apply_fields(employee, cleaned)
    if sent and not leader_id:
        raise ServiceError("Every employee needs an active team leader.", 422, {"team_leader_id": "Choose an active team leader."})
    if not sent and not employee.team_leader_id:
        raise ServiceError("Every employee needs an active team leader.", 422, {"team_leader_id": "Choose an active team leader."})
    if g.current_user.role == "team_leader" and sent and leader_id not in _own_local_leader_ids():
        raise ServiceError("Team leaders can only manage people on their own team.", 403, {"team_leader_id": "You cannot move this person to another team."})
    if sent and apply_team_leader(employee, leader_id, reason):
        changed.append("team_leader")
    new_photo = None
    old_photo = employee.photo_path
    try:
        if photo_file:
            new_photo = save_photo(photo_file)
            employee.photo_path = new_photo
            changed.append("photo")
        elif truthy(data.get("remove_photo")) and employee.photo_path:
            employee.photo_path = None
            changed.append("photo")
        from app.services.identity import remember_identity

        remember_identity(employee, directory_id, update_supabase="supabase_employee_id" in (data or {}))
        if changed:
            label = ", ".join(changed)
            log_activity(
                "update",
                "employee",
                entity_id=employee.id,
                employee_id=employee.id,
                details=f"Updated employee {employee.employee_code} ({employee.full_name}). Changed: {label}.",
            )
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        remove_photo(new_photo)
        message = str(getattr(exc, "orig", exc)).lower()
        field = "external_ref" if "external_ref" in message or "identity" in message else "email"
        label = "This BP ID is already used by another employee." if field == "external_ref" else "An employee with this email already exists."
        raise ServiceError("Please correct the highlighted fields.", 422, {field: label}) from exc
    except Exception:
        db.session.rollback()
        remove_photo(new_photo)
        raise
    if new_photo and old_photo and old_photo != new_photo:
        remove_photo(old_photo)
    elif truthy(data.get("remove_photo")) and not photo_file and old_photo and employee.photo_path is None:
        remove_photo(old_photo)
    return employee.to_dict(include_sensitive=True)


def update_own_contact(user, data, photo_file=None):
    from app.services.remote_hr import update_own_employee_contact, using_remote
    if using_remote():
        return update_own_employee_contact(data, photo_file)
    if not user.employee_id:
        raise ServiceError("Your account is not linked to an employee record.", 404)
    employee = _get(user.employee_id)
    cleaned = validate_contact(data)
    changed = _apply_fields(employee, cleaned)
    new_photo = None
    old_photo = employee.photo_path
    try:
        if photo_file:
            new_photo = save_photo(photo_file)
            employee.photo_path = new_photo
            changed.append("photo")
        elif truthy(data.get("remove_photo")) and employee.photo_path:
            employee.photo_path = None
            changed.append("photo")
        if changed:
            log_activity(
                "update",
                "employee",
                entity_id=employee.id,
                employee_id=employee.id,
                details=f"Updated contact details for {employee.employee_code} ({employee.full_name}).",
            )
        db.session.commit()
    except Exception:
        db.session.rollback()
        remove_photo(new_photo)
        raise
    if new_photo and old_photo and old_photo != new_photo:
        remove_photo(old_photo)
    elif employee.photo_path is None and old_photo and not photo_file:
        remove_photo(old_photo)
    return employee.to_dict(include_sensitive=True)


def assign_department(employee_id, department_id):
    from app.services.remote_hr import assign_shared_department, using_remote
    from app.utils.validators import UUID_RE

    if using_remote() and UUID_RE.match(str(employee_id)):
        return assign_shared_department(employee_id, department_id)

    employee = _get(employee_id)
    if department_id in (None, ""):
        department_name = "Unassigned"
        employee.department_id = None
    else:
        try:
            department_key = int(department_id)
        except (TypeError, ValueError) as exc:
            raise ServiceError("Department not found.", 422, {"department_id": "Department not found."}) from exc
        department = db.session.get(Department, department_key)
        if department is None:
            raise ServiceError("Department not found.", 422, {"department_id": "Department not found."})
        employee.department_id = department.id
        department_name = department.name
    log_activity(
        "assign_department",
        "employee",
        entity_id=employee.id,
        employee_id=employee.id,
        details=f"Assigned {employee.employee_code} ({employee.full_name}) to {department_name}.",
    )
    db.session.commit()
    return employee.to_dict(include_sensitive=True)


def delete_employee(employee_id):
    from app.services.remote_hr import using_remote
    if using_remote():
        from app.services.supabase_api import supabase_request
        from urllib.parse import quote
        from app.services.remote_hr import _rows
        rows = _rows("/rest/v1/employees?select=id&id=eq." + quote(str(employee_id), safe=""))
        if not rows:
            raise ServiceError("Employee not found.", 404)
        supabase_request("PATCH", "/rest/v1/employees?id=eq." + quote(str(employee_id), safe=""),
                         {"status": "inactive"}, {"Prefer": "return=minimal"})
        return
    employee = _get(employee_id)
    if employee.user_account is not None:
        raise ServiceError(
            "This employee has a user account. Unlink or deactivate that account before deleting the employee.",
            409,
        )
    has_history = (
        Attendance.query.filter_by(employee_id=employee.id).first()
        or LeaveRequest.query.filter_by(employee_id=employee.id).first()
        or Payroll.query.filter_by(employee_id=employee.id).first()
    )
    if has_history:
        raise ServiceError(
            "This employee has attendance, leave, or payroll records. Set their status to inactive instead of deleting.",
            409,
        )
    Department.query.filter_by(manager_id=employee.id).update({Department.manager_id: None})
    ActivityLog.query.filter_by(employee_id=employee.id).update({ActivityLog.employee_id: None})
    photo = employee.photo_path
    code = employee.employee_code
    name = employee.full_name
    db.session.delete(employee)
    log_activity("delete", "employee", entity_id=employee_id, details=f"Deleted employee {code} ({name}).")
    db.session.commit()
    remove_photo(photo)


def export_employees_csv(args):
    from app.services.remote_hr import export_shared_employees, using_remote

    _assert_directory_reader()
    limited = g.current_user.role == "team_leader"
    rows = []
    if using_remote():
        show_salary = g.current_user.role in ADMIN_ROLES
        for employee in export_shared_employees(args, include_sensitive=show_salary):
            shared = [
                employee.get("employee_code") or "",
                employee.get("full_name") or "",
                employee.get("email") or "",
                employee.get("phone") or "",
                employee.get("department_name") or "",
                employee.get("team_leader_name") or "",
                employee.get("job_title") or "",
                employee.get("employment_type") or "",
                employee.get("joining_date") or "",
                employee.get("employment_status") or "",
            ]
            if limited:
                rows.append(shared)
                continue
            salary = employee.get("salary")
            rows.append(
                shared
                + [
                    employee.get("address") or "",
                    employee.get("gender") or "",
                    employee.get("date_of_birth") or "",
                    employee.get("nationality") or "",
                    "" if salary is None else f"{quantize_money(salary):.2f}",
                    employee.get("source_status") or "",
                    employee.get("external_ref") or "",
                    employee.get("emergency_contact_name") or "",
                    employee.get("emergency_contact_phone") or "",
                    employee.get("emergency_contact_relationship") or "",
                ]
            )
    else:
        for employee in _directory_query(args).limit(10000).all():
            shared = [
                employee.employee_code,
                employee.full_name,
                employee.email,
                employee.phone or "",
                employee.department.name if employee.department else "",
                employee.team_leader.name if employee.team_leader else "",
                employee.job_title,
                employee.employment_type,
                employee.joining_date.isoformat(),
                employee.employment_status,
            ]
            if limited:
                rows.append(shared)
                continue
            rows.append(
                shared
                + [
                    employee.address or "",
                    employee.gender or "",
                    employee.date_of_birth.isoformat() if employee.date_of_birth else "",
                    employee.nationality or "",
                    f"{quantize_money(employee.salary):.2f}",
                    employee.source_status or "",
                    employee.external_ref or "",
                    employee.emergency_contact_name or "",
                    employee.emergency_contact_phone or "",
                    employee.emergency_contact_relationship or "",
                ]
            )
    work_headers = [
        "Employee ID",
        "Full Name",
        "Email",
        "Phone",
        "Department",
        "Team Leader",
        "Job Title",
        "Employment Type",
        "Joining Date",
        "Status",
    ]
    sensitive_headers = [
        "Address",
        "Gender",
        "Date of Birth",
        "Nationality",
        "Salary",
        "Roster Status",
        "BP ID",
        "Emergency Contact",
        "Emergency Phone",
        "Emergency Relationship",
    ]
    return csv_response(
        f"employees-{local_today().isoformat()}.csv",
        work_headers if limited else work_headers + sensitive_headers,
        rows,
    )
