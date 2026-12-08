from datetime import timedelta

from flask import g
from sqlalchemy import func

from app.constants import PRESENT_STATUSES, sees_only_own_records
from app.extensions import db
from app.models import ActivityLog, Attendance, Department, Employee, EmployeeSchedule, LeaveRequest, Payroll, TeamLeader
from app.services.schedules import _collect_summaries, _day_result, _grace, month_bounds
from app.services.shifts import shift_window, weekday_name
from app.utils.money import as_number
from app.utils.timeutil import local_now, local_today


def _distribution():
    rows = (
        db.session.query(Department.name, func.count(Employee.id))
        .outerjoin(Employee, Employee.department_id == Department.id)
        .group_by(Department.id)
        .order_by(func.count(Employee.id).desc(), Department.name.asc())
        .all()
    )
    distribution = [{"department": name, "count": count} for name, count in rows]
    unassigned = Employee.query.filter(Employee.department_id.is_(None)).count()
    if unassigned:
        distribution.append({"department": "Unassigned", "count": unassigned})
    return distribution


def _leader_distribution():
    rows = (
        db.session.query(TeamLeader.name, func.count(Employee.id))
        .outerjoin(Employee, Employee.team_leader_id == TeamLeader.id)
        .group_by(TeamLeader.id)
        .order_by(func.count(Employee.id).desc(), TeamLeader.name.asc())
        .all()
    )
    distribution = [{"team_leader": name, "count": count} for name, count in rows]
    unassigned = Employee.query.filter(Employee.team_leader_id.is_(None)).count()
    if unassigned:
        distribution.append({"team_leader": "Unassigned", "count": unassigned})
    return distribution


def _window(start, end):
    employees = Employee.query.filter(
        Employee.employment_status == "active",
        Employee.joining_date <= end,
    ).all()
    ids = [employee.id for employee in employees]
    schedules = {}
    if ids:
        for row in EmployeeSchedule.query.filter(EmployeeSchedule.employee_id.in_(ids)).all():
            schedules.setdefault(row.employee_id, {})[row.weekday] = row
    attendance = {}
    if ids:
        rows = Attendance.query.filter(
            Attendance.employee_id.in_(ids),
            Attendance.date >= start - timedelta(days=1),
            Attendance.date <= end,
        ).all()
        attendance = {(row.employee_id, row.date): row for row in rows}
    leaves = []
    if ids:
        leaves = LeaveRequest.query.filter(
            LeaveRequest.employee_id.in_(ids),
            LeaveRequest.status == "approved",
            LeaveRequest.end_date >= start - timedelta(days=1),
            LeaveRequest.start_date <= end,
        ).all()
    return {"employees": employees, "schedules": schedules, "attendance": attendance, "leaves": leaves}


def _on_leave(context, employee_id, day):
    return any(
        leave.employee_id == employee_id and leave.start_date <= day <= leave.end_date
        for leave in context["leaves"]
    )


def _shift_bounds(schedule, day):
    if schedule is None or schedule.is_off or not schedule.start_time or not schedule.end_time:
        return None
    return shift_window(day, schedule.start_time, schedule.end_time)


def _open_shift(record, schedule, day, now):
    if record is None or not record.check_in or record.check_out or record.status not in PRESENT_STATUSES:
        return False
    bounds = _shift_bounds(schedule, day)
    if bounds is None:
        return day == now.date()
    _start, end = bounds
    return now < end


def _person_today(employee, today, now, context, late_grace, early_grace):
    if employee.joining_date > today:
        return None
    schedule = context["schedules"].get(employee.id, {}).get(weekday_name(today))
    attendance = context["attendance"].get((employee.id, today))
    on_leave = _on_leave(context, employee.id, today)
    result = _day_result(today, schedule, attendance, on_leave, now, late_grace, early_grace)
    worked = bool(attendance and attendance.status in PRESENT_STATUSES)
    absent = bool(result["absence"] or (attendance and attendance.status == "absent" and not worked and not on_leave))
    if schedule and not schedule.is_off:
        late = bool(result["late_minutes"])
    else:
        late = bool(attendance and attendance.status == "late")
    working = _open_shift(attendance, schedule, today, now)
    if not working:
        yesterday = today - timedelta(days=1)
        previous = context["schedules"].get(employee.id, {}).get(weekday_name(yesterday))
        previous_attendance = context["attendance"].get((employee.id, yesterday))
        working = _open_shift(previous_attendance, previous, yesterday, now)
    bounds = _shift_bounds(schedule, today)
    shift_started = bounds is not None and now >= bounds[0]
    expected = worked or absent or (shift_started and not on_leave and not (schedule and schedule.is_off))
    if on_leave and not worked:
        expected = False
        absent = False
    state = None
    if on_leave and not worked:
        state = "on_leave"
    elif absent:
        state = "absent"
    elif working and late:
        state = "working_late"
    elif working:
        state = "working"
    elif late:
        state = "late"
    return {
        "employee_id": employee.id,
        "employee_name": employee.full_name,
        "employee_code": employee.employee_code,
        "state": state,
        "check_in": result["check_in"],
        "worked": worked,
        "late": late,
        "working": working,
        "absent": absent,
        "on_leave": on_leave and not worked,
        "expected": expected,
        "status": attendance.status if attendance else None,
        "compensation_minutes": result.get("compensation_minutes") or 0,
        "overtime_minutes": int(round((result.get("overtime_hours") or 0) * 60)),
        "morning_overtime_minutes": result.get("morning_overtime_minutes") or 0,
        "night_overtime_minutes": result.get("night_overtime_minutes") or 0,
        "balance": {
            "remaining_compensation_minutes": result.get("compensation_minutes") or 0,
            "compensation_applied_minutes": result.get("compensation_applied_minutes") or 0,
            "late_minutes": result.get("late_minutes") or 0,
            "early_leave_minutes": result.get("early_minutes") or 0,
            "overtime_minutes": int(round((result.get("overtime_hours") or 0) * 60)),
            "morning_overtime_minutes": result.get("morning_overtime_minutes") or 0,
            "night_overtime_minutes": result.get("night_overtime_minutes") or 0,
            "open": working,
        },
    }


def _overview(today, now, context):
    start = today - timedelta(days=6)
    late_grace, early_grace = _grace()
    days = []
    day = start
    while day <= today:
        present = late = half = on_leave = absent = 0
        for employee in context["employees"]:
            if employee.joining_date > day:
                continue
            attendance = context["attendance"].get((employee.id, day))
            leave = _on_leave(context, employee.id, day)
            worked = bool(attendance and attendance.status in PRESENT_STATUSES)
            if attendance and worked:
                if attendance.status == "present":
                    present += 1
                elif attendance.status == "late":
                    late += 1
                elif attendance.status == "half_day":
                    half += 1
            if leave and not worked:
                on_leave += 1
                continue
            schedule = context["schedules"].get(employee.id, {}).get(weekday_name(day))
            result = _day_result(day, schedule, attendance, leave, now, late_grace, early_grace)
            if result["absence"] or (attendance and attendance.status == "absent"):
                absent += 1
        days.append(
            {
                "date": day.isoformat(),
                "present": present,
                "late": late,
                "half_day": half,
                "on_leave": on_leave,
                "absent": absent,
            }
        )
        day += timedelta(days=1)
    return days


def _activities(limit=10, employee_id=None):
    query = ActivityLog.query.order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc())
    if employee_id:
        query = query.filter(ActivityLog.employee_id == employee_id)
    return [row.to_dict() for row in query.limit(limit).all()]


def _monthly_overtime(today, now):
    start, end = month_bounds(today.year, today.month)
    employees = Employee.query.filter(Employee.employment_status == "active", Employee.joining_date <= end).all()
    late_grace, early_grace = _grace()
    rows = _collect_summaries(employees, start, end, now, False, late_grace, early_grace)
    return round(sum(row["overtime_hours"] or 0 for row in rows), 2)


def _monthly_payroll(today):
    total = (
        db.session.query(func.coalesce(func.sum(Payroll.net_salary), 0))
        .filter(Payroll.year == today.year, Payroll.month == today.month)
        .scalar()
    )
    return as_number(total) or 0


def organization_dashboard():
    now = local_now()
    today = now.date()
    context = _window(today - timedelta(days=6), today)
    overview = _overview(today, now, context)
    today_stats = overview[-1]
    late_grace, early_grace = _grace()
    people = [
        item
        for employee in context["employees"]
        if (item := _person_today(employee, today, now, context, late_grace, early_grace)) is not None
    ]
    expected = sum(1 for item in people if item["expected"])
    attended = sum(1 for item in people if item["worked"])
    roster = [item for item in people if item["state"]]
    roster.sort(key=lambda item: (item["state"], item["employee_name"].casefold()))
    recent_employees = Employee.query.order_by(Employee.created_at.desc(), Employee.id.desc()).limit(5).all()
    from app.services.payroll import payment_board as local_payment_board

    payments = local_payment_board(limit=25)
    return {
        "scope": "organization",
        "total_employees": Employee.query.count(),
        "active_employees": Employee.query.filter_by(employment_status="active").count(),
        "inactive_employees": Employee.query.filter_by(employment_status="inactive").count(),
        "present_today": today_stats["present"] + today_stats["late"] + today_stats["half_day"],
        "absent_today": sum(1 for item in people if item["absent"]),
        "late_today": sum(1 for item in people if item["late"]),
        "working_now": sum(1 for item in people if item["working"]),
        "on_leave_today": sum(1 for item in people if item["on_leave"]),
        "attendance_percentage": None if expected == 0 else round(attended * 100 / expected, 1),
        "attendance_attended": attended,
        "attendance_expected": expected,
        "overtime_hours": _monthly_overtime(today, now),
        "monthly_payroll": _monthly_payroll(today),
        "payroll_month": f"{today.year:04d}-{today.month:02d}",
        "pending_payments": payments.get("pending_payments") or 0,
        "paid_payments": payments.get("paid_payments") or 0,
        "payment_board": payments.get("items") or [],
        "pending_leaves": LeaveRequest.query.filter_by(status="pending").count(),
        "today_roster": [
            {
                "employee_id": item["employee_id"],
                "employee_name": item["employee_name"],
                "employee_code": item["employee_code"],
                "state": item["state"],
                "check_in": item["check_in"],
                "compensation_minutes": item.get("compensation_minutes") or 0,
                "overtime_minutes": item.get("overtime_minutes") or 0,
                "morning_overtime_minutes": item.get("morning_overtime_minutes") or 0,
                "night_overtime_minutes": item.get("night_overtime_minutes") or 0,
                "balance": item.get("balance"),
            }
            for item in roster
        ],
        "compensation_board": {
            "date": today.isoformat(),
            "as_of": now.replace(microsecond=0).isoformat(sep=" "),
            "employees": [
                {
                    "employee_id": item["employee_id"],
                    "employee_name": item["employee_name"],
                    "employee_code": item["employee_code"],
                    "status": item.get("status"),
                    "checked_in": bool(item.get("worked") or item.get("working")),
                    "compensation_minutes": item.get("compensation_minutes") or 0,
                    "balance": item.get("balance")
                    or {
                        "remaining_compensation_minutes": item.get("compensation_minutes") or 0,
                        "overtime_minutes": item.get("overtime_minutes") or 0,
                        "morning_overtime_minutes": item.get("morning_overtime_minutes") or 0,
                        "night_overtime_minutes": item.get("night_overtime_minutes") or 0,
                    },
                }
                for item in people
                if item.get("worked") or item.get("working") or item.get("late") or (item.get("compensation_minutes") or 0) > 0
            ],
            "due_count": sum(1 for item in people if (item.get("compensation_minutes") or 0) > 0),
            "total_compensation_minutes": sum(item.get("compensation_minutes") or 0 for item in people),
        },
        "attendance_overview": overview,
        "department_distribution": _distribution(),
        "team_leader_distribution": _leader_distribution(),
        "recent_activities": _activities(10),
        "recent_employees": [employee.to_dict(include_sensitive=False) for employee in recent_employees],
    }


def personal_dashboard(user):
    today = local_today()
    if not user.employee_id:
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
    employee = db.session.get(Employee, user.employee_id)
    attendance = Attendance.query.filter_by(employee_id=user.employee_id, date=today).first()
    on_leave = (
        LeaveRequest.query.filter(
            LeaveRequest.employee_id == user.employee_id,
            LeaveRequest.status == "approved",
            LeaveRequest.start_date <= today,
            LeaveRequest.end_date >= today,
        ).first()
        is not None
    )
    year_start = today.replace(month=1, day=1)
    year_end = today.replace(month=12, day=31)
    approved = LeaveRequest.query.filter(
        LeaveRequest.employee_id == user.employee_id,
        LeaveRequest.status == "approved",
        LeaveRequest.end_date >= year_start,
        LeaveRequest.start_date <= year_end,
    ).all()
    approved_days = 0
    for leave in approved:
        start = max(leave.start_date, year_start)
        end = min(leave.end_date, year_end)
        approved_days += (end - start).days + 1
    upcoming = (
        LeaveRequest.query.filter(
            LeaveRequest.employee_id == user.employee_id,
            LeaveRequest.status == "approved",
            LeaveRequest.end_date >= today,
        )
        .order_by(LeaveRequest.start_date.asc())
        .first()
    )
    from app.services.payroll import list_my_payslips

    slips = list_my_payslips().get("items") or []
    latest = slips[0] if slips else None
    from app.services.attendance import today_status as local_today_status

    today_state = local_today_status()
    return {
        "scope": "personal",
        "linked": True,
        "employee": employee.to_dict(include_sensitive=False) if employee else None,
        "today_attendance": today_state.get("attendance") or (attendance.to_dict() if attendance else None),
        "on_leave_today": on_leave and not (attendance and attendance.status in ("present", "late", "half_day")),
        "pending_leaves": LeaveRequest.query.filter_by(employee_id=user.employee_id, status="pending").count(),
        "approved_leave_days": approved_days,
        "upcoming_leave": upcoming.to_dict() if upcoming else None,
        "latest_payslip": latest,
        "payroll_status": (latest or {}).get("lifecycle_status"),
        "payment_status": (latest or {}).get("payment_status"),
        "compensation_minutes": today_state.get("compensation_minutes") or 0,
        "balance": today_state.get("balance"),
        "can_check_in": today_state.get("can_check_in"),
        "can_check_out": today_state.get("can_check_out"),
        "recent_activities": _activities(10, employee_id=user.employee_id),
    }


def build_dashboard():
    from app.services.remote_hr import organization_dashboard as remote_organization
    from app.services.remote_hr import personal_dashboard as remote_personal
    from app.services.remote_hr import using_remote

    try:
        if using_remote():
            if sees_only_own_records(g.current_user.role):
                return remote_personal()
            return remote_organization()
        if sees_only_own_records(g.current_user.role):
            return personal_dashboard(g.current_user)
        return organization_dashboard()
    except Exception:
        # Super Admin / HR must still get a usable dashboard shell instead of a hard failure.
        if sees_only_own_records(getattr(g.current_user, "role", None)):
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
                "live": False,
            }
        return {
            "scope": "organization",
            "total_employees": 0,
            "active_employees": 0,
            "inactive_employees": 0,
            "present_today": 0,
            "absent_today": 0,
            "late_today": 0,
            "working_now": 0,
            "on_leave_today": 0,
            "attendance_percentage": None,
            "attendance_attended": 0,
            "attendance_expected": 0,
            "overtime_hours": 0,
            "monthly_payroll": 0,
            "payroll_month": "",
            "pending_payments": 0,
            "paid_payments": 0,
            "payment_board": [],
            "pending_leaves": 0,
            "today_roster": [],
            "compensation_board": {"employees": [], "due_count": 0, "total_compensation_minutes": 0},
            "attendance_overview": [],
            "department_distribution": [],
            "team_leader_distribution": [],
            "recent_activities": [],
            "recent_employees": [],
            "live": False,
        }
