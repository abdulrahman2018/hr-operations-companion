from datetime import timedelta

from flask import g
from sqlalchemy.exc import IntegrityError

from app.constants import ADMIN_ROLES
from app.extensions import db
from app.models import EmployeeDocument, Notification, TeamLeader, User
from app.services.errors import ServiceError
from app.utils.timeutil import local_now, local_today


def notify_user(user_id, kind, title, body, dedupe_key, employee_id=None, entity_type=None, entity_id=None):
    """Store one notice. The same user and dedupe key never creates a second row."""
    if not user_id or not dedupe_key:
        return None
    from app.services.remote_hr import using_remote

    if using_remote():
        from app.services import remote_notifications

        return remote_notifications.notify_user(
            user_id, kind, title, body, dedupe_key, employee_id=employee_id, entity_type=entity_type, entity_id=entity_id
        )
    existing = Notification.query.filter_by(user_id=user_id, dedupe_key=dedupe_key).first()
    if existing is not None:
        return existing
    row = Notification(
        user_id=user_id,
        kind=kind[:40],
        title=title[:160],
        body=body[:500],
        dedupe_key=dedupe_key[:120],
        employee_id=employee_id,
        entity_type=None if entity_type is None else str(entity_type)[:40],
        entity_id=None if entity_id is None else str(entity_id)[:40],
    )
    db.session.add(row)
    try:
        with db.session.begin_nested():
            db.session.flush()
    except IntegrityError:
        return Notification.query.filter_by(user_id=user_id, dedupe_key=dedupe_key).first()
    return row


def _active_users(role):
    return User.query.filter_by(role=role, is_active=True).all()


def approvers_for(role, employee):
    if role == "team_leader":
        if employee is None or employee.team_leader_id is None:
            return []
        leader = db.session.get(TeamLeader, employee.team_leader_id)
        if leader is None or not leader.user_id or not leader.is_active:
            return []
        account = db.session.get(User, leader.user_id)
        if account is None or not account.is_active or account.role != "team_leader":
            return []
        return [account]
    if role in ADMIN_ROLES:
        return _active_users(role)
    return []


def notify_leave_waiting(leave):
    employee = leave.employee
    name = employee.full_name if employee else "An employee"
    for account in approvers_for(leave.approval_role, employee):
        notify_user(
            account.id,
            "leave_pending",
            "Leave waiting for approval",
            f"{name} requested {leave.leave_type} leave.",
            f"leave-pending-{leave.id}-{leave.approval_role}",
            employee_id=leave.employee_id,
            entity_type="leave",
            entity_id=leave.id,
        )


def notify_leave_message(leave, body, key):
    owner = User.query.filter_by(employee_id=leave.employee_id, is_active=True).first()
    if owner is None or owner.id == g.current_user.id:
        return
    notify_user(
        owner.id,
        "leave_decision",
        "Leave update",
        body,
        key,
        employee_id=leave.employee_id,
        entity_type="leave",
        entity_id=leave.id,
    )


def notify_leave_result(leave):
    owner = User.query.filter_by(employee_id=leave.employee_id, is_active=True).first()
    if owner is None:
        return
    notify_user(
        owner.id,
        "leave_decision",
        "Leave decision",
        f"Your {leave.leave_type} leave is {leave.status.replace('_', ' ')}.",
        f"leave-result-{leave.id}-{leave.status}",
        employee_id=leave.employee_id,
        entity_type="leave",
        entity_id=leave.id,
    )


def notify_correction_waiting(correction):
    name = correction.employee.full_name if correction.employee else "An employee"
    for role in ADMIN_ROLES:
        for account in _active_users(role):
            if account.employee_id == correction.employee_id:
                continue
            notify_user(
                account.id,
                "attendance_correction",
                "Attendance correction waiting",
                f"{name} asked to correct attendance on {correction.date.isoformat()}.",
                f"correction-pending-{correction.id}",
                employee_id=correction.employee_id,
                entity_type="attendance_correction",
                entity_id=correction.id,
            )


def notify_correction_result(correction):
    owner = User.query.filter_by(employee_id=correction.employee_id, is_active=True).first()
    if owner is None:
        return
    notify_user(
        owner.id,
        "attendance_correction",
        "Attendance correction decision",
        f"Your attendance correction for {correction.date.isoformat()} was {correction.status}.",
        f"correction-result-{correction.id}-{correction.status}",
        employee_id=correction.employee_id,
        entity_type="attendance_correction",
        entity_id=correction.id,
    )


def queue_document_reminders(user):
    """Tell this admin about local documents that expire within 30 days. Does not copy files."""
    if user.role not in ADMIN_ROLES:
        return
    today = local_today()
    horizon = today + timedelta(days=30)
    rows = (
        EmployeeDocument.query.filter(
            EmployeeDocument.expires_on.isnot(None),
            EmployeeDocument.expires_on <= horizon,
        )
        .order_by(EmployeeDocument.expires_on.asc(), EmployeeDocument.id.asc())
        .limit(50)
        .all()
    )
    for document in rows:
        when = document.expires_on.isoformat()
        state = "expired" if document.expires_on < today else "expires"
        notify_user(
            user.id,
            "document_expiry",
            "Document expiry",
            f"{document.title} {state} on {when}.",
            f"document-expiry-{document.id}-{when}",
            employee_id=document.employee_id,
            entity_type="document",
            entity_id=document.id,
        )


def list_notifications():
    from app.services.remote_hr import using_remote

    if using_remote():
        from app.services import remote_notifications

        return remote_notifications.list_notifications()
    user = g.current_user
    queue_document_reminders(user)
    queue_lifecycle_reminders(user)
    db.session.commit()
    rows = (
        Notification.query.filter_by(user_id=user.id)
        .order_by(Notification.id.desc())
        .limit(50)
        .all()
    )
    unread = Notification.query.filter_by(user_id=user.id, read_at=None).count()
    return {"items": [row.to_dict() for row in rows], "unread": unread}


def mark_notification_read(notification_id):
    from app.services.remote_hr import using_remote

    if using_remote():
        from app.services import remote_notifications

        return remote_notifications.mark_notification_read(notification_id)
    row = db.session.get(Notification, notification_id)
    if row is None or row.user_id != g.current_user.id:
        raise ServiceError("Notification not found.", 404)
    if row.read_at is None:
        row.read_at = local_now()
        db.session.commit()
    return row.to_dict()


def mark_all_notifications_read():
    from app.services.remote_hr import using_remote

    if using_remote():
        from app.services import remote_notifications

        return remote_notifications.mark_all_notifications_read()
    now = local_now()
    rows = Notification.query.filter_by(user_id=g.current_user.id, read_at=None).all()
    for row in rows:
        row.read_at = now
    db.session.commit()
    return {"updated": len(rows)}


def _preference_row():
    from app.models.hr_suite import NotificationPreference

    row = NotificationPreference.query.filter_by(user_id=g.current_user.id).first()
    if row is None:
        row = NotificationPreference(user_id=g.current_user.id)
        db.session.add(row)
        db.session.commit()
    return row


def get_preferences():
    from app.services.remote_hr import using_remote

    if using_remote():
        from app.services import remote_notifications

        return remote_notifications.get_preferences()
    return _preference_row().to_dict()


def save_preferences(data):
    from app.services.remote_hr import using_remote

    if using_remote():
        from app.services import remote_notifications

        return remote_notifications.save_preferences(data)
    if not isinstance(data, dict):
        raise ServiceError("Send preference details.", 400)
    row = _preference_row()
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
        if field in data and hasattr(row, field):
            setattr(row, field, bool(data.get(field)))
    if "reminder_days" in data:
        try:
            days = int(data.get("reminder_days"))
        except (TypeError, ValueError) as exc:
            raise ServiceError("Enter reminder days between 1 and 90.", 422, {"reminder_days": "Enter a whole number."}) from exc
        if days < 1 or days > 90:
            raise ServiceError("Enter reminder days between 1 and 90.", 422, {"reminder_days": "Use 1 to 90 days."})
        row.reminder_days = days
    db.session.commit()
    return row.to_dict()


def queue_lifecycle_reminders(user):
    """Alert admins about upcoming probation and contract end dates."""
    if user.role not in ADMIN_ROLES:
        return
    from app.models import Employee
    from app.models.hr_suite import NotificationPreference

    prefs = NotificationPreference.query.filter_by(user_id=user.id).first()
    if prefs is not None and not prefs.lifecycle_alerts:
        return
    today = local_today()
    horizon = today + timedelta(days=(prefs.reminder_days if prefs else 14))
    rows = (
        Employee.query.filter(Employee.employment_status == "active")
        .filter(
            ((Employee.probation_end.isnot(None)) & (Employee.probation_end <= horizon))
            | ((Employee.contract_end.isnot(None)) & (Employee.contract_end <= horizon))
        )
        .order_by(Employee.id.asc())
        .limit(50)
        .all()
    )
    for employee in rows:
        if employee.probation_end and employee.probation_end <= horizon:
            when = employee.probation_end.isoformat()
            notify_user(
                user.id,
                "lifecycle_alert",
                "Probation ending",
                f"{employee.full_name} probation ends on {when}.",
                f"probation-end-{employee.id}-{when}",
                employee_id=employee.id,
                entity_type="employee",
                entity_id=employee.id,
            )
        if employee.contract_end and employee.contract_end <= horizon:
            when = employee.contract_end.isoformat()
            notify_user(
                user.id,
                "lifecycle_alert",
                "Contract ending",
                f"{employee.full_name} contract ends on {when}.",
                f"contract-end-{employee.id}-{when}",
                employee_id=employee.id,
                entity_type="employee",
                entity_id=employee.id,
            )
