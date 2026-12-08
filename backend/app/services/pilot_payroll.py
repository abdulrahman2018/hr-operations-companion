"""Finance pilot controls: designated period, no bank transfers, accountant review, period recon."""

from __future__ import annotations

from decimal import Decimal

from flask import g

from app.services.activity import log_activity
from app.services.errors import ServiceError
from app.services.settings import get_setting, write_setting
from app.utils.money import as_number


def pilot_enabled():
    return str(get_setting("payroll_pilot_mode", "1")).strip() in {"1", "true", "yes", "on"}


def bank_transfers_enabled():
    return str(get_setting("payroll_bank_transfers_enabled", "0")).strip() in {"1", "true", "yes", "on"}


def checklist_complete():
    return str(get_setting("payroll_pilot_checklist_complete", "0")).strip() in {"1", "true", "yes", "on"}


def pilot_period():
    try:
        year = int(str(get_setting("payroll_pilot_year", "2027")).strip())
        month = int(str(get_setting("payroll_pilot_month", "3")).strip())
    except (TypeError, ValueError):
        year, month = 2027, 3
    if month < 1 or month > 12:
        month = 3
    return year, month


def is_pilot_period(year, month):
    py, pm = pilot_period()
    return int(year) == py and int(month) == pm


def pilot_config():
    year, month = pilot_period()
    return {
        "pilot_mode": pilot_enabled(),
        "pilot_year": year,
        "pilot_month": month,
        "pilot_period_label": f"{year}-{month:02d}",
        "bank_transfers_enabled": bank_transfers_enabled(),
        "checklist_complete": checklist_complete(),
        "bank_transfer_message": (
            "Real bank transfers are disabled for the finance pilot. "
            "Mark paid records pilot authorization only — no payment file is generated."
            if not bank_transfers_enabled()
            else "Bank transfers are enabled (production)."
        ),
    }


def require_pilot_period_for_finalize(year, month, action, *, allow_super_admin_override=False):
    """When pilot mode is on, lock/pay only for the designated pilot period.

    Super Admin may explicitly override when finalizing payment sign-off for a
    completed operational month (dashboard / Mark as paid). HR Admin cannot.
    """
    if not pilot_enabled():
        return
    if is_pilot_period(year, month):
        return
    if allow_super_admin_override:
        user = getattr(g, "current_user", None)
        if user is not None and getattr(user, "role", None) == "super_admin":
            return
    py, pm = pilot_period()
    raise ServiceError(
        f"Finance pilot mode allows {action} only for the designated pilot period {py}-{pm:02d}.",
        409,
        {"period": f"Use pilot period {py}-{pm:02d}, or turn off payroll_pilot_mode after the checklist."},
    )


def require_no_bank_transfer(action="pay"):
    """Block real bank initiation. Pilot may authorize payment locally without a transfer file."""
    if bank_transfers_enabled() and checklist_complete():
        return False  # real bank path allowed only after checklist
    if action in {"bank_transfer", "export_payment_file", "initiate_transfer"}:
        raise ServiceError(
            "Real bank transfers are disabled until the accountant pilot checklist is completed and documented.",
            409,
            {
                "bank_transfers": (
                    "Set payroll_bank_transfers_enabled=1 and payroll_pilot_checklist_complete=1 "
                    "only after finance sign-off."
                )
            },
        )
    return True  # pilot authorization path (no bank)


def update_pilot_controls(data):
    """Super Admin only: record specialist checklist / bank-transfer flags for the finance pilot."""
    from app.constants import ROLE_SUPER_ADMIN

    if getattr(g, "current_user", None) is None or g.current_user.role != ROLE_SUPER_ADMIN:
        raise ServiceError("Only a Super Admin can change finance pilot controls.", 403)

    payload = data if isinstance(data, dict) else {}
    checklist = payload.get("checklist_complete")
    bank = payload.get("bank_transfers_enabled")
    pilot_mode = payload.get("pilot_mode")
    note = str(payload.get("signoff_note") or "").strip()

    if bank in (True, "1", "true", "yes", "on") and checklist not in (True, "1", "true", "yes", "on") and not checklist_complete():
        raise ServiceError(
            "Complete and document the accountant specialist checklist before enabling bank transfers.",
            422,
            {"bank_transfers_enabled": "Checklist must be complete first."},
        )
    if bank in (True, "1", "true", "yes", "on") and len(note) < 10:
        raise ServiceError(
            "Enter a sign-off note (at least 10 characters) naming the specialist review before enabling bank transfers.",
            422,
            {"signoff_note": "Document who signed off and when."},
        )

    if checklist is not None:
        write_setting(
            "payroll_pilot_checklist_complete",
            "1" if checklist in (True, "1", "true", "yes", "on") else "0",
            detail="Finance pilot specialist checklist",
        )
    if bank is not None:
        write_setting(
            "payroll_bank_transfers_enabled",
            "1" if bank in (True, "1", "true", "yes", "on") else "0",
            detail="Finance pilot bank transfer gate",
        )
    if pilot_mode is not None:
        write_setting(
            "payroll_pilot_mode",
            "1" if pilot_mode in (True, "1", "true", "yes", "on") else "0",
            detail="Finance pilot mode",
        )
    if note:
        write_setting("payroll_pilot_signoff_note", note[:500], detail="Finance pilot sign-off")

    log_activity(
        "update",
        "payroll_pilot",
        details=(
            f"{g.current_user.username} updated finance pilot controls "
            f"(checklist={checklist_complete()}, bank={bank_transfers_enabled()}, mode={pilot_enabled()})."
        ),
    )
    config = pilot_config()
    config["signoff_note"] = get_setting("payroll_pilot_signoff_note", "")
    return config


def legal_rates_registry():
    """Traceable rates with regulation citations and effective dates used by the calculator."""
    from app.services.egypt_payroll import (
        EMPLOYEE_INSURANCE_RATE,
        EMPLOYER_INSURANCE_RATE,
        HOLIDAY_MULTIPLIER,
        INSURANCE_CAPS,
        MARTYR_RATE,
        MONTHLY_HOUR_DIVISOR,
        OT_DAY_MULTIPLIER,
        OT_NIGHT_MULTIPLIER,
        PERSONAL_EXEMPTION,
        REST_DAY_MULTIPLIER,
        SI_EXCLUSION_RATE,
        SI_EXCLUDABLE_CATEGORIES,
        TAX_BANDS,
        WAGE_DAYS,
        WORK_HOURS,
    )

    return {
        "as_of": "2026-12-02",
        "disclaimer": (
            "Application reading of published Egyptian rules. Not a NOSI or ETA certification. "
            "Accountant must confirm before bank payment."
        ),
        "rates": [
            {
                "code": "ot_day_multiplier",
                "value": float(OT_DAY_MULTIPLIER),
                "effective_from": "2025-09-01",
                "regulation": "Labour Law No. 14 of 2025, Article 121",
                "notes": "Minimum daytime OT = original hourly wage + 35%.",
            },
            {
                "code": "ot_night_multiplier",
                "value": float(OT_NIGHT_MULTIPLIER),
                "effective_from": "2025-09-01",
                "regulation": "Labour Law No. 14 of 2025, Articles 121 and 1 (night = sunset–sunrise)",
                "notes": "Minimum nighttime OT = original hourly wage + 70%.",
            },
            {
                "code": "rest_day_multiplier",
                "value": float(REST_DAY_MULTIPLIER),
                "effective_from": "2025-09-01",
                "regulation": "Labour Law No. 14 of 2025, Article 121",
                "notes": "Further day's wage + compensatory day off in the following week.",
            },
            {
                "code": "holiday_multiplier",
                "value": float(HOLIDAY_MULTIPLIER),
                "effective_from": "2025-09-01",
                "regulation": "Labour Law No. 14 of 2025, Article 129",
                "notes": "Twice the day's wage in addition to the day's wage, or alternative day off.",
            },
            {
                "code": "monthly_hour_divisor",
                "value": float(MONTHLY_HOUR_DIVISOR),
                "effective_from": "company_policy",
                "regulation": "Company policy (not fixed in Arts 117–123 / 129); uses 30×8",
                "notes": f"WAGE_DAYS={WAGE_DAYS}, WORK_HOURS={WORK_HOURS}.",
            },
            {
                "code": "employee_insurance_rate",
                "value": float(EMPLOYEE_INSURANCE_RATE),
                "effective_from": "2020-01-01",
                "regulation": "Law 148 of 2019 (old age 9% + end of service 1% + sickness 1%)",
                "notes": "Employee share of contribution wage.",
            },
            {
                "code": "employer_insurance_rate",
                "value": float(EMPLOYER_INSURANCE_RATE),
                "effective_from": "2020-01-01",
                "regulation": "Law 148 of 2019",
                "notes": "Employer share; not deducted from employee.",
            },
            {
                "code": "si_exclusion_rate",
                "value": float(SI_EXCLUSION_RATE),
                "effective_from": "2021-09-28",
                "regulation": "Law 148 Executive Regulation Decree 2437/2021, Article 53",
                "notes": f"Excludable categories: {', '.join(sorted(SI_EXCLUDABLE_CATEGORIES))}. UHIA 25% not applied.",
            },
            {
                "code": "personal_exemption",
                "value": float(PERSONAL_EXEMPTION),
                "effective_from": "2024",
                "regulation": "Income Tax Law 91/2005 as amended (Law 7/2024 practice)",
                "notes": "Annual personal exemption used in monthly tax annualization.",
            },
            {
                "code": "martyr_rate",
                "value": float(MARTYR_RATE),
                "effective_from": "project_reading",
                "regulation": "Project reading — confirm with finance before production bank pay",
                "notes": "0.05% of gross.",
            },
        ],
        "insurance_caps_by_year": {
            str(year): {"minimum": float(lo), "maximum": float(hi)} for year, (lo, hi) in INSURANCE_CAPS.items()
        },
        "tax_bands": [
            {"up_to": None if upper is None else float(upper), "rate": float(rate)} for upper, rate in TAX_BANDS
        ],
    }


def build_accountant_review(record, compensatory_credits=None):
    """Structured review package for the accountant approval screen."""
    from app.models import CompensatoryLeaveCredit
    from app.services.egypt_payroll import INCREASE_RULES

    slip = record.payslip() if hasattr(record, "payslip") else {}
    increases = list(slip.get("increases") or [])
    ot_day = [row for row in increases if row.get("category") == "overtime"]
    ot_night = [row for row in increases if row.get("category") == "overtime_night"]
    variable = [
        row
        for row in increases
        if row.get("category") not in INCREASE_RULES
    ]
    if compensatory_credits is None and getattr(record, "id", None):
        compensatory_credits = [
            row.to_dict()
            for row in CompensatoryLeaveCredit.query.filter_by(payroll_id=record.id).all()
        ]
    credits = compensatory_credits or []
    pending_credits = [row for row in credits if row.get("status") == "pending"]
    config = pilot_config()
    year = record.year
    month = record.month
    pilot = bool(getattr(record, "is_pilot", False)) or is_pilot_period(year, month)
    return {
        "payroll_id": record.id,
        "employee_id": record.employee_id,
        "employee_name": record.employee.full_name if record.employee else None,
        "employee_code": record.employee.employee_code if record.employee else None,
        "period": {"year": year, "month": month, "label": f"{year}-{month:02d}"},
        "is_pilot": pilot,
        "pilot": config,
        "lifecycle_status": record.displayed_lifecycle() if hasattr(record, "displayed_lifecycle") else record.lifecycle_status,
        "basic_salary": as_number(record.basic_salary),
        "variable_wages": {
            "lines": variable,
            "total": as_number(sum((Decimal(str(row.get("amount") or 0)) for row in variable), start=Decimal("0"))),
        },
        "overtime": {
            "day_lines": ot_day,
            "day_hours": as_number(sum((Decimal(str(row.get("quantity") or 0)) for row in ot_day), start=Decimal("0"))),
            "day_amount": as_number(sum((Decimal(str(row.get("amount") or 0)) for row in ot_day), start=Decimal("0"))),
            "night_lines": ot_night,
            "night_hours": as_number(sum((Decimal(str(row.get("quantity") or 0)) for row in ot_night), start=Decimal("0"))),
            "night_amount": as_number(sum((Decimal(str(row.get("amount") or 0)) for row in ot_night), start=Decimal("0"))),
        },
        "gross_salary": as_number(record.basic_salary + record.allowances),
        "social_insurance": {
            "insurable_wage": as_number(record.insurable_wage),
            "employee": as_number(record.employee_insurance),
            "employer": as_number(record.employer_insurance),
            "si_exclusion": slip.get("si_exclusion"),
        },
        "income_tax": as_number(record.income_tax),
        "martyr_contribution": as_number(record.martyr_contribution) if record.martyr_contribution is not None else None,
        "deductions": {
            "lines": slip.get("deductions") or [],
            "total": as_number(record.deductions),
        },
        "compensatory_leave": {
            "credits": credits,
            "pending_count": len(pending_credits),
            "blocking_finalize": len(pending_credits) > 0,
        },
        "net_salary": as_number(record.net_salary),
        "employer_total_cost": as_number(record.employer_cost) if record.employer_cost is not None else None,
        "statutory": slip.get("statutory") or [],
        "legal_rates": legal_rates_registry(),
        "prior_approvals": {
            "hr_created_by": record.created_by,
            "hr_created_by_name": record.creator.username if record.creator else None,
            "accountant_approved": bool(record.accountant_approved_at),
            "accountant_approved_by": record.accountant_approved_by,
            "accountant_approved_by_name": (
                record.accountant_approver.username if record.accountant_approver else None
            ),
            "accountant_approved_at": (
                record.accountant_approved_at.isoformat() if record.accountant_approved_at else None
            ),
            "accountant_approval_note": record.accountant_approval_note,
            "accountant_approval_snapshot": getattr(record, "accountant_approval_snapshot", None),
        },
        "events": [event.to_dict() for event in (record.events or [])],
        "bank_transfer_allowed": bank_transfers_enabled() and checklist_complete(),
    }


def approval_snapshot_from_review(review):
    """Compact record of what the accountant approved."""
    return {
        "payroll_id": review.get("payroll_id"),
        "employee_name": review.get("employee_name"),
        "period": review.get("period"),
        "is_pilot": review.get("is_pilot"),
        "basic_salary": review.get("basic_salary"),
        "variable_wages_total": (review.get("variable_wages") or {}).get("total"),
        "ot_day_hours": (review.get("overtime") or {}).get("day_hours"),
        "ot_day_amount": (review.get("overtime") or {}).get("day_amount"),
        "ot_night_hours": (review.get("overtime") or {}).get("night_hours"),
        "ot_night_amount": (review.get("overtime") or {}).get("night_amount"),
        "gross_salary": review.get("gross_salary"),
        "insurable_wage": (review.get("social_insurance") or {}).get("insurable_wage"),
        "employee_insurance": (review.get("social_insurance") or {}).get("employee"),
        "income_tax": review.get("income_tax"),
        "deductions_total": (review.get("deductions") or {}).get("total"),
        "compensatory_pending": (review.get("compensatory_leave") or {}).get("pending_count"),
        "net_salary": review.get("net_salary"),
        "bank_transfer_allowed": review.get("bank_transfer_allowed"),
    }


def period_finance_reconciliation(year, month, records):
    """Final finance reconciliation report for one payroll period."""
    items = []
    totals = {
        "count": 0,
        "basic_salary": Decimal("0"),
        "gross_salary": Decimal("0"),
        "employee_insurance": Decimal("0"),
        "employer_insurance": Decimal("0"),
        "income_tax": Decimal("0"),
        "deductions": Decimal("0"),
        "net_salary": Decimal("0"),
        "pilot_count": 0,
        "accountant_approved_count": 0,
        "locked_or_paid_count": 0,
        "pending_compensatory_credits": 0,
    }
    for record in records:
        review = build_accountant_review(record)
        pending = (review.get("compensatory_leave") or {}).get("pending_count") or 0
        item = {
            "payroll_id": record.id,
            "employee_name": review["employee_name"],
            "employee_code": review["employee_code"],
            "is_pilot": review["is_pilot"],
            "lifecycle_status": review["lifecycle_status"],
            "basic_salary": review["basic_salary"],
            "variable_wages_total": review["variable_wages"]["total"],
            "ot_day_amount": review["overtime"]["day_amount"],
            "ot_night_amount": review["overtime"]["night_amount"],
            "gross_salary": review["gross_salary"],
            "employee_insurance": review["social_insurance"]["employee"],
            "employer_insurance": review["social_insurance"]["employer"],
            "income_tax": review["income_tax"],
            "deductions": review["deductions"]["total"],
            "net_salary": review["net_salary"],
            "accountant_approved": review["prior_approvals"]["accountant_approved"],
            "accountant_approved_by_name": review["prior_approvals"]["accountant_approved_by_name"],
            "accountant_approved_at": review["prior_approvals"]["accountant_approved_at"],
            "pending_compensatory_credits": pending,
            "payment_status": record.payment_status,
            "payment_channel": getattr(record, "payment_channel", None),
        }
        items.append(item)
        totals["count"] += 1
        totals["basic_salary"] += Decimal(str(item["basic_salary"] or 0))
        totals["gross_salary"] += Decimal(str(item["gross_salary"] or 0))
        totals["employee_insurance"] += Decimal(str(item["employee_insurance"] or 0))
        totals["employer_insurance"] += Decimal(str(item["employer_insurance"] or 0))
        totals["income_tax"] += Decimal(str(item["income_tax"] or 0))
        totals["deductions"] += Decimal(str(item["deductions"] or 0))
        totals["net_salary"] += Decimal(str(item["net_salary"] or 0))
        if item["is_pilot"]:
            totals["pilot_count"] += 1
        if item["accountant_approved"]:
            totals["accountant_approved_count"] += 1
        if item["lifecycle_status"] in {"locked", "paid"}:
            totals["locked_or_paid_count"] += 1
        totals["pending_compensatory_credits"] += int(pending)

    config = pilot_config()
    return {
        "period": {"year": int(year), "month": int(month), "label": f"{int(year)}-{int(month):02d}"},
        "is_designated_pilot_period": is_pilot_period(year, month),
        "pilot": config,
        "generated_for": "finance_pilot_reconciliation",
        "bank_transfers_enabled": config["bank_transfers_enabled"],
        "items": items,
        "totals": {key: (as_number(value) if isinstance(value, Decimal) else value) for key, value in totals.items()},
        "legal_rates": legal_rates_registry(),
        "outstanding_conditions": [
            condition
            for condition, active in (
                ("Complete accountant checklist before enabling bank transfers", not checklist_complete()),
                ("Bank transfers remain disabled", not bank_transfers_enabled()),
                (
                    "Resolve pending compensatory leave credits before treating the period as closed",
                    totals["pending_compensatory_credits"] > 0,
                ),
            )
            if active
        ],
    }
