"""Payroll persistence against Supabase payroll_periods / payroll_records."""

from __future__ import annotations

from copy import deepcopy
from decimal import Decimal

from flask import g, session

from app.constants import ROLE_SUPER_ADMIN
from app.services.egypt_payroll import calculate_egyptian_payroll
from app.services.errors import ServiceError
from app.services.remote_hr import list_payroll as remote_list_payroll
from app.services.remote_identity import resolve_employee_uuid
from app.services.supabase_repo import (
    assert_uuid,
    delete_rows,
    insert_row,
    insert_row_unique,
    require_remote_ops,
    select_one,
    select_rows,
    update_one,
    update_one_matching,
)
from app.utils.money import quantize_money
from app.utils.timeutil import local_now, local_today
from app.utils.validators import UUID_RE, validate_payroll

TRANSITIONS = {
    "submit": ("draft", "submitted"),
    "approve": ("submitted", "approved"),
    "lock": ("approved", "locked"),
    "pay": ("locked", "paid"),
}
FROZEN = {"approved", "locked", "paid"}
# Employees may open a payslip once payroll is approved. Payment may still be pending.
EMPLOYEE_VISIBLE_STATUSES = frozenset({"approved", "locked", "paid"})


def _auth_user():
    value = str(session.get("auth_user_id") or "").strip()
    return value if UUID_RE.match(value) else None


def _is_super_admin():
    user = getattr(g, "current_user", None)
    return bool(user and getattr(user, "role", None) == ROLE_SUPER_ADMIN)


def _snapshot(row):
    raw = row.get("calculation_snapshot")
    return deepcopy(raw) if isinstance(raw, dict) else {}


def _status(row):
    return row.get("lifecycle_status") or "draft"


def _actor_key():
    return _auth_user() or str(getattr(getattr(g, "current_user", None), "id", "") or "")


def _period(year, month):
    row = select_one("payroll_periods", select="*", filters={"year": year, "month": month})
    if row:
        return row
    try:
        return insert_row_unique(
            "payroll_periods",
            {"year": int(year), "month": int(month), "status": "open"},
            conflict_message="Payroll period already exists for this month.",
        )
    except ServiceError as exc:
        if exc.status == 409:
            # Concurrent create — re-read the winner.
            again = select_one("payroll_periods", select="*", filters={"year": year, "month": month})
            if again:
                return again
        raise


def _payslip_statutory(row, snap):
    breakdown = list(snap.get("statutory_breakdown") or [])
    if breakdown:
        return breakdown
    lines = []
    mapping = (
        ("employee_insurance", "Employee social insurance", "Statutory social insurance deduction."),
        ("income_tax", "Income tax", "Salary tax for this payroll."),
        ("martyr_contribution", "Martyr contribution", "Statutory martyr contribution."),
    )
    for field, label, reason in mapping:
        amount = float(row.get(field) or 0)
        if amount:
            lines.append({"label": label, "amount": amount, "reason": reason, "category": field})
    return lines


def _serialize(row, employee=None, period=None):
    period = period or {}
    employee = employee or {}
    snap = _snapshot(row)
    increases = list(snap.get("increases") or [])
    deductions = list(snap.get("deduction_lines") or [])
    statutory = _payslip_statutory(row, snap)
    increase_total = sum(float(line.get("amount") or 0) for line in increases)
    deduction_total = sum(float(line.get("amount") or 0) for line in deductions)
    payment_status = row.get("payment_status") or "pending"
    lifecycle = row.get("lifecycle_status") or "draft"
    return {
        "id": row.get("id"),
        "employee_id": row.get("employee_id"),
        "employee_name": employee.get("full_name"),
        "employee_code": employee.get("employee_code"),
        "job_title": employee.get("job_title"),
        "year": period.get("year"),
        "month": period.get("month"),
        "basic_salary": float(row.get("basic_salary") or 0),
        "allowances": float(row.get("allowances") or 0),
        "deductions": float(row.get("other_deductions") or 0),
        "gross_salary": float(row.get("gross_salary") or 0),
        "insurable_wage": float(row.get("insurable_wage") or 0),
        "employee_insurance": float(row.get("employee_insurance") or 0),
        "employer_insurance": float(row.get("employer_insurance") or 0),
        "income_tax": float(row.get("income_tax") or 0),
        "martyr_contribution": float(row.get("martyr_contribution") or 0),
        "employer_cost": float(row.get("employer_cost") or 0) if row.get("employer_cost") is not None else None,
        "net_salary": float(row.get("net_salary") or 0),
        "payment_status": payment_status,
        "payment_date": row.get("payment_date"),
        "lifecycle_status": lifecycle,
        "accountant_approved": bool(snap.get("accountant_approved_at")),
        "accountant_approved_at": snap.get("accountant_approved_at"),
        "accountant_approval_note": snap.get("accountant_approval_note"),
        "accountant_approval_snapshot": snap.get("accountant_approval_snapshot"),
        "is_pilot": bool(snap.get("is_pilot")),
        "payment_channel": snap.get("payment_channel"),
        "kpi_score": float(row["kpi_score"]) if row.get("kpi_score") is not None else None,
        "kpi_amount": float(row["kpi_amount"]) if row.get("kpi_amount") is not None else None,
        "deduct_old_age": bool(row.get("deduct_old_age", True)),
        "deduct_end_of_service": bool(row.get("deduct_end_of_service", True)),
        "deduct_sickness": bool(row.get("deduct_sickness", True)),
        "deduct_martyr": bool(row.get("deduct_martyr", True)),
        "deduct_income_tax": bool(row.get("deduct_income_tax", True)),
        "created_by": row.get("created_by"),
        "created_at": row.get("created_at"),
        "source": "supabase",
        "lines": increases,
        "allowance_lines": [],
        "payslip": {
            "basic_salary": float(row.get("basic_salary") or 0),
            "increases": increases,
            "increase_total": increase_total,
            "gross_salary": float(row.get("gross_salary") or 0),
            "deductions": deductions,
            "deduction_total": deduction_total,
            "statutory": statutory,
            "statutory_breakdown": statutory,
            "si_exclusion": (
                {
                    key: (float(val) if isinstance(val, (int, float, Decimal)) else val)
                    for key, val in (snap.get("si_exclusion") or {}).items()
                }
                if snap.get("si_exclusion")
                else None
            ),
            "net_salary": float(row.get("net_salary") or 0),
            "profile": {
                "employee_code": employee.get("employee_code"),
                "job_title": employee.get("job_title"),
                "email": employee.get("email"),
                "kpi_score": float(row["kpi_score"]) if row.get("kpi_score") is not None else None,
                "kpi_amount": float(row["kpi_amount"]) if row.get("kpi_amount") is not None else None,
            },
            "payment_status": payment_status,
            "lifecycle_status": lifecycle,
        },
        "si_exclusion": snap.get("si_exclusion"),
        "statutory_breakdown": statutory,
    }


def _load(payroll_id):
    assert_uuid(payroll_id, "payroll_id")
    row = select_one("payroll_records", select="*", filters={"id": payroll_id})
    if row is None:
        raise ServiceError("Payroll record not found.", 404)
    employee = select_one("employees", select="id,full_name,employee_code", filters={"id": row["employee_id"]}) or {}
    period = select_one("payroll_periods", select="*", filters={"id": row["payroll_period_id"]}) or {}
    return row, employee, period


def get_payroll(payroll_id):
    require_remote_ops("Payroll")
    row, employee, period = _load(payroll_id)
    return _serialize(row, employee, period)


def _identity_matches(employee, bp_id):
    identity = str(bp_id or "").strip().lower()
    if not identity:
        return False
    candidates = {
        str(employee.get("external_bp_id") or "").strip().lower(),
        str(employee.get("employee_code") or "").strip().lower(),
    }
    return identity in candidates and identity != ""


def open_payslip(data):
    """Employee/team-leader payslip lookup against Supabase payroll_records.

    Approved payroll is visible even when payment_status is still pending.
    Draft/submitted payroll is not published to the employee.
    """
    from app.constants import SELF_SCOPED_ROLES
    from app.services.remote_hr import own_employee_id

    require_remote_ops("Payroll")
    if not isinstance(data, dict):
        raise ServiceError("Choose a month and enter your BP ID or HRID.", 400)
    user = g.current_user
    if user.role not in SELF_SCOPED_ROLES:
        raise ServiceError("You do not have permission to open this payslip.", 403)

    employee_id = own_employee_id()
    if not employee_id:
        raise ServiceError("Your account is not linked to an employee record.", 422)

    bp_id = str(data.get("bp_id") or "").strip()
    try:
        year = int(data.get("year"))
        month = int(data.get("month"))
    except (TypeError, ValueError):
        raise ServiceError("Choose a month and year.", 422, {"month": "Choose a month and year."}) from None
    if month < 1 or month > 12 or year < 2000 or year > 2100:
        raise ServiceError("Choose a valid month and year.", 422, {"month": "Choose a valid month and year."})
    if not bp_id or len(bp_id) > 40:
        raise ServiceError("Enter your BP ID or HRID.", 422, {"bp_id": "Enter your BP ID or HRID."})

    employee = select_one(
        "employees",
        select="id,full_name,employee_code,external_bp_id,email,job_title,status",
        filters={"id": employee_id},
    )
    if employee is None:
        raise ServiceError("Your account is not linked to an employee record.", 422)
    if not _identity_matches(employee, bp_id):
        raise ServiceError(
            "That BP ID or HRID does not match your record.",
            422,
            {"bp_id": "That BP ID or HRID does not match your record."},
        )

    period = select_one("payroll_periods", select="*", filters={"year": year, "month": month})
    if period is None:
        raise ServiceError("No payslip is saved for that month.", 404)
    row = select_one(
        "payroll_records",
        select="*",
        filters={"employee_id": employee_id, "payroll_period_id": period["id"]},
    )
    if row is None:
        raise ServiceError("No payslip is saved for that month.", 404)
    status = _status(row)
    if status not in EMPLOYEE_VISIBLE_STATUSES:
        raise ServiceError(
            "Your payslip for that month is not published yet. It becomes visible after payroll is approved.",
            404,
        )
    return _serialize(row, employee, period)


def list_my_payslips():
    """List approved/locked/paid payslips for the signed-in employee."""
    from app.constants import SELF_SCOPED_ROLES
    from app.services.remote_hr import own_employee_id

    require_remote_ops("Payroll")
    user = g.current_user
    if user.role not in SELF_SCOPED_ROLES:
        raise ServiceError("You do not have permission to list payslips.", 403)
    employee_id = own_employee_id()
    if not employee_id:
        return {"items": []}
    rows = select_rows(
        "payroll_records",
        select="*",
        filters={"employee_id": employee_id},
        order="created_at.desc",
        limit=48,
    )
    items = []
    for row in rows:
        if _status(row) not in EMPLOYEE_VISIBLE_STATUSES:
            continue
        employee = select_one(
            "employees",
            select="id,full_name,employee_code,external_bp_id,email,job_title",
            filters={"id": row["employee_id"]},
        ) or {}
        period = select_one("payroll_periods", select="*", filters={"id": row["payroll_period_id"]}) or {}
        payload = _serialize(row, employee, period)
        items.append(
            {
                "id": payload["id"],
                "year": payload["year"],
                "month": payload["month"],
                "gross_salary": payload["gross_salary"],
                "net_salary": payload["net_salary"],
                "lifecycle_status": payload["lifecycle_status"],
                "payment_status": payload["payment_status"],
                "payment_date": payload["payment_date"],
                "employee_code": payload["employee_code"],
            }
        )
    items.sort(key=lambda item: (item.get("year") or 0, item.get("month") or 0), reverse=True)
    return {"items": items}


def _payment_readiness(row, period, snap=None):
    """Return whether an admin can mark this payroll paid, and why not if blocked."""
    snap = snap if snap is not None else _snapshot(row)
    lifecycle = _status(row)
    payment = row.get("payment_status") or "pending"
    accountant_ok = bool(snap.get("accountant_approved_at") or row.get("accountant_approved_at"))
    if payment == "paid" or lifecycle == "paid":
        return {
            "can_mark_paid": False,
            "already_paid": True,
            "accountant_approved": accountant_ok,
            "blocked_reason": "Already marked paid.",
        }
    if lifecycle not in {"approved", "locked"}:
        return {
            "can_mark_paid": False,
            "already_paid": False,
            "accountant_approved": accountant_ok,
            "blocked_reason": "Approve the payroll calculation first.",
        }
    from app.services.pilot_payroll import is_pilot_period, pilot_enabled, pilot_period

    if pilot_enabled() and not is_pilot_period(period.get("year"), period.get("month")) and not _is_super_admin():
        py, pm = pilot_period()
        return {
            "can_mark_paid": False,
            "already_paid": False,
            "accountant_approved": accountant_ok,
            "blocked_reason": f"Finance pilot allows Mark paid only for {py}-{pm:02d}, or ask a Super Admin.",
        }
    if not accountant_ok and not _is_super_admin():
        return {
            "can_mark_paid": False,
            "already_paid": False,
            "accountant_approved": False,
            "blocked_reason": "Record accountant approval, then Lock, before Mark paid.",
        }
    if lifecycle == "approved" and accountant_ok and not _is_super_admin():
        return {
            "can_mark_paid": False,
            "already_paid": False,
            "accountant_approved": True,
            "blocked_reason": "Lock the payroll on the Payroll page, then Mark paid.",
        }
    # Super Admin can finalize from approved (auto accountant note + lock + pay).
    # Any admin can mark paid once locked with accountant approval.
    if lifecycle == "locked" and not accountant_ok and not _is_super_admin():
        return {
            "can_mark_paid": False,
            "already_paid": False,
            "accountant_approved": False,
            "blocked_reason": "Record accountant approval before Mark paid.",
        }
    return {
        "can_mark_paid": True,
        "already_paid": False,
        "accountant_approved": accountant_ok or _is_super_admin(),
        "blocked_reason": "",
    }


def mark_payroll_paid(payroll_id, data=None):
    """Finalize payment: ensure accountant sign-off, lock if needed, then mark paid.

    Super Admin may complete remaining steps in one action (including months
    outside the finance pilot period). HR Admin can only mark a locked,
    accountant-approved row as paid.
    """
    from app.constants import ADMIN_ROLES
    from app.services.activity import log_activity
    from app.extensions import db

    require_remote_ops("Payroll")
    user = g.current_user
    if user.role not in ADMIN_ROLES:
        raise ServiceError("Only an administrator can mark payroll paid.", 403)

    payload = data or {}
    row, employee, period = _load(payroll_id)
    snap = _snapshot(row)
    readiness = _payment_readiness(row, period, snap)
    if readiness.get("already_paid"):
        return _serialize(row, employee, period)
    if not readiness.get("can_mark_paid"):
        raise ServiceError(readiness.get("blocked_reason") or "This payroll cannot be marked paid yet.", 409)

    payment_date = payload.get("payment_date")
    note = str(payload.get("accountant_note") or payload.get("reason") or "").strip()
    if not note:
        note = "Payment sign-off recorded with Mark as paid."

    # 1) Accountant approval when missing (Super Admin finalize path only).
    if not (snap.get("accountant_approved_at") or row.get("accountant_approved_at")):
        if not _is_super_admin():
            raise ServiceError("Record accountant approval before marking this payroll paid.", 409)
        if _status(row) == "approved":
            transition_payroll(
                payroll_id,
                {"action": "accountant_approve", "accountant_note": note, "reason": note},
            )
            row, employee, period = _load(payroll_id)
            snap = _snapshot(row)
        elif _status(row) == "locked":
            # Older locked rows may lack accountant approval; stamp it without reopening.
            approved_at = local_now().isoformat()
            snap["accountant_approved_at"] = approved_at
            snap["accountant_approved_by"] = _actor_key()
            snap["accountant_approval_note"] = note[:500]
            snap = _set_actor(snap, "accountant_approve")
            update_one(
                "payroll_records",
                {"id": row["id"]},
                {"calculation_snapshot": snap, "accountant_approved_at": approved_at},
            )
            row, employee, period = _load(payroll_id)
            snap = _snapshot(row)
        else:
            raise ServiceError("Approve the payroll before marking it paid.", 409)

    # 2) Lock when still approved.
    if _status(row) == "approved":
        if not _is_super_admin():
            raise ServiceError("Lock the payroll before marking it paid.", 409)
        transition_payroll(
            payroll_id,
            {
                "action": "lock",
                "super_admin_finalize": True,
            },
        )
        row, employee, period = _load(payroll_id)

    # 3) Pay.
    if _status(row) != "locked":
        raise ServiceError("Payroll must be locked before payment sign-off.", 409)
    result = transition_payroll(
        payroll_id,
        {
            "action": "pay",
            "payment_date": payment_date,
            "super_admin_finalize": True,
        },
    )
    log_activity(
        "update",
        "payroll",
        entity_id=payroll_id,
        details=f"Marked payroll paid for {employee.get('full_name') or 'employee'}.",
    )
    db.session.commit()
    return result


def set_payment_status(payroll_id, data):
    """Admin payment sign-off: pending or paid. Does not recalculate payroll.

    Marking paid uses the finalize path (accountant → lock → pay when needed).
    Pending rolls a paid row back to locked with payment pending.
    """
    from app.constants import ADMIN_ROLES
    from app.services.activity import log_activity
    from app.extensions import db

    require_remote_ops("Payroll")
    user = g.current_user
    if user.role not in ADMIN_ROLES:
        raise ServiceError("Only an administrator can sign payment status.", 403)
    status = str((data or {}).get("payment_status") or "").strip().lower()
    if status not in ("pending", "paid"):
        raise ServiceError("Choose pending or paid.", 422, {"payment_status": "Choose pending or paid."})

    if status == "paid":
        return mark_payroll_paid(payroll_id, data)

    row, employee, period = _load(payroll_id)
    lifecycle = _status(row)

    # status == pending: only allow rolling back a paid row to locked/pending payment.
    if lifecycle != "paid" and row.get("payment_status") != "paid":
        raise ServiceError("Only a paid payroll can be returned to pending payment.", 409)
    fields = {
        "payment_status": "pending",
        "payment_date": None,
        "lifecycle_status": "locked",
    }
    updated = update_one_matching(
        "payroll_records",
        {"id": payroll_id, "lifecycle_status": "paid"},
        fields,
        conflict_message="This payroll was changed by another user. Refresh and try again.",
    )
    log_activity(
        "update",
        "payroll",
        entity_id=payroll_id,
        details=f"Payment status set to pending for {employee.get('full_name') or 'employee'}.",
    )
    db.session.commit()
    return _serialize(updated, employee, period)


def payment_board(limit=40):
    """Recent approved payroll rows for admin dashboard payment sign-off."""
    require_remote_ops("Payroll")
    rows = select_rows("payroll_records", select="*", order="created_at.desc", limit=limit)
    items = []
    pending = paid = 0
    for row in rows:
        lifecycle = _status(row)
        if lifecycle not in EMPLOYEE_VISIBLE_STATUSES:
            continue
        payment = row.get("payment_status") or "pending"
        if payment == "paid":
            paid += 1
        else:
            pending += 1
        employee = select_one(
            "employees",
            select="id,full_name,employee_code",
            filters={"id": row["employee_id"]},
        ) or {}
        period = select_one("payroll_periods", select="*", filters={"id": row["payroll_period_id"]}) or {}
        snap = _snapshot(row)
        readiness = _payment_readiness(row, period, snap)
        items.append(
            {
                "id": row.get("id"),
                "employee_name": employee.get("full_name"),
                "employee_code": employee.get("employee_code"),
                "year": period.get("year"),
                "month": period.get("month"),
                "net_salary": float(row.get("net_salary") or 0),
                "lifecycle_status": lifecycle,
                "payment_status": payment,
                "payment_date": row.get("payment_date"),
                "accountant_approved": readiness.get("accountant_approved"),
                "can_mark_paid": readiness.get("can_mark_paid"),
                "blocked_reason": readiness.get("blocked_reason") or "",
            }
        )
    return {
        "pending_payments": pending,
        "paid_payments": paid,
        "items": items,
    }


def _reject_same_actor(snap, action, message):
    if _is_super_admin():
        return
    last = (snap.get("lifecycle_actors") or {}).get(action)
    if last and last == _actor_key():
        raise ServiceError(message, 403)


def _set_actor(snap, action):
    actors = snap.setdefault("lifecycle_actors", {})
    actors[action] = _actor_key()
    return snap


def transition_payroll(payroll_id, data):
    require_remote_ops("Payroll")
    row, employee, period = _load(payroll_id)
    payload = data or {}
    action = str(payload.get("action") or "").strip()
    snap = _snapshot(row)
    current = _status(row)

    if action == "reopen":
        return _reopen(row, employee, period, snap, payload)
    if action == "accountant_approve":
        return _accountant_approve(row, employee, period, snap, payload)

    # Super Admin may approve a draft in one step (draft → approved).
    if action == "approve" and current == "draft" and _is_super_admin():
        snap = _set_actor(snap, "submit")
        snap = _set_actor(snap, "approve")
        updated = _conditional_lifecycle_update(
            payroll_id,
            expected_status="draft",
            fields={"lifecycle_status": "approved", "calculation_snapshot": snap},
        )
        return _serialize(updated, employee, period)

    change = TRANSITIONS.get(action)
    if change is None or current != change[0]:
        raise ServiceError("This payroll cannot take that step.", 409)

    if action == "approve":
        _reject_same_actor(snap, "submit", "The person who submitted this payroll cannot approve it.")
        if row.get("created_by") and row.get("created_by") == _auth_user() and not _is_super_admin():
            raise ServiceError("The person who prepared this payroll cannot approve it.", 403)
    if action in {"lock", "pay"} and not snap.get("accountant_approved_at"):
        raise ServiceError(
            "Record accountant approval before locking or marking this payroll paid.",
            409,
            {"accountant_approval": "Accountant approval is required before lock or payment."},
        )
    lock_handle = None
    if action in {"lock", "pay"}:
        from app.services import payroll_locks
        from app.services.pilot_payroll import require_no_bank_transfer, require_pilot_period_for_finalize

        pending = [
            credit
            for credit in (snap.get("compensatory_credits") or [])
            if (credit or {}).get("status", "pending") == "pending"
        ]
        if pending:
            raise ServiceError(
                "Approve or schedule all compensatory leave credits from rest-day/holiday work before lock or pay.",
                409,
                {"compensatory_credits": f"{len(pending)} compensatory leave credit(s) are still pending."},
            )
        if snap.get("statutory_errors"):
            raise ServiceError(
                "This payroll has unresolved statutory calculation errors and cannot be finalized.",
                409,
                {"statutory": snap.get("statutory_errors")},
            )
        require_pilot_period_for_finalize(
            period.get("year"),
            period.get("month"),
            action,
            allow_super_admin_override=bool(payload.get("super_admin_finalize")) and _is_super_admin(),
        )
        # Authoritative cross-process lock (PostgreSQL). Never rely on process-local locks alone.
        if payload.get("lock_token") and payload.get("lock_owner_id"):
            payroll_locks.assert_held(
                payroll_id,
                owner_id=str(payload["lock_owner_id"]),
                lock_token=str(payload["lock_token"]),
            )
            lock_handle = {
                "owner_id": str(payload["lock_owner_id"]),
                "lock_token": str(payload["lock_token"]),
            }
        else:
            lock_handle = payroll_locks.acquire(payroll_id, purpose=action, ttl_seconds=180)
    if action == "pay":
        from app.services.pilot_payroll import bank_transfers_enabled, checklist_complete, require_no_bank_transfer

        _reject_same_actor(snap, "approve", "The person who approved this payroll cannot mark it paid.")
        require_no_bank_transfer("pay")
        if payload.get("initiate_bank_transfer") or payload.get("bank_transfer"):
            require_no_bank_transfer("bank_transfer")

    snap = _set_actor(snap, action)
    fields = {"lifecycle_status": change[1], "calculation_snapshot": snap}
    if action == "pay":
        from app.services.pilot_payroll import bank_transfers_enabled, checklist_complete

        payment_date = payload.get("payment_date") or local_today().isoformat()
        if hasattr(payment_date, "isoformat"):
            payment_date = payment_date.isoformat()
        fields["payment_status"] = "paid"
        fields["payment_date"] = str(payment_date)
        snap["payment_channel"] = (
            "bank_transfer_authorized"
            if bank_transfers_enabled() and checklist_complete()
            else "pilot_authorization_no_bank"
        )
        fields["calculation_snapshot"] = snap
    try:
        if lock_handle:
            from app.services import payroll_locks

            payroll_locks.assert_held(
                payroll_id,
                owner_id=lock_handle["owner_id"],
                lock_token=lock_handle["lock_token"],
            )
        updated = _conditional_lifecycle_update(
            payroll_id,
            expected_status=change[0],
            fields=fields,
        )
    finally:
        if lock_handle:
            from app.services import payroll_locks

            try:
                payroll_locks.release(
                    payroll_id,
                    owner_id=lock_handle["owner_id"],
                    lock_token=lock_handle["lock_token"],
                )
            except ServiceError:
                pass
    return _serialize(updated, employee, period)


def _conditional_lifecycle_update(payroll_id, *, expected_status, fields):
    """Apply a lifecycle change only when the row still has the expected status."""
    from app.services.supabase_api import supabase_request

    rpc_fields = {
        "calculation_snapshot": fields.get("calculation_snapshot"),
        "payment_status": fields.get("payment_status"),
        "payment_date": fields.get("payment_date"),
        "accountant_approved_at": fields.get("accountant_approved_at"),
    }
    try:
        _status_code, rows = supabase_request(
            "POST",
            "/rest/v1/rpc/hr_transition_payroll_status",
            {
                "p_payroll_id": payroll_id,
                "p_from_status": expected_status,
                "p_to_status": fields.get("lifecycle_status"),
                "p_fields": rpc_fields,
            },
        )
        if isinstance(rows, list) and rows:
            return rows[0]
        if isinstance(rows, dict):
            return rows
        raise ServiceError("Payroll transition returned no row.", 502)
    except ServiceError as exc:
        detail = ""
        if isinstance(exc.errors, dict):
            supabase = exc.errors.get("supabase") or {}
            detail = str((supabase.get("message") if isinstance(supabase, dict) else supabase) or exc.message)
        lowered = detail.lower()
        if "payroll_status_conflict" in lowered or "p0001" in lowered:
            raise ServiceError("This payroll was changed by another user. Refresh and try again.", 409) from exc
        if "payroll_not_found" in lowered or "p0002" in lowered:
            raise ServiceError("Payroll record not found.", 404) from exc
        # RPC unavailable — conditional PATCH still prevents lost transitions.
        return update_one_matching(
            "payroll_records",
            {"id": payroll_id, "lifecycle_status": expected_status},
            fields,
            conflict_message="This payroll was changed by another user. Refresh and try again.",
        )


def _accountant_approve(row, employee, period, snap, data):
    if _status(row) != "approved":
        raise ServiceError("Accountant approval can only be recorded after HR approval.", 409)
    if snap.get("accountant_approved_at") or row.get("accountant_approved_at"):
        raise ServiceError("Accountant approval is already recorded for this payroll.", 409)
    note = str((data or {}).get("accountant_note") or (data or {}).get("reason") or "").strip()
    if len(note) < 3:
        raise ServiceError(
            "Enter the accountant approval reference or note.",
            422,
            {"accountant_note": "Enter a note of at least 3 characters."},
        )
    _reject_same_actor(snap, "approve", "The person who approved this payroll cannot also record accountant approval.")
    approved_at = local_now().isoformat()
    snap["accountant_approved_at"] = approved_at
    snap["accountant_approved_by"] = _actor_key()
    snap["accountant_approval_note"] = note[:500]
    snap["accountant_approval_snapshot"] = {
        "payroll_id": row.get("id"),
        "net_salary": float(row.get("net_salary") or 0),
        "gross_salary": float(row.get("gross_salary") or 0),
        "employee_insurance": float(row.get("employee_insurance") or 0),
        "income_tax": float(row.get("income_tax") or 0),
        "period": {"year": period.get("year"), "month": period.get("month")},
        "is_pilot": bool(snap.get("is_pilot")),
        "approved_by": _actor_key(),
        "approved_at": snap["accountant_approved_at"],
        "approval_note": note[:500],
    }
    snap = _set_actor(snap, "accountant_approve")
    from app.services.supabase_api import supabase_request

    try:
        _status_code, rows = supabase_request(
            "POST",
            "/rest/v1/rpc/hr_accountant_approve_payroll",
            {
                "p_payroll_id": row["id"],
                "p_approved_at": approved_at,
                "p_snapshot": snap,
            },
        )
        if isinstance(rows, list) and rows:
            updated = rows[0]
        elif isinstance(rows, dict):
            updated = rows
        else:
            raise ServiceError("Accountant approval returned no row.", 502)
    except ServiceError as exc:
        detail = ""
        if isinstance(exc.errors, dict):
            supabase = exc.errors.get("supabase") or {}
            detail = str((supabase.get("message") if isinstance(supabase, dict) else supabase) or exc.message)
        lowered = detail.lower()
        if "accountant_approval_conflict" in lowered or "p0001" in lowered:
            raise ServiceError("Accountant approval is already recorded for this payroll.", 409) from exc
        if "payroll_not_found" in lowered or "p0002" in lowered:
            raise ServiceError("Payroll record not found.", 404) from exc
        updated = update_one_matching(
            "payroll_records",
            {"id": row["id"], "lifecycle_status": "approved", "accountant_approved_at": None},
            {"calculation_snapshot": snap, "accountant_approved_at": approved_at},
            conflict_message="Accountant approval is already recorded for this payroll.",
        )
    return _serialize(updated, employee, period)


def _reopen(row, employee, period, snap, data):
    mapping = {"paid": ("locked", "pay"), "locked": ("approved", "lock"), "approved": ("submitted", "approve")}.get(_status(row))
    if mapping is None:
        raise ServiceError("This payroll cannot be reopened.", 409)
    reason = str((data or {}).get("reason") or "").strip()
    if len(reason) < 3:
        raise ServiceError("Enter a reopen reason.", 422, {"reason": "Enter a reason of at least 3 characters."})
    target, undo_action = mapping
    _reject_same_actor(snap, undo_action, "The person who performed that step cannot reopen it.")
    fields = {"lifecycle_status": target, "calculation_snapshot": snap}
    if _status(row) == "paid":
        fields["payment_status"] = "pending"
        fields["payment_date"] = None
    if _status(row) == "approved":
        snap.pop("accountant_approved_at", None)
        snap.pop("accountant_approved_by", None)
        snap.pop("accountant_approval_note", None)
        fields["calculation_snapshot"] = snap
    updated = update_one("payroll_records", {"id": row["id"]}, fields)
    return _serialize(updated, employee, period)


def list_payroll(args):
    require_remote_ops("Payroll")
    return remote_list_payroll(args)


def _json_safe(value):
    """Convert Decimals and nested structures so Supabase JSON bodies serialize."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    return value


def _figures(cleaned, employee):
    """Mirror local payroll component totals: increases, wage-reducing unpaid time, SI exclusions, after-tax deductions."""
    from app.services.egypt_payroll import apply_si_allowance_exclusions

    basic = quantize_money(cleaned["basic_salary"])
    base_allowances = quantize_money(cleaned.get("allowances") or 0)
    base_deductions = quantize_money(cleaned.get("deductions") or 0)
    increases = cleaned.get("increases") or []
    deduction_lines = cleaned.get("deduction_lines") or []
    increase_total = sum((row.get("amount") or Decimal("0") for row in increases), start=Decimal("0"))
    line_taxable = sum((row.get("amount") or Decimal("0") for row in increases if row.get("taxable")), start=Decimal("0"))
    unpaid = Decimal("0")
    after_tax = Decimal("0")
    for row in deduction_lines:
        amount = row.get("amount") or Decimal("0")
        if row.get("reduces_wage"):
            unpaid += amount
        else:
            after_tax += amount
    allowances = quantize_money(base_allowances + increase_total)
    taxable = quantize_money(base_allowances + line_taxable)
    after = quantize_money(base_deductions + after_tax)
    unpaid = quantize_money(unpaid)
    earned = quantize_money(basic - unpaid)
    if earned < 0:
        earned = Decimal("0")
    si_rows = []
    if base_allowances:
        si_rows.append({"category": "other", "amount": base_allowances, "insurable": True})
    for row in increases:
        si_rows.append(
            {
                "category": row.get("category"),
                "amount": row.get("amount") or 0,
                "insurable": bool(row.get("insurable", True)),
            }
        )
    si_info = cleaned.get("si_exclusion") or apply_si_allowance_exclusions(earned, si_rows)
    insurable = quantize_money(si_info["insurable_allowances"])
    figures = calculate_egyptian_payroll(
        basic,
        allowances,
        after,
        cleaned["year"],
        taxable_allowances=taxable,
        insurable_allowances=insurable,
        unpaid_wage=unpaid,
        personal_exemption=Decimal("20000"),
        deductions={
            "old_age": cleaned.get("deduct_old_age", True),
            "end_of_service": cleaned.get("deduct_end_of_service", True),
            "sickness": cleaned.get("deduct_sickness", True),
            "martyr": cleaned.get("deduct_martyr", True),
            "income_tax": cleaned.get("deduct_income_tax", True),
        },
    )
    figures["si_exclusion"] = si_info
    figures["statutory_breakdown"] = cleaned.get("statutory_breakdown") or []
    # Store other_deductions as after-tax only; unpaid is already applied inside the engine.
    return basic, allowances, after, figures


def _payload(cleaned, employee, period_id, figures_pack):
    basic, allowances, deductions, figures = figures_pack
    return {
        "employee_id": employee["id"],
        "payroll_period_id": period_id,
        "basic_salary": float(basic),
        "allowances": float(allowances),
        "other_deductions": float(deductions),
        "gross_salary": float(figures.get("gross_salary") or (basic + allowances)),
        "insurable_wage": float(figures["insurable_wage"]),
        "employee_insurance": float(figures["employee_insurance"]),
        "employer_insurance": float(figures["employer_insurance"]),
        "taxable_income": float(figures.get("taxable_income") or figures.get("annual_taxable_income") or 0),
        "income_tax": float(figures["income_tax"]),
        "net_salary": float(figures["net_salary"]),
        "martyr_contribution": float(figures.get("martyr_contribution") or 0),
        "employer_cost": float(figures.get("employer_total_cost") or 0),
        "overtime_amount": 0,
        "payment_status": "pending",
        "lifecycle_status": "draft",
        "kpi_score": float(cleaned["kpi_score"]) if cleaned.get("kpi_score") is not None else None,
        "kpi_amount": float(cleaned["kpi_amount"]) if cleaned.get("kpi_amount") is not None else None,
        "deduct_old_age": bool(cleaned.get("deduct_old_age", True)),
        "deduct_end_of_service": bool(cleaned.get("deduct_end_of_service", True)),
        "deduct_sickness": bool(cleaned.get("deduct_sickness", True)),
        "deduct_martyr": bool(cleaned.get("deduct_martyr", True)),
        "deduct_income_tax": bool(cleaned.get("deduct_income_tax", True)),
        "calculation_snapshot": _json_safe(
            {
                "notes": cleaned.get("notes"),
                "allowance_type_ids": cleaned.get("allowance_type_ids") or [],
                "increases": cleaned.get("increases") or [],
                "deduction_lines": cleaned.get("deduction_lines") or [],
                "unpaid_wage": figures.get("unpaid_wage"),
                "statutory_breakdown": figures.get("statutory_breakdown") or cleaned.get("statutory_breakdown") or [],
                "statutory_reference_wage": figures.get("statutory_reference_wage") or cleaned.get("statutory_reference_wage"),
                "compensatory_credits": figures.get("compensatory_credits") or cleaned.get("compensatory_credits") or [],
                "statutory_errors": cleaned.get("statutory_errors") or [],
                "si_exclusion": figures.get("si_exclusion") or cleaned.get("si_exclusion"),
                "is_pilot": _payload_is_pilot(cleaned),
            }
        ),
        "created_by": _auth_user(),
    }


def _payload_is_pilot(cleaned):
    from app.services.pilot_payroll import is_pilot_period, pilot_enabled

    return bool(pilot_enabled() and is_pilot_period(cleaned["year"], cleaned["month"]))


def period_finance_report(year, month):
    """Lightweight remote period summary from Supabase rows + snapshots."""
    from app.services.pilot_payroll import is_pilot_period, legal_rates_registry, pilot_config

    require_remote_ops("Payroll")
    period = select_one("payroll_periods", select="*", filters={"year": int(year), "month": int(month)})
    if period is None:
        return {
            "period": {"year": int(year), "month": int(month), "label": f"{int(year)}-{int(month):02d}"},
            "is_designated_pilot_period": is_pilot_period(year, month),
            "pilot": pilot_config(),
            "items": [],
            "totals": {"count": 0, "net_salary": 0, "gross_salary": 0},
            "legal_rates": legal_rates_registry(),
            "outstanding_conditions": [],
        }
    rows = select_rows("payroll_records", select="*", filters={"payroll_period_id": period["id"]}, limit=500)
    items = []
    gross = net = si = tax = 0.0
    for row in rows:
        emp = select_one("employees", select="id,full_name,employee_code", filters={"id": row["employee_id"]}) or {}
        snap = _snapshot(row)
        g = float(row.get("gross_salary") or 0)
        n = float(row.get("net_salary") or 0)
        e = float(row.get("employee_insurance") or 0)
        t = float(row.get("income_tax") or 0)
        gross += g
        net += n
        si += e
        tax += t
        items.append(
            {
                "payroll_id": row.get("id"),
                "employee_name": emp.get("full_name"),
                "employee_code": emp.get("employee_code"),
                "is_pilot": bool(snap.get("is_pilot")),
                "lifecycle_status": row.get("lifecycle_status") or "draft",
                "gross_salary": g,
                "employee_insurance": e,
                "income_tax": t,
                "net_salary": n,
                "accountant_approved": bool(snap.get("accountant_approved_at")),
                "payment_channel": snap.get("payment_channel"),
            }
        )
    config = pilot_config()
    return {
        "period": {"year": int(year), "month": int(month), "label": f"{int(year)}-{int(month):02d}"},
        "is_designated_pilot_period": is_pilot_period(year, month),
        "pilot": config,
        "items": items,
        "totals": {
            "count": len(items),
            "gross_salary": gross,
            "employee_insurance": si,
            "income_tax": tax,
            "net_salary": net,
        },
        "legal_rates": legal_rates_registry(),
        "outstanding_conditions": [
            c
            for c, active in (
                ("Complete accountant checklist before enabling bank transfers", not config["checklist_complete"]),
                ("Bank transfers remain disabled", not config["bank_transfers_enabled"]),
            )
            if active
        ],
    }


def create_payroll(data):
    require_remote_ops("Payroll")
    cleaned = validate_payroll(data)
    employee_id = resolve_employee_uuid(cleaned["employee_id"])
    employee = select_one("employees", select="*", filters={"id": employee_id})
    if employee is None:
        raise ServiceError("Please correct the highlighted fields.", 422, {"employee_id": "Employee not found."})
    period = _period(cleaned["year"], cleaned["month"])
    existing = select_one(
        "payroll_records",
        select="id",
        filters={"employee_id": employee_id, "payroll_period_id": period["id"]},
    )
    if existing:
        raise ServiceError(
            "Payroll for this employee and month already exists.",
            409,
            {"month": "A payroll record already exists for this month."},
        )
    pack = _figures(cleaned, employee)
    try:
        row = insert_row_unique(
            "payroll_records",
            _payload(cleaned, employee, period["id"], pack),
            conflict_message="Payroll for this employee and month already exists.",
        )
    except ServiceError as exc:
        if exc.status == 409:
            raise ServiceError(
                "Payroll for this employee and month already exists.",
                409,
                {"month": "A payroll record already exists for this month."},
            ) from exc
        raise
    return _serialize(row, employee, period)


def create_payroll_batch(data):
    """Create draft payroll rows for all active employees for one month (skips existing)."""
    require_remote_ops("Payroll")
    year = int((data or {}).get("year") or 0)
    month = int((data or {}).get("month") or 0)
    if year < 2000 or year > 2100 or month < 1 or month > 12:
        raise ServiceError("Choose a valid payroll year and month.", 422, {"month": "Choose a valid year and month."})
    employees = select_rows(
        "employees",
        select="id,full_name,employee_code,basic_salary,status,line_of_business_id",
        filters={"status": "active"},
        order="full_name.asc",
        limit=5000,
    )
    created = []
    skipped = []
    errors = []
    for employee in employees:
        payload = {
            "employee_id": employee["id"],
            "year": year,
            "month": month,
            "basic_salary": float(employee.get("basic_salary") or 0),
            "increases": [],
            "deduction_lines": [],
        }
        if employee.get("line_of_business_id"):
            payload["line_of_business_id"] = employee["line_of_business_id"]
        try:
            created.append(create_payroll(payload))
        except ServiceError as exc:
            if exc.status == 409:
                skipped.append({"employee_id": employee["id"], "employee_code": employee.get("employee_code"), "full_name": employee.get("full_name")})
            else:
                errors.append(
                    {
                        "employee_id": employee["id"],
                        "employee_code": employee.get("employee_code"),
                        "full_name": employee.get("full_name"),
                        "reason": exc.message,
                    }
                )
    return {
        "year": year,
        "month": month,
        "created_count": len(created),
        "skipped_count": len(skipped),
        "error_count": len(errors),
        "created": created[:50],
        "skipped": skipped[:50],
        "errors": errors[:50],
    }


def update_payroll(payroll_id, data):
    require_remote_ops("Payroll")
    assert_uuid(payroll_id, "payroll_id")
    current = select_one("payroll_records", select="*", filters={"id": payroll_id})
    if current is None:
        raise ServiceError("Payroll record not found.", 404)
    status = current.get("lifecycle_status") or "draft"
    if status in FROZEN or current.get("payment_status") == "paid":
        raise ServiceError("This payroll is approved and can no longer be changed.", 409)
    cleaned = validate_payroll(data)
    employee_id = resolve_employee_uuid(cleaned["employee_id"])
    employee = select_one("employees", select="*", filters={"id": employee_id})
    if employee is None:
        raise ServiceError("Please correct the highlighted fields.", 422, {"employee_id": "Employee not found."})
    period = _period(cleaned["year"], cleaned["month"])
    duplicate = select_one(
        "payroll_records",
        select="id",
        filters={"employee_id": employee_id, "payroll_period_id": period["id"]},
    )
    if duplicate and duplicate["id"] != payroll_id:
        raise ServiceError(
            "Payroll for this employee and month already exists.",
            409,
            {"month": "A payroll record already exists for this month."},
        )
    pack = _figures(cleaned, employee)
    payload = _payload(cleaned, employee, period["id"], pack)
    payload.pop("created_by", None)
    # Preserve lifecycle / payment fields on edit; never reset approved work back to draft.
    payload.pop("lifecycle_status", None)
    payload.pop("payment_status", None)
    payload.pop("payment_date", None)
    row = update_one("payroll_records", {"id": payroll_id}, payload)
    return _serialize(row, employee, period)


def delete_payroll(payroll_id):
    require_remote_ops("Payroll")
    assert_uuid(payroll_id, "payroll_id")
    current = select_one("payroll_records", select="*", filters={"id": payroll_id})
    if current is None:
        raise ServiceError("Payroll record not found.", 404)
    status = current.get("lifecycle_status") or "draft"
    if status in FROZEN or current.get("payment_status") == "paid":
        raise ServiceError("This payroll is approved and can no longer be changed.", 409)
    delete_rows("payroll_records", {"id": payroll_id})


def list_allowance_types():
    require_remote_ops("Allowance types")
    rows = select_rows("allowance_types", select="*", order="name.asc", limit=500)
    return [
        {
            "id": row["id"],
            "name": row.get("name"),
            "code": row.get("code"),
            "amount": float(row.get("default_amount") or 0),
            "taxable": bool(row.get("taxable")),
            "insurable": bool(row.get("insurable")),
            "is_active": bool(row.get("is_active", True)),
            "source": "supabase",
        }
        for row in rows
    ]


def create_allowance_type(data):
    require_remote_ops("Allowance types")
    if not isinstance(data, dict):
        raise ServiceError("Invalid allowance.", 400)
    name = str(data.get("name") or "").strip()
    if len(name) < 2 or len(name) > 80:
        raise ServiceError("Please correct the highlighted fields.", 422, {"name": "Enter an allowance name."})
    amount = quantize_money(data.get("amount") or 0)
    code = str(data.get("code") or name).strip().lower().replace(" ", "_")[:40]
    row = insert_row(
        "allowance_types",
        {
            "name": name,
            "code": code,
            "default_amount": float(amount),
            "taxable": bool(data.get("taxable")),
            "insurable": bool(data.get("insurable")),
            "is_active": bool(data.get("is_active", True)),
            "created_by": _auth_user(),
        },
    )
    return {
        "id": row["id"],
        "name": row.get("name"),
        "code": row.get("code"),
        "amount": float(row.get("default_amount") or 0),
        "taxable": bool(row.get("taxable")),
        "insurable": bool(row.get("insurable")),
        "is_active": bool(row.get("is_active", True)),
        "source": "supabase",
    }


def update_allowance_type(allowance_id, data):
    require_remote_ops("Allowance types")
    assert_uuid(allowance_id, "allowance_id")
    current = select_one("allowance_types", select="id", filters={"id": allowance_id})
    if current is None:
        raise ServiceError("Allowance not found.", 404)
    if not isinstance(data, dict):
        raise ServiceError("Invalid allowance.", 400)
    name = str(data.get("name") or "").strip()
    if len(name) < 2 or len(name) > 80:
        raise ServiceError("Please correct the highlighted fields.", 422, {"name": "Enter an allowance name."})
    amount = quantize_money(data.get("amount") or 0)
    row = update_one(
        "allowance_types",
        {"id": allowance_id},
        {
            "name": name,
            "default_amount": float(amount),
            "taxable": bool(data.get("taxable")),
            "insurable": bool(data.get("insurable")),
            "is_active": bool(data.get("is_active", True)),
        },
    )
    return {
        "id": row["id"],
        "name": row.get("name"),
        "code": row.get("code"),
        "amount": float(row.get("default_amount") or 0),
        "taxable": bool(row.get("taxable")),
        "insurable": bool(row.get("insurable")),
        "is_active": bool(row.get("is_active", True)),
        "source": "supabase",
    }


def list_lines_of_business():
    require_remote_ops("Lines of business")
    rows = select_rows("lines_of_business", select="*", order="name.asc", limit=500)
    return [
        {
            "id": row["id"],
            "name": row.get("name"),
            "kpi_score": float(row["kpi_score"]) if row.get("kpi_score") is not None else None,
            "kpi_amount": float(row["kpi_amount"]) if row.get("kpi_amount") is not None else None,
            "is_active": bool(row.get("is_active", True)),
            "source": "supabase",
        }
        for row in rows
    ]


def create_line_of_business(data):
    require_remote_ops("Lines of business")
    name = str((data or {}).get("name") or "").strip()
    if len(name) < 2 or len(name) > 120:
        raise ServiceError("Please correct the highlighted fields.", 422, {"name": "Enter a line of business of 2 to 120 characters."})
    score = data.get("kpi_score") if isinstance(data, dict) else None
    amount = data.get("kpi_amount") if isinstance(data, dict) else None
    row = insert_row(
        "lines_of_business",
        {
            "name": name,
            "kpi_score": float(score) if score not in (None, "") else None,
            "kpi_amount": float(amount) if amount not in (None, "") else None,
            "is_active": True,
        },
    )
    return {
        "id": row["id"],
        "name": row.get("name"),
        "kpi_score": float(row["kpi_score"]) if row.get("kpi_score") is not None else None,
        "kpi_amount": float(row["kpi_amount"]) if row.get("kpi_amount") is not None else None,
        "is_active": bool(row.get("is_active", True)),
        "source": "supabase",
    }


def update_line_of_business(lob_id, data):
    require_remote_ops("Lines of business")
    assert_uuid(lob_id, "lob_id")
    if select_one("lines_of_business", select="id", filters={"id": lob_id}) is None:
        raise ServiceError("Line of business not found.", 404)
    name = str((data or {}).get("name") or "").strip()
    if len(name) < 2 or len(name) > 120:
        raise ServiceError("Please correct the highlighted fields.", 422, {"name": "Enter a line of business of 2 to 120 characters."})
    score = data.get("kpi_score") if isinstance(data, dict) else None
    amount = data.get("kpi_amount") if isinstance(data, dict) else None
    row = update_one(
        "lines_of_business",
        {"id": lob_id},
        {
            "name": name,
            "kpi_score": float(score) if score not in (None, "") else None,
            "kpi_amount": float(amount) if amount not in (None, "") else None,
        },
    )
    return {
        "id": row["id"],
        "name": row.get("name"),
        "kpi_score": float(row["kpi_score"]) if row.get("kpi_score") is not None else None,
        "kpi_amount": float(row["kpi_amount"]) if row.get("kpi_amount") is not None else None,
        "is_active": bool(row.get("is_active", True)),
        "source": "supabase",
    }


def delete_line_of_business(lob_id):
    require_remote_ops("Lines of business")
    assert_uuid(lob_id, "lob_id")
    if select_one("lines_of_business", select="id", filters={"id": lob_id}) is None:
        raise ServiceError("Line of business not found.", 404)
    delete_rows("lines_of_business", {"id": lob_id})
