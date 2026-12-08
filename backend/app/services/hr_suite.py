from datetime import datetime

from flask import g

from app.constants import ADMIN_ROLES
from app.extensions import db
from app.models import Employee, LeaveRequest
from app.models.hr_suite import (
    Appraisal,
    BenefitEnrollment,
    BenefitPlan,
    Candidate,
    Course,
    CourseEnrollment,
    DisciplinaryCase,
    EmployeeCertification,
    EmployeeDocument,
    EquipmentIssue,
    ExpenseClaim,
    GrievanceCase,
    HeadcountPlan,
    HrLetter,
    Interview,
    JobVacancy,
    LifecycleChange,
    Objective,
    OffboardingCase,
    OnboardingCase,
    OnboardingTask,
    OvertimeRequest,
    ScheduleTemplate,
    ServiceCase,
    WorkSite,
)
from datetime import date as date_cls

from app.services.activity import log_activity
from app.services.errors import ServiceError
from app.utils.money import parse_decimal, quantize_money

ADMIN = set(ADMIN_ROLES)


class Field:
    def __init__(self, name, kind, required=True, choices=None, maximum=None, model=None):
        self.name = name
        self.kind = kind
        self.required = required
        self.choices = choices
        self.maximum = maximum
        self.model = model


class Spec:
    def __init__(self, model, label, fields, roles, owner_scoped=False, default_status=None, owner_statuses=None):
        self.model = model
        self.label = label
        self.fields = fields
        self.roles = roles
        self.owner_scoped = owner_scoped
        self.default_status = default_status
        self.owner_statuses = owner_statuses or ()


SPECS = {
    "vacancies": Spec(
        JobVacancy,
        "job vacancy",
        [
            Field("title", "text", maximum=120),
            Field("department_name", "text", required=False, maximum=120),
            Field("openings", "int", maximum=100),
            Field("status", "choice", choices=("open", "closed")),
            Field("description", "text", required=False, maximum=1000),
        ],
        ADMIN,
    ),
    "candidates": Spec(
        Candidate,
        "candidate",
        [
            Field("vacancy_id", "fk", model=JobVacancy),
            Field("full_name", "text", maximum=120),
            Field("email", "text", required=False, maximum=120),
            Field("phone", "text", required=False, maximum=30),
            Field("stage", "choice", choices=("applied", "screening", "interview", "offer", "hired", "rejected")),
            Field("notes", "text", required=False, maximum=1000),
        ],
        ADMIN,
    ),
    "interviews": Spec(
        Interview,
        "interview",
        [
            Field("candidate_id", "fk", model=Candidate),
            Field("scheduled_at", "datetime"),
            Field("interviewer", "text", maximum=120),
            Field("outcome", "choice", choices=("scheduled", "completed", "no_show", "passed", "failed")),
            Field("notes", "text", required=False, maximum=1000),
        ],
        ADMIN,
    ),
    "onboarding": Spec(
        OnboardingCase,
        "onboarding case",
        [
            Field("employee_id", "employee"),
            Field("start_date", "date"),
            Field("status", "choice", choices=("in_progress", "completed")),
            Field("notes", "text", required=False, maximum=1000),
        ],
        ADMIN,
    ),
    "onboarding-tasks": Spec(
        OnboardingTask,
        "onboarding task",
        [
            Field("case_id", "fk", model=OnboardingCase),
            Field("title", "text", maximum=160),
            Field("due_date", "date", required=False),
            Field("done", "bool"),
        ],
        ADMIN,
    ),
    "offboarding": Spec(
        OffboardingCase,
        "offboarding case",
        [
            Field("employee_id", "employee"),
            Field("kind", "choice", choices=("resignation", "termination")),
            Field("last_day", "date"),
            Field("status", "choice", choices=("open", "clearance", "closed")),
            Field("clearance", "text", required=False, maximum=1000),
            Field("assets_returned", "bool"),
        ],
        ADMIN,
    ),
    "appraisals": Spec(
        Appraisal,
        "appraisal",
        [
            Field("employee_id", "employee"),
            Field("period", "text", maximum=40),
            Field("rating", "int", maximum=5),
            Field("summary", "text", required=False, maximum=1000),
            Field("status", "choice", choices=("draft", "completed")),
        ],
        ADMIN,
    ),
    "objectives": Spec(
        Objective,
        "objective",
        [
            Field("employee_id", "employee"),
            Field("title", "text", maximum=160),
            Field("target", "text", maximum=160),
            Field("progress", "int", maximum=100),
            Field("status", "choice", choices=("open", "met", "missed")),
        ],
        ADMIN,
    ),
    "courses": Spec(
        Course,
        "course",
        [
            Field("title", "text", maximum=160),
            Field("provider", "text", required=False, maximum=120),
            Field("hours", "int", maximum=400),
        ],
        ADMIN,
    ),
    "enrollments": Spec(
        CourseEnrollment,
        "enrollment",
        [
            Field("course_id", "fk", model=Course),
            Field("employee_id", "employee"),
            Field("status", "choice", choices=("enrolled", "completed", "cancelled")),
            Field("completed_on", "date", required=False),
        ],
        ADMIN,
    ),
    "documents": Spec(
        EmployeeDocument,
        "document",
        [
            Field("employee_id", "employee"),
            Field("category", "choice", choices=("contract", "id", "certificate", "other")),
            Field("title", "text", maximum=160),
            Field("reference", "text", required=False, maximum=80),
            Field("expires_on", "date", required=False),
            Field("file_path", "text", required=False, maximum=255),
            Field("visibility", "choice", required=False, choices=("hr_only", "employee", "manager")),
            Field("version", "int", required=False, maximum=999),
            Field("notes", "text", required=False, maximum=500),
        ],
        ADMIN | {"employee", "team_leader"},
        owner_scoped=True,
    ),
    "benefit-plans": Spec(
        BenefitPlan,
        "benefit plan",
        [
            Field("name", "text", maximum=120),
            Field("provider", "text", required=False, maximum=120),
            Field("category", "choice", choices=("medical", "other")),
        ],
        ADMIN,
    ),
    "benefit-enrollments": Spec(
        BenefitEnrollment,
        "benefit enrollment",
        [
            Field("plan_id", "fk", model=BenefitPlan),
            Field("employee_id", "employee"),
            Field("start_date", "date"),
            Field("status", "choice", choices=("active", "ended")),
        ],
        ADMIN,
    ),
    "expenses": Spec(
        ExpenseClaim,
        "expense claim",
        [
            Field("employee_id", "employee"),
            Field("claim_date", "date"),
            Field("category", "text", maximum=40),
            Field("amount", "money"),
            Field("description", "text", maximum=500),
            Field("status", "choice", choices=("submitted", "approved", "rejected", "paid")),
        ],
        ADMIN | {"employee", "team_leader"},
        owner_scoped=True,
        default_status="submitted",
        owner_statuses=("submitted",),
    ),
    "letters": Spec(
        HrLetter,
        "HR letter",
        [
            Field("employee_id", "employee"),
            Field("letter_type", "choice", choices=("employment", "salary", "experience", "other")),
            Field("purpose", "text", maximum=500),
            Field("status", "choice", choices=("requested", "issued", "declined")),
        ],
        ADMIN | {"employee", "team_leader"},
        owner_scoped=True,
        default_status="requested",
        owner_statuses=("requested",),
    ),
    "disciplinary": Spec(
        DisciplinaryCase,
        "disciplinary case",
        [
            Field("employee_id", "employee"),
            Field("kind", "choice", choices=("warning", "investigation")),
            Field("opened_on", "date"),
            Field("summary", "text", maximum=1000),
            Field("status", "choice", choices=("open", "closed")),
            Field("outcome", "text", required=False, maximum=500),
        ],
        ADMIN,
    ),
    "lifecycle": Spec(
        LifecycleChange,
        "lifecycle change",
        [
            Field("employee_id", "employee"),
            Field(
                "change_type",
                "choice",
                choices=("transfer", "promotion", "salary", "job", "probation", "confirmation", "contract_end", "termination"),
            ),
            Field("effective_date", "date"),
            Field("previous_value", "text", required=False, maximum=160),
            Field("new_value", "text", maximum=160),
            Field("status", "choice", choices=("planned", "applied")),
            Field("notes", "text", required=False, maximum=500),
        ],
        ADMIN,
    ),
    "sites": Spec(
        WorkSite,
        "work site",
        [
            Field("name", "text", maximum=120),
            Field("code", "text", required=False, maximum=40),
            Field("city", "text", required=False, maximum=80),
            Field("address", "text", required=False, maximum=250),
            Field("status", "choice", choices=("active", "inactive")),
        ],
        ADMIN,
    ),
    "headcount": Spec(
        HeadcountPlan,
        "headcount plan",
        [
            Field("site_id", "fk", required=False, model=WorkSite),
            Field("department_name", "text", required=False, maximum=120),
            Field("period", "text", maximum=40),
            Field("target_headcount", "int", maximum=100000),
            Field("allocated_headcount", "int", maximum=100000),
            Field("status", "choice", choices=("draft", "approved", "closed")),
            Field("notes", "text", required=False, maximum=500),
        ],
        ADMIN,
    ),
    "certifications": Spec(
        EmployeeCertification,
        "certification",
        [
            Field("employee_id", "employee"),
            Field("name", "text", maximum=160),
            Field("authority", "text", required=False, maximum=120),
            Field("issued_on", "date", required=False),
            Field("expires_on", "date", required=False),
            Field("status", "choice", choices=("valid", "expired", "revoked")),
            Field("reference", "text", required=False, maximum=80),
        ],
        ADMIN | {"employee", "team_leader"},
        owner_scoped=True,
    ),
    "equipment": Spec(
        EquipmentIssue,
        "equipment issue",
        [
            Field("employee_id", "employee"),
            Field("item_type", "choice", choices=("uniform", "laptop", "headset", "badge", "other")),
            Field("item_name", "text", maximum=160),
            Field("quantity", "int", maximum=100),
            Field("issued_on", "date"),
            Field("returned_on", "date", required=False),
            Field("condition", "choice", choices=("good", "fair", "damaged", "lost")),
            Field("status", "choice", choices=("issued", "returned", "written_off")),
            Field("notes", "text", required=False, maximum=500),
        ],
        ADMIN,
    ),
    "cases": Spec(
        ServiceCase,
        "service case",
        [
            Field("employee_id", "employee"),
            Field("category", "choice", choices=("hr_request", "payroll", "attendance", "it", "facilities", "other")),
            Field("subject", "text", maximum=160),
            Field("details", "text", maximum=1000),
            Field("priority", "choice", choices=("low", "normal", "high", "urgent")),
            Field("status", "choice", choices=("open", "in_progress", "resolved", "closed")),
            Field("resolution", "text", required=False, maximum=1000),
        ],
        ADMIN | {"employee", "team_leader"},
        owner_scoped=True,
        default_status="open",
        owner_statuses=("open",),
    ),
    "grievances": Spec(
        GrievanceCase,
        "grievance case",
        [
            Field("employee_id", "employee"),
            Field("opened_on", "date"),
            Field("subject", "text", maximum=160),
            Field("details", "text", maximum=1000),
            Field("status", "choice", choices=("open", "under_review", "closed")),
            Field("outcome", "text", required=False, maximum=500),
            Field("restricted", "bool"),
        ],
        ADMIN,
    ),
    "schedule-templates": Spec(
        ScheduleTemplate,
        "schedule template",
        [
            Field("name", "text", maximum=120),
            Field("shift_label", "text", maximum=80),
            Field("start_time", "text", maximum=8),
            Field("end_time", "text", maximum=8),
            Field("day_off", "choice", choices=("saturday", "sunday", "monday", "tuesday", "wednesday", "thursday", "friday")),
            Field("rotation_days", "int", maximum=90),
            Field("notes", "text", required=False, maximum=500),
        ],
        ADMIN,
    ),
    "overtime": Spec(
        OvertimeRequest,
        "overtime request",
        [
            Field("employee_id", "employee"),
            Field("work_date", "date"),
            Field("hours", "money"),
            Field("reason", "text", maximum=500),
            Field("status", "choice", choices=("pending", "approved", "rejected")),
            Field("review_note", "text", required=False, maximum=500),
        ],
        ADMIN | {"employee", "team_leader"},
        owner_scoped=True,
        default_status="pending",
        owner_statuses=("pending",),
    ),
}


def _spec(name):
    spec = SPECS.get(name)
    if spec is None:
        raise ServiceError("That record type was not found.", 404)
    if g.current_user.role not in spec.roles:
        raise ServiceError("You do not have permission to perform this action.", 403)
    return spec


def _is_admin():
    return g.current_user.role in ADMIN


def _own_employee():
    if not g.current_user.employee_id:
        raise ServiceError("Your account is not linked to an employee record.", 403)
    return g.current_user.employee_id


def list_records(name):
    from app.services.remote_hr import using_remote

    if using_remote():
        from app.services import remote_hr_suite

        _spec(name)
        return remote_hr_suite.list_records(name)
    spec = _spec(name)
    query = spec.model.query
    if spec.owner_scoped and not _is_admin():
        query = query.filter(spec.model.employee_id == _own_employee())
    rows = query.order_by(spec.model.id.desc()).limit(500).all()
    return [row.to_dict() for row in rows]


def _clean(spec, data, current=None):
    if not isinstance(data, dict):
        raise ServiceError("Send the record details.", 400)
    cleaned = {}
    errors = {}
    admin = _is_admin()
    for field in spec.fields:
        if spec.owner_scoped and not admin and field.name in {"employee_id", "status"}:
            continue
        raw = data.get(field.name)
        if field.kind == "bool":
            cleaned[field.name] = bool(raw)
            continue
        blank = raw is None or (isinstance(raw, str) and not raw.strip())
        if blank:
            if field.required:
                errors[field.name] = "This field is required."
            else:
                cleaned[field.name] = None
            continue
        if field.kind == "text":
            text = str(raw).strip()
            if field.maximum and len(text) > field.maximum:
                errors[field.name] = f"Use at most {field.maximum} characters."
            else:
                cleaned[field.name] = text
        elif field.kind == "choice":
            value = str(raw).strip()
            if value not in field.choices:
                errors[field.name] = "Choose a valid option."
            else:
                cleaned[field.name] = value
        elif field.kind == "int":
            try:
                number = int(raw)
            except (TypeError, ValueError):
                errors[field.name] = "Enter a whole number."
                continue
            if number < 0 or (field.maximum and number > field.maximum) or (field.name == "rating" and number < 1):
                errors[field.name] = "Enter a number in the allowed range."
            else:
                cleaned[field.name] = number
        elif field.kind == "money":
            amount = parse_decimal(raw)
            if amount is None or amount <= 0:
                errors[field.name] = "Enter an amount greater than zero."
            else:
                cleaned[field.name] = quantize_money(amount)
        elif field.kind == "date":
            try:
                cleaned[field.name] = datetime.strptime(str(raw)[:10], "%Y-%m-%d").date()
            except ValueError:
                errors[field.name] = "Enter a valid date."
        elif field.kind == "datetime":
            text = str(raw).strip().replace("Z", "")
            parsed = None
            for pattern in ("%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M"):
                try:
                    parsed = datetime.strptime(text[:19], pattern)
                    break
                except ValueError:
                    continue
            if parsed is None:
                errors[field.name] = "Enter a date and time."
            else:
                cleaned[field.name] = parsed
        elif field.kind == "employee":
            try:
                employee_id = int(raw)
            except (TypeError, ValueError):
                errors[field.name] = "Choose an employee."
                continue
            if db.session.get(Employee, employee_id) is None:
                errors[field.name] = "Choose an employee."
            else:
                cleaned[field.name] = employee_id
        elif field.kind == "fk":
            try:
                foreign_id = int(raw)
            except (TypeError, ValueError):
                errors[field.name] = "Choose a valid record."
                continue
            if db.session.get(field.model, foreign_id) is None:
                errors[field.name] = "Choose a valid record."
            else:
                cleaned[field.name] = foreign_id
    if spec.owner_scoped and not admin:
        cleaned["employee_id"] = _own_employee()
        if "status" in {field.name for field in spec.fields}:
            cleaned["status"] = current.status if current is not None else spec.default_status
    if errors:
        raise ServiceError("Please correct the highlighted fields.", 422, errors)
    return cleaned


def _apply_lifecycle_side_effects(row):
    """When a lifecycle change is marked applied, update the employee master record."""
    if row.status != "applied":
        return
    employee = db.session.get(Employee, row.employee_id)
    if employee is None:
        return
    change = row.change_type
    value = (row.new_value or "").strip()
    if change == "job":
        row.previous_value = row.previous_value or employee.job_title
        employee.job_title = value[:120]
    elif change == "salary":
        amount = parse_decimal(value)
        if amount is None or amount < 0:
            raise ServiceError("Enter a valid salary amount in the new value field.", 422, {"new_value": "Enter a valid salary."})
        row.previous_value = row.previous_value or str(employee.salary)
        employee.salary = quantize_money(amount)
    elif change == "promotion":
        row.previous_value = row.previous_value or employee.job_title
        employee.job_title = value[:120]
    elif change == "transfer":
        # new_value may be a department id or name
        from app.models import Department

        dept = None
        if value.isdigit():
            dept = db.session.get(Department, int(value))
        if dept is None:
            dept = Department.query.filter(Department.name.ilike(value)).first()
        if dept is None:
            raise ServiceError("Transfer new value must be a department id or exact department name.", 422, {"new_value": "Choose a valid department."})
        row.previous_value = row.previous_value or (employee.department.name if employee.department else None)
        employee.department_id = dept.id
    elif change == "probation":
        try:
            employee.probation_end = date_cls.fromisoformat(value[:10])
        except ValueError as exc:
            raise ServiceError("Probation new value must be a date (YYYY-MM-DD).", 422, {"new_value": "Enter a date."}) from exc
        row.previous_value = row.previous_value or (employee.probation_end.isoformat() if employee.probation_end else None)
    elif change == "confirmation":
        employee.confirmation_date = row.effective_date
        if not employee.probation_end:
            employee.probation_end = row.effective_date
    elif change == "contract_end":
        try:
            employee.contract_end = date_cls.fromisoformat(value[:10]) if value else row.effective_date
        except ValueError as exc:
            raise ServiceError("Contract end new value must be a date (YYYY-MM-DD).", 422, {"new_value": "Enter a date."}) from exc
    elif change == "termination":
        employee.employment_status = "inactive"
        employee.termination_date = row.effective_date
        existing = OffboardingCase.query.filter_by(employee_id=employee.id).filter(OffboardingCase.status != "closed").first()
        if existing is None:
            db.session.add(
                OffboardingCase(
                    employee_id=employee.id,
                    kind="termination",
                    last_day=row.effective_date,
                    status="open",
                    clearance=row.notes,
                    assets_returned=False,
                )
            )


def create_record(name, data):
    from app.services.remote_hr import using_remote

    if using_remote():
        from app.services import remote_hr_suite

        _spec(name)
        return remote_hr_suite.create_record(name, data)
    spec = _spec(name)
    cleaned = _clean(spec, data)
    if name == "documents" and cleaned.get("version") is None:
        cleaned["version"] = 1
    if name == "documents" and not cleaned.get("visibility"):
        cleaned["visibility"] = "hr_only"
    row = spec.model(**cleaned)
    db.session.add(row)
    db.session.flush()
    if name == "lifecycle":
        _apply_lifecycle_side_effects(row)
    if name == "offboarding" and cleaned.get("status") == "closed":
        employee = db.session.get(Employee, row.employee_id)
        if employee is not None:
            employee.employment_status = "inactive"
            employee.termination_date = row.last_day
    log_activity("create", name, entity_id=row.id, employee_id=getattr(row, "employee_id", None), details=f"Added a {spec.label}.")
    db.session.commit()
    return row.to_dict()


def _local_record_id(record_id):
    """SQLite HR-suite rows use integer PKs; Supabase uses UUID strings."""
    text = str(record_id or "").strip()
    if text.isdigit():
        return int(text)
    return text


def update_record(name, record_id, data):
    from app.services.remote_hr import using_remote

    if using_remote():
        from app.services import remote_hr_suite

        _spec(name)
        return remote_hr_suite.update_record(name, record_id, data)
    spec = _spec(name)
    row = db.session.get(spec.model, _local_record_id(record_id))
    if row is None:
        raise ServiceError("Record not found.", 404)
    if spec.owner_scoped and not _is_admin():
        owner_statuses = spec.owner_statuses or ()
        if row.employee_id != _own_employee():
            raise ServiceError("You can only update your own open request.", 403)
        if owner_statuses and getattr(row, "status", None) not in owner_statuses:
            raise ServiceError("You can only update your own open request.", 403)
    previous_status = getattr(row, "status", None)
    cleaned = _clean(spec, data, current=row)
    for key, value in cleaned.items():
        setattr(row, key, value)
    if name == "lifecycle" and row.status == "applied" and previous_status != "applied":
        _apply_lifecycle_side_effects(row)
    if name == "offboarding" and row.status == "closed":
        employee = db.session.get(Employee, row.employee_id)
        if employee is not None:
            employee.employment_status = "inactive"
            employee.termination_date = row.last_day
    if name == "documents" and cleaned.get("file_path") and previous_status is None:
        row.version = (row.version or 1)
    log_activity("update", name, entity_id=row.id, employee_id=getattr(row, "employee_id", None), details=f"Updated a {spec.label}.")
    db.session.commit()
    return row.to_dict()


def delete_record(name, record_id):
    from app.services.remote_hr import using_remote

    if using_remote():
        from app.services import remote_hr_suite

        _spec(name)
        remote_hr_suite.delete_record(name, record_id)
        return
    spec = _spec(name)
    if not _is_admin():
        raise ServiceError("You do not have permission to perform this action.", 403)
    local_id = _local_record_id(record_id)
    row = db.session.get(spec.model, local_id)
    if row is None:
        raise ServiceError("Record not found.", 404)
    db.session.delete(row)
    log_activity("delete", name, entity_id=local_id, details=f"Deleted a {spec.label}.")
    db.session.commit()


def self_service():
    employee_id = _own_employee()
    employee = db.session.get(Employee, employee_id)
    letters = HrLetter.query.filter_by(employee_id=employee_id).order_by(HrLetter.id.desc()).all()
    return {
        "employee": employee.to_dict(include_sensitive=False) if employee else None,
        "letters": [row.to_dict() for row in letters],
    }


def manager_service():
    from app.services.remote_hr import manager_desk, own_team_leader_id, using_remote
    from app.services.team_leaders import employee_ids_for_leader

    user = g.current_user
    if user.role not in ADMIN and user.role != "team_leader":
        raise ServiceError("You do not have permission to perform this action.", 403)
    remote_team = using_remote() and (user.role in ADMIN or (user.role == "team_leader" and own_team_leader_id()))
    if remote_team:
        return manager_desk()
    team_query = Employee.query.filter(Employee.employment_status == "active")
    if user.role == "team_leader":
        allowed = set(employee_ids_for_leader(user))
        if user.employee_id:
            allowed.add(user.employee_id)
        if not allowed:
            team = []
        else:
            team = team_query.filter(Employee.id.in_(allowed)).order_by(Employee.full_name.asc()).all()
    else:
        team = team_query.order_by(Employee.full_name.asc()).limit(100).all()
    team_ids = [person.id for person in team]
    leave_query = LeaveRequest.query.filter_by(status="pending")
    expense_query = ExpenseClaim.query.filter_by(status="submitted")
    if user.role == "team_leader":
        if team_ids:
            leave_query = leave_query.filter(LeaveRequest.employee_id.in_(team_ids))
            expense_query = expense_query.filter(ExpenseClaim.employee_id.in_(team_ids))
        else:
            leave_query = leave_query.filter(LeaveRequest.id == -1)
            expense_query = expense_query.filter(ExpenseClaim.id == -1)
    from app.services.employees import _for_viewer

    return {
        "team": [_for_viewer(person.to_dict(include_sensitive=False)) for person in team],
        "pending_leaves": [row.to_dict() for row in leave_query.order_by(LeaveRequest.id.desc()).limit(100).all()],
        "pending_expenses": [row.to_dict() for row in expense_query.order_by(ExpenseClaim.id.desc()).limit(100).all()],
    }
