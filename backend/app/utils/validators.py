import re
from datetime import datetime, timedelta
from decimal import Decimal

from app.constants import (
    ATTENDANCE_STATUSES,
    EMPLOYMENT_STATUSES,
    EMPLOYMENT_TYPES,
    GENDERS,
    LEAVE_TYPES,
    PAYMENT_STATUSES,
    PAYROLL_DEDUCTIONS,
    PAYROLL_INCREASES,
    ROLES,
    payroll_labels,
)
from app.services.egypt_payroll import DEDUCTION_RULES, deduction_amount, money
from app.services.errors import ServiceError
from app.utils.money import parse_decimal, quantize_money
from app.utils.timeutil import local_today

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
BP_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$")
BP_ID_RE = BP_RE
UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
PHONE_RE = re.compile(r"^[0-9+\-(). ]{6,30}$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._@+-]{2,119}$")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _clean(value):
    if value is None:
        return ""
    text = str(value).strip()
    if any(ord(char) < 32 for char in text):
        return None
    return text


def _add_text(cleaned, data, field, errors, label, required=False, min_len=0, max_len=255):
    raw = _clean(data.get(field))
    if raw is None:
        errors[field] = f"{label} contains invalid characters."
        return
    if not raw:
        if required:
            errors[field] = f"{label} is required."
        else:
            cleaned[field] = None
        return
    if len(raw) < min_len:
        errors[field] = f"{label} must be at least {min_len} characters."
        return
    if len(raw) > max_len:
        errors[field] = f"{label} must be {max_len} characters or fewer."
        return
    cleaned[field] = raw


def _parse_date(value, field, errors, required=False):
    text = _clean(value)
    if text is None:
        errors[field] = "Enter a valid date."
        return None
    if not text:
        if required:
            errors[field] = "This field is required."
        return None
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        errors[field] = "Enter a valid date."
        return None


def _parse_time(value, field, errors, required=False):
    text = _clean(value)
    if text is None:
        errors[field] = "Enter a valid time."
        return None
    if not text:
        if required:
            errors[field] = "This field is required."
        return None
    if not TIME_RE.match(text[:5]):
        errors[field] = "Enter a valid time (HH:MM)."
        return None
    return datetime.strptime(text[:5], "%H:%M").time()


def _parse_money(value, field, errors, required=True):
    if value is None or str(value).strip() == "":
        if required:
            errors[field] = "This field is required."
        return None
    amount = parse_decimal(value)
    if amount is None:
        errors[field] = "Enter a valid amount."
        return None
    if amount < 0:
        errors[field] = "Amount cannot be negative."
        return None
    if amount > parse_decimal("10000000"):
        errors[field] = "Amount is too large."
        return None
    return quantize_money(amount)


def _checked(data, field):
    if field not in data:
        return True
    value = data.get(field)
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _parse_percent(value, field, errors, maximum="99999999.99"):
    if value in (None, ""):
        return None
    text = str(value).strip()
    if text.startswith("+") or text.startswith("-"):
        errors[field] = f"Enter a percentage from 0 to {maximum}."
        return None
    amount = parse_decimal(text)
    limit = parse_decimal(maximum)
    if amount is None or amount < 0 or amount > limit:
        errors[field] = f"Enter a percentage from 0 to {maximum}."
        return None
    return quantize_money(amount)


def _optional_int(value, field, errors):
    text = _clean(value)
    if text is None:
        errors[field] = "Enter a valid selection."
        return None
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        errors[field] = "Enter a valid selection."
        return None


def _optional_id(value, field, errors):
    """Accept a local integer id or a Supabase UUID string."""
    text = _clean(value)
    if text is None:
        errors[field] = "Enter a valid selection."
        return None
    if not text:
        return None
    if UUID_RE.match(text):
        return text.lower()
    try:
        return int(text)
    except ValueError:
        errors[field] = "Enter a valid selection."
        return None


_COMMON_PASSWORDS = {
    "password",
    "password123",
    "password1234",
    "password12345",
    "123456789012",
    "qwerty123456",
    "letmein12345",
    "welcome12345",
    "changeme1234",
    "admin1234567",
}


def validate_password(password):
    if not isinstance(password, str) or password != password.strip():
        return "Password must be 12 to 128 characters and include a letter and a number."
    if len(password) < 12 or len(password) > 128:
        return "Password must be 12 to 128 characters."
    if not any(char.isalpha() for char in password) or not any(char.isdigit() for char in password):
        return "Password must include at least one letter and one number."
    if password.lower() in _COMMON_PASSWORDS:
        return "Choose a less common password."
    return None


def validate_employee(data):
    if not isinstance(data, dict):
        raise ServiceError("Invalid employee details.", 400)
    errors = {}
    cleaned = {}
    _add_text(cleaned, data, "full_name", errors, "Full name", required=True, min_len=2, max_len=120)
    email = _clean(data.get("email"))
    if email is None:
        errors["email"] = "Email contains invalid characters."
    elif not email:
        errors["email"] = "Email is required."
    else:
        email = email.lower()
        if not EMAIL_RE.match(email) or len(email) > 120:
            errors["email"] = "Enter a valid email address."
        else:
            cleaned["email"] = email
    _add_text(cleaned, data, "phone", errors, "Phone number", max_len=30)
    if cleaned.get("phone") and not PHONE_RE.match(cleaned["phone"]):
        errors["phone"] = "Enter a valid phone number."
    _add_text(cleaned, data, "address", errors, "Address", max_len=250)
    gender = _clean(data.get("gender"))
    if gender is None:
        errors["gender"] = "Select a valid gender."
    elif not gender:
        cleaned["gender"] = None
    elif gender not in GENDERS:
        errors["gender"] = "Select a valid gender."
    else:
        cleaned["gender"] = gender
    dob = _parse_date(data.get("date_of_birth"), "date_of_birth", errors)
    if dob:
        today = local_today()
        age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
        if age < 16 or age > 100:
            errors["date_of_birth"] = "Enter a date of birth for an employee aged 16 to 100."
        else:
            cleaned["date_of_birth"] = dob
    else:
        cleaned["date_of_birth"] = None
    _add_text(cleaned, data, "nationality", errors, "Nationality", max_len=80)
    cleaned["department_id"] = _optional_int(data.get("department_id"), "department_id", errors)
    cleaned["lob_id"] = _optional_int(data.get("lob_id"), "lob_id", errors)
    _add_text(cleaned, data, "job_title", errors, "Job title", required=True, min_len=2, max_len=120)
    employment_type = _clean(data.get("employment_type"))
    if employment_type not in EMPLOYMENT_TYPES:
        errors["employment_type"] = "Select an employment type."
    else:
        cleaned["employment_type"] = employment_type
    joining = _parse_date(data.get("joining_date"), "joining_date", errors, required=True)
    if joining:
        today = local_today()
        if joining < today.replace(year=today.year - 70) or joining > today + timedelta(days=365):
            errors["joining_date"] = "Joining date is outside the allowed range."
        else:
            cleaned["joining_date"] = joining
    for date_field in ("probation_end", "confirmation_date", "contract_end", "termination_date"):
        parsed = _parse_date(data.get(date_field), date_field, errors)
        cleaned[date_field] = parsed
    cleaned["site_id"] = _optional_int(data.get("site_id"), "site_id", errors)
    salary = _parse_money(data.get("salary"), "salary", errors, required=True)
    if salary is not None:
        cleaned["salary"] = salary
    status = _clean(data.get("employment_status")) or "active"
    if status not in EMPLOYMENT_STATUSES:
        errors["employment_status"] = "Select an employment status."
    else:
        cleaned["employment_status"] = status
    _add_text(cleaned, data, "emergency_contact_name", errors, "Emergency contact name", max_len=120)
    _add_text(cleaned, data, "emergency_contact_phone", errors, "Emergency contact phone", max_len=30)
    if cleaned.get("emergency_contact_phone") and not PHONE_RE.match(cleaned["emergency_contact_phone"]):
        errors["emergency_contact_phone"] = "Enter a valid emergency phone number."
    _add_text(cleaned, data, "emergency_contact_relationship", errors, "Emergency contact relationship", max_len=50)
    bp_raw = data.get("external_ref", data.get("bp_id"))
    bp_id = _clean(bp_raw)
    if bp_id is None:
        errors["external_ref"] = "BP ID contains invalid characters."
    elif not bp_id:
        cleaned["external_ref"] = None
    elif not BP_RE.match(bp_id) or bp_id.lower() == str(cleaned.get("full_name") or "").strip().lower():
        errors["external_ref"] = "Enter the badge or directory BP ID. A name is not a BP ID."
    else:
        cleaned["external_ref"] = bp_id
    directory_id = _clean(data.get("supabase_employee_id"))
    if directory_id is None:
        errors["supabase_employee_id"] = "Directory id contains invalid characters."
    elif not directory_id:
        cleaned["supabase_employee_id"] = None
    elif not UUID_RE.match(directory_id):
        errors["supabase_employee_id"] = "Enter the directory employee id, or leave it blank when there is no directory identity."
    else:
        cleaned["supabase_employee_id"] = directory_id.lower()
    if errors:
        raise ServiceError("Please correct the highlighted fields.", 422, errors)
    return cleaned


def validate_contact(data):
    if not isinstance(data, dict):
        raise ServiceError("Invalid profile details.", 400)
    errors = {}
    cleaned = {}
    for field, label, max_len in (
        ("phone", "Phone number", 30),
        ("address", "Address", 250),
        ("emergency_contact_name", "Emergency contact name", 120),
        ("emergency_contact_phone", "Emergency contact phone", 30),
        ("emergency_contact_relationship", "Emergency contact relationship", 50),
    ):
        _add_text(cleaned, data, field, errors, label, max_len=max_len)
    if cleaned.get("phone") and not PHONE_RE.match(cleaned["phone"]):
        errors["phone"] = "Enter a valid phone number."
    if cleaned.get("emergency_contact_phone") and not PHONE_RE.match(cleaned["emergency_contact_phone"]):
        errors["emergency_contact_phone"] = "Enter a valid emergency phone number."
    if errors:
        raise ServiceError("Please correct the highlighted fields.", 422, errors)
    return cleaned


def validate_department(data):
    if not isinstance(data, dict):
        raise ServiceError("Invalid department details.", 400)
    errors = {}
    cleaned = {}
    _add_text(cleaned, data, "name", errors, "Department name", required=True, min_len=2, max_len=80)
    _add_text(cleaned, data, "description", errors, "Description", max_len=500)
    cleaned["manager_id"] = _optional_int(data.get("manager_id"), "manager_id", errors)
    if errors:
        raise ServiceError("Please correct the highlighted fields.", 422, errors)
    return cleaned


def validate_leave(data):
    if not isinstance(data, dict):
        raise ServiceError("Invalid leave request.", 400)
    errors = {}
    cleaned = {}
    leave_type = _clean(data.get("leave_type"))
    if leave_type not in LEAVE_TYPES:
        errors["leave_type"] = "Select a leave type."
    else:
        cleaned["leave_type"] = leave_type
    start = _parse_date(data.get("start_date"), "start_date", errors, required=True)
    end = _parse_date(data.get("end_date"), "end_date", errors, required=True)
    if start and end:
        if end < start:
            errors["end_date"] = "End date must be on or after the start date."
        else:
            days = (end - start).days + 1
            today = local_today()
            if leave_type == "maternity":
                limit = 122
            elif leave_type == "hajj":
                limit = 31
            elif leave_type in ("half_day", "hourly", "paternity"):
                limit = 1
            else:
                limit = 90
            if start < today - timedelta(days=365) or end > today + timedelta(days=365):
                errors["start_date"] = "Leave dates must be within one year of today."
            elif days > limit:
                errors["end_date"] = f"This leave type cannot be longer than {limit} days."
            else:
                cleaned["start_date"] = start
                cleaned["end_date"] = end
    if leave_type == "half_day":
        cleaned["portion"] = "half"
    elif leave_type == "hourly":
        cleaned["portion"] = "hourly"
    else:
        cleaned["portion"] = "full"
    if leave_type == "hourly":
        hours = parse_decimal(data.get("hours"))
        if hours is None or hours < Decimal("0.5") or hours > Decimal("8"):
            errors["hours"] = "Enter hours between 0.5 and 8."
        else:
            cleaned["hours"] = quantize_money(hours)
    else:
        cleaned["hours"] = None
    if leave_type == "maternity":
        cleaned["childbirth_date"] = _parse_date(data.get("childbirth_date"), "childbirth_date", errors, required=True)
    else:
        cleaned["childbirth_date"] = None
    _add_text(cleaned, data, "reason", errors, "Reason", required=True, min_len=5, max_len=1000)
    if errors:
        raise ServiceError("Please correct the highlighted fields.", 422, errors)
    return cleaned


def validate_attendance(data):
    if not isinstance(data, dict):
        raise ServiceError("Invalid attendance record.", 400)
    errors = {}
    cleaned = {}
    cleaned["employee_id"] = _optional_int(data.get("employee_id"), "employee_id", errors)
    if not cleaned["employee_id"]:
        errors["employee_id"] = "Select an employee."
    day = _parse_date(data.get("date"), "date", errors, required=True)
    if day:
        today = local_today()
        if day > today:
            errors["date"] = "Attendance date cannot be in the future."
        elif day < today - timedelta(days=730):
            errors["date"] = "Attendance date is too far in the past."
        else:
            cleaned["date"] = day
    status = _clean(data.get("status"))
    if status not in ATTENDANCE_STATUSES:
        errors["status"] = "Select an attendance status."
    else:
        cleaned["status"] = status
    check_in = _parse_time(data.get("check_in"), "check_in", errors)
    check_out = _parse_time(data.get("check_out"), "check_out", errors)
    cleaned["check_in"] = check_in
    cleaned["check_out"] = check_out
    if status in ("present", "late", "half_day") and not check_in:
        errors["check_in"] = "Check-in time is required for this status."
    if status in ("absent", "on_leave") and (check_in or check_out):
        errors["check_in"] = "Absent and on-leave records cannot include clock times."
    if check_out and not check_in:
        errors["check_out"] = "Check-out requires a check-in time."
    _add_text(cleaned, data, "notes", errors, "Notes", max_len=500)
    if errors:
        raise ServiceError("Please correct the highlighted fields.", 422, errors)
    return cleaned


def validate_payroll(data):
    if not isinstance(data, dict):
        raise ServiceError("Invalid payroll record.", 400)
    errors = {}
    cleaned = {}
    cleaned["employee_id"] = _optional_id(data.get("employee_id"), "employee_id", errors)
    if not cleaned["employee_id"]:
        errors["employee_id"] = "Select an employee."
    cleaned["lob_id"] = _optional_id(data.get("lob_id"), "lob_id", errors)
    cleaned["kpi_score"] = _parse_percent(data.get("kpi_score"), "kpi_score", errors, maximum="100")
    raw_kpi_amount = data.get("kpi_amount")
    if raw_kpi_amount in (None, ""):
        cleaned["kpi_amount"] = None
    else:
        cleaned["kpi_amount"] = _parse_money(raw_kpi_amount, "kpi_amount", errors)
    for flag in ("deduct_old_age", "deduct_end_of_service", "deduct_sickness", "deduct_martyr", "deduct_income_tax"):
        cleaned[flag] = _checked(data, flag)
    try:
        year = int(str(data.get("year")).strip())
        month = int(str(data.get("month")).strip())
    except (TypeError, ValueError):
        errors["month"] = "Select a valid month and year."
        year = month = None
    today = local_today()
    if year is not None and (year < 2000 or year > today.year + 1):
        errors["year"] = "Select a valid year."
    elif year is not None:
        cleaned["year"] = year
    if month is not None and not 1 <= month <= 12:
        errors["month"] = "Select a valid month."
    elif month is not None:
        cleaned["month"] = month
    for field in ("basic_salary", "allowances", "deductions"):
        amount = _parse_money(data.get(field) if data.get(field) not in (None, "") else "0", field, errors)
        if amount is not None:
            cleaned[field] = amount
    status = _clean(data.get("payment_status")) or "pending"
    if status not in PAYMENT_STATUSES:
        errors["payment_status"] = "Select a payment status."
    else:
        cleaned["payment_status"] = status
    payment_date = _parse_date(data.get("payment_date"), "payment_date", errors)
    if status == "paid":
        cleaned["payment_date"] = payment_date or local_today()
    else:
        cleaned["payment_date"] = None
    _add_text(cleaned, data, "notes", errors, "Notes", max_len=500)
    raw_ids = data.get("allowance_type_ids") or []
    if not isinstance(raw_ids, list):
        errors["allowance_type_ids"] = "Choose an allowance."
    else:
        parsed_ids = []
        for value in raw_ids:
            text = _clean(value)
            if not text:
                continue
            if UUID_RE.match(text):
                parsed_ids.append(text.lower())
                continue
            try:
                parsed_ids.append(int(text))
            except (TypeError, ValueError):
                errors["allowance_type_ids"] = "Choose an allowance."
                parsed_ids = []
                break
        cleaned["allowance_type_ids"] = parsed_ids
    cleaned["increases"] = _payroll_lines(data.get("increases"), "increases", payroll_labels(PAYROLL_INCREASES), errors, with_flags=True)
    cleaned["deduction_lines"] = _payroll_lines(data.get("deduction_lines"), "deduction_lines", payroll_labels(PAYROLL_DEDUCTIONS), errors, with_flags=False)
    if cleaned.get("basic_salary") is not None:
        _price_legal_deductions(cleaned, errors)
        _price_legal_increases(cleaned, errors)
        _validate_si_exclusions(cleaned, errors)
    if errors:
        raise ServiceError("Please correct the highlighted fields.", 422, errors)
    return cleaned


def _payroll_lines(raw, field, catalog, errors, with_flags):
    from app.services.egypt_payroll import INCREASE_RULES

    if raw is None:
        return []
    if not isinstance(raw, list):
        errors[field] = "Enter each line separately."
        return []
    if len(raw) > 40:
        errors[field] = "Use 40 lines or fewer."
        return []
    cleaned = []
    for index, item in enumerate(raw):
        prefix = f"{field}.{index}"
        if not isinstance(item, dict):
            errors[prefix] = "Enter a complete line."
            continue
        category = _clean(item.get("category"))
        if category not in catalog:
            errors[f"{prefix}.category"] = "Choose a type."
            label = None
        else:
            label = catalog[category]
        rule = DEDUCTION_RULES.get(category) if not with_flags else INCREASE_RULES.get(category)
        quantity = None
        amount = None
        if rule and rule.get("unit"):
            quantity = _parse_quantity(item.get("quantity"), f"{prefix}.quantity", errors, rule)
            # Optional manual override amount is ignored for statutory lines; engine prices from quantity.
            amount = None
        else:
            amount = _parse_money(item.get("amount"), f"{prefix}.amount", errors)
            if amount is not None and amount <= 0:
                errors[f"{prefix}.amount"] = "Enter an amount greater than zero."
        work_date = None
        if with_flags and item.get("work_date") not in (None, ""):
            work_date = _parse_date(item.get("work_date"), f"{prefix}.work_date", errors)
        start_time = None
        end_time = None
        if with_flags and (item.get("start_time") not in (None, "") or item.get("end_time") not in (None, "")):
            start_time = str(item.get("start_time") or "").strip()
            end_time = str(item.get("end_time") or "").strip()
            if not start_time or not end_time:
                errors[f"{prefix}.start_time"] = "Enter both start and end times for overtime classification."
            else:
                from app.services.egypt_payroll import _parse_clock

                if _parse_clock(start_time) is None:
                    errors[f"{prefix}.start_time"] = "Use HH:MM for the start time."
                if _parse_clock(end_time) is None:
                    errors[f"{prefix}.end_time"] = "Use HH:MM for the end time."
        compensation_mode = None
        if with_flags and category in ("holiday", "rest_day"):
            mode = str(item.get("compensation_mode") or "cash").strip()
            if category == "holiday" and mode not in ("cash", "compensatory_day"):
                errors[f"{prefix}.compensation_mode"] = "Choose cash or compensatory_day."
            elif category == "rest_day":
                compensation_mode = "cash_and_day_off"
            else:
                compensation_mode = mode
        worked = None
        if with_flags and item.get("worked") not in (None, ""):
            worked = _clean(item.get("worked"))
            if worked is None:
                errors[f"{prefix}.worked"] = "Days or hours contain invalid characters."
            elif len(worked) > 40:
                errors[f"{prefix}.worked"] = "Use 40 characters or fewer."
            elif not worked:
                worked = None
        reason = _clean(item.get("reason"))
        if reason is None:
            errors[f"{prefix}.reason"] = "Reason contains invalid characters."
        elif len(reason) < 3:
            errors[f"{prefix}.reason"] = "Enter a reason of at least 3 characters."
        elif len(reason) > 500:
            errors[f"{prefix}.reason"] = "Reason must be 500 characters or fewer."
        if (
            f"{prefix}.category" in errors
            or f"{prefix}.amount" in errors
            or f"{prefix}.quantity" in errors
            or f"{prefix}.worked" in errors
            or f"{prefix}.work_date" in errors
            or f"{prefix}.start_time" in errors
            or f"{prefix}.end_time" in errors
            or f"{prefix}.compensation_mode" in errors
            or f"{prefix}.reason" in errors
            or prefix in errors
        ):
            continue
        row = {
            "category": category,
            "label": label,
            "amount": amount,
            "reason": reason,
            "quantity": quantity,
            "unit": rule.get("unit") if rule else None,
            "worked": worked,
            "work_date": work_date.isoformat() if hasattr(work_date, "isoformat") else work_date,
            "start_time": start_time,
            "end_time": end_time,
            "compensation_mode": compensation_mode,
            "reduces_wage": bool(rule.get("reduces_wage")) if rule and not with_flags else False,
            "legal_basis": rule.get("legal_basis") if rule else None,
            "statutory": bool(rule) if with_flags else False,
        }
        if with_flags:
            row["taxable"] = bool(item.get("taxable", True))
            row["insurable"] = bool(item.get("insurable", True))
        else:
            row["taxable"] = False
            row["insurable"] = False
        cleaned.append(row)
    return cleaned


def _parse_quantity(value, field, errors, rule):
    if value is None or str(value).strip() == "":
        unit = {"days": "days", "half_days": "half days", "minutes": "minutes"}.get(rule["unit"], "a quantity")
        errors[field] = f"Enter the {unit}."
        return None
    amount = parse_decimal(value)
    if amount is None or amount <= 0:
        errors[field] = "Enter a quantity greater than zero."
        return None
    cap = rule.get("max_quantity")
    if cap is not None and amount > cap:
        if rule["unit"] == "days" and cap == Decimal("5"):
            errors[field] = "Article 143 allows at most five days of basic wage in the month."
        else:
            errors[field] = "That quantity is too large for one month."
        return None
    return quantize_money(amount)


def _price_legal_deductions(cleaned, errors):
    basic = cleaned["basic_salary"]
    penalty_days = Decimal("0")
    damage_total = Decimal("0")
    unpaid = Decimal("0")
    damage_cap = money(basic * Decimal("5") / Decimal("30"))
    for row in cleaned["deduction_lines"]:
        rule = DEDUCTION_RULES.get(row["category"])
        if rule and rule.get("unit"):
            if row.get("quantity") is None:
                continue
            row["amount"] = deduction_amount(basic, row["category"], row["quantity"])
            if row["reduces_wage"]:
                unpaid += row["amount"]
            if row["category"] == "penalty":
                penalty_days += Decimal(str(row["quantity"]))
        elif row["category"] == "damage" and row.get("amount"):
            damage_total += row["amount"]
    if penalty_days > Decimal("5"):
        errors["deduction_lines"] = "Disciplinary deductions cannot exceed five days of basic wage in one month."
    if damage_total > damage_cap:
        errors["deduction_lines"] = f"Damage recovered this month cannot exceed five days of basic wage ({damage_cap} EGP)."
    if unpaid > basic:
        errors["deduction_lines"] = "Unpaid time cannot exceed the basic salary."


def _price_legal_increases(cleaned, errors):
    """Price Art. 121 / Art. 129 lines from Art. 1 wage; auto-split day/night OT from clock times."""
    from app.constants import PAYROLL_INCREASES
    from app.services.egypt_payroll import (
        INCREASE_RULES,
        compensatory_credit_specs,
        split_ot_hours_day_night,
        statutory_increase_breakdown,
        statutory_reference_wage,
    )

    labels = {code: label for code, label, _group in PAYROLL_INCREASES}
    basic = cleaned["basic_salary"]
    flat = cleaned.get("allowances") or Decimal("0")
    increases = list(cleaned.get("increases") or [])
    # Expand OT rows that include start/end into day + night quantities before pricing.
    expanded = []
    for index, row in enumerate(increases):
        rule = INCREASE_RULES.get(row.get("category"))
        if rule and rule.get("unit") == "hours" and (row.get("start_time") or row.get("end_time")):
            if not row.get("work_date"):
                errors[f"increases.{index}.work_date"] = "Enter the work date to classify day vs night overtime."
                expanded.append(row)
                continue
            if not (row.get("start_time") and row.get("end_time")):
                expanded.append(row)
                continue
        if (
            rule
            and rule.get("unit") == "hours"
            and row.get("start_time")
            and row.get("end_time")
            and row.get("work_date")
        ):
            try:
                split = split_ot_hours_day_night(row["work_date"], row["start_time"], row["end_time"])
            except ValueError:
                errors[f"increases.{index}.start_time"] = "Could not classify overtime hours from those times."
                expanded.append(row)
                continue
            if split["day_hours"] <= 0 and split["night_hours"] <= 0:
                errors[f"increases.{index}.quantity"] = "Overtime interval has no duration."
                expanded.append(row)
                continue
            base_reason = row.get("reason") or "Overtime"
            # Drop clock times on children so re-validation does not re-split already split rows.
            shared = {**row, "start_time": None, "end_time": None}
            if split["day_hours"] > 0:
                expanded.append(
                    {
                        **shared,
                        "category": "overtime",
                        "label": labels.get("overtime", row.get("label")),
                        "quantity": split["day_hours"],
                        "ot_classification": {
                            "sunrise": split["sunrise"],
                            "sunset": split["sunset"],
                            "period": "day",
                            "source_start": row.get("start_time"),
                            "source_end": row.get("end_time"),
                        },
                        "reason": (
                            f"{base_reason} — auto day OT {split['day_hours']}h "
                            f"(sunset {split['sunset']} Cairo approx)"
                        )[:500],
                    }
                )
            if split["night_hours"] > 0:
                expanded.append(
                    {
                        **shared,
                        "category": "overtime_night",
                        "label": labels.get("overtime_night", "Night overtime (Art. 121)"),
                        "quantity": split["night_hours"],
                        "ot_classification": {
                            "sunrise": split["sunrise"],
                            "sunset": split["sunset"],
                            "period": "night",
                            "source_start": row.get("start_time"),
                            "source_end": row.get("end_time"),
                        },
                        "reason": (
                            f"{base_reason} — auto night OT {split['night_hours']}h "
                            f"(night after {split['sunset']} Cairo approx)"
                        )[:500],
                    }
                )
            continue
        expanded.append(row)
    cleaned["increases"] = expanded

    reference = statutory_reference_wage(basic, flat, expanded)
    cleaned["statutory_reference_wage"] = reference
    ot_hours = Decimal("0")
    by_date = {}
    breakdowns = []
    for index, row in enumerate(cleaned.get("increases") or []):
        rule = INCREASE_RULES.get(row.get("category"))
        if not rule:
            continue
        if row.get("quantity") is None:
            errors[f"increases.{index}.quantity"] = "Enter hours or days for this statutory line."
            continue
        mode = row.get("compensation_mode")
        if row["category"] == "holiday" and mode == "compensatory_day" and not row.get("work_date"):
            errors[f"increases.{index}.work_date"] = "Enter the holiday date for compensatory leave tracking."
        if row["category"] == "rest_day" and not row.get("work_date"):
            errors[f"increases.{index}.work_date"] = "Enter the rest-day date so the compensatory day off can be tracked."
        detail = statutory_increase_breakdown(
            reference, row["category"], row["quantity"], compensation_mode=mode
        )
        row["amount"] = detail["amount"]
        row["unit"] = detail["unit"]
        row["legal_basis"] = detail["legal_basis"]
        row["statutory"] = True
        row["statutory_detail"] = detail["detail"]
        row["reference_wage"] = detail["reference_wage"]
        if not row.get("reason") or row["reason"] in ("n/a", "N/A", "ot", "OT"):
            row["reason"] = detail["detail"][:500]
        elif detail["detail"] not in row["reason"]:
            row["reason"] = f"{row['reason']} — {detail['detail']}"[:500]
        if not row.get("worked"):
            row["worked"] = f"{detail['quantity']} {detail['unit']}"
        breakdowns.append(detail)
        if rule["unit"] == "hours":
            ot_hours += Decimal(str(row["quantity"]))
        work_date = row.get("work_date")
        if work_date:
            bucket = by_date.setdefault(str(work_date), [])
            bucket.append(row["category"])
    if ot_hours > INCREASE_RULES["overtime"]["max_quantity"]:
        errors["increases"] = "Overtime hours exceed the monthly presence limit (max 4 OT hours/day × 31)."
    for day, cats in by_date.items():
        unique = set(cats)
        if "rest_day" in unique and "holiday" in unique:
            errors["increases"] = f"{day}: the same date cannot be both a rest day and a public holiday."
        if ("overtime" in unique or "overtime_night" in unique) and ("rest_day" in unique or "holiday" in unique):
            errors["increases"] = (
                f"{day}: do not combine overtime hours with rest-day or holiday day compensation "
                "on the same date — choose one statutory basis."
            )
        if cats.count("overtime") > 1 or cats.count("overtime_night") > 1:
            errors["increases"] = f"{day}: duplicate overtime entries for the same period are not allowed."
    cleaned["statutory_breakdown"] = breakdowns
    cleaned["compensatory_credits"] = compensatory_credit_specs(cleaned.get("increases") or [])
    cleaned["statutory_errors"] = [errors[key] for key in sorted(errors) if key.startswith("increases")]


def _validate_si_exclusions(cleaned, errors):
    from app.services.egypt_payroll import apply_si_allowance_exclusions

    unpaid = Decimal("0")
    for row in cleaned.get("deduction_lines") or []:
        if row.get("reduces_wage") and row.get("amount"):
            unpaid += row["amount"]
    earned = money(cleaned["basic_salary"] - unpaid)
    if earned < 0:
        earned = Decimal("0.00")
    allowance_rows = []
    for row in cleaned.get("increases") or []:
        if row.get("amount") is None:
            continue
        allowance_rows.append(row)
    # Flat allowances field is treated as a generic insurable/taxable bucket (not SI-excludable by category).
    flat = cleaned.get("allowances") or Decimal("0")
    if flat:
        allowance_rows.append({"category": "other", "amount": flat, "insurable": True})
    result = apply_si_allowance_exclusions(earned, allowance_rows)
    cleaned["si_exclusion"] = {
        "insurable_allowances": result["insurable_allowances"],
        "excluded_allowances": result["excluded_allowances"],
        "max_exclusion": result["max_exclusion"],
        "reference_wage": result["reference_wage"],
        "exclusion_rate": result["exclusion_rate"],
    }
    if result["errors"]:
        errors["increases"] = result["errors"][0]


def validate_user(data, partial=False):
    if not isinstance(data, dict):
        raise ServiceError("Invalid account details.", 400)
    errors = {}
    cleaned = {}
    if not partial or "username" in data:
        username = _clean(data.get("username"))
        if username is None:
            errors["username"] = "Username contains invalid characters."
        elif not username or not USERNAME_RE.match(username):
            errors["username"] = "Use 3 to 120 letters, numbers, dots, hyphens, underscores, or an email address."
        else:
            cleaned["username"] = username.lower()
    if not partial or "email" in data:
        email = _clean(data.get("email"))
        if email is None:
            errors["email"] = "Email contains invalid characters."
        elif not email or not EMAIL_RE.match(email.lower()) or len(email) > 120:
            errors["email"] = "Enter a valid email address."
        else:
            cleaned["email"] = email.lower()
    if not partial or "role" in data:
        role = _clean(data.get("role"))
        if role not in ROLES:
            errors["role"] = "Select a valid role."
        else:
            cleaned["role"] = role
    if not partial or "employee_id" in data:
        cleaned["employee_id"] = _optional_id(data.get("employee_id"), "employee_id", errors)
    if not partial or "is_active" in data:
        value = data.get("is_active", True)
        if isinstance(value, bool):
            cleaned["is_active"] = value
        elif str(value).lower() in ("true", "1", "yes"):
            cleaned["is_active"] = True
        elif str(value).lower() in ("false", "0", "no"):
            cleaned["is_active"] = False
        else:
            errors["is_active"] = "Select whether the account is active."
    if not partial or "password" in data:
        password = data.get("password")
        message = validate_password(password) if password is not None else "Password is required."
        if message and (not partial or "password" in data):
            if partial and data.get("password") in (None, ""):
                pass
            else:
                errors["password"] = message
        elif password:
            cleaned["password"] = password
    if errors:
        raise ServiceError("Please correct the highlighted fields.", 422, errors)
    return cleaned


def validate_settings(data):
    if not isinstance(data, dict):
        raise ServiceError("Invalid settings.", 400)
    errors = {}
    cleaned = {}
    name = _clean(data.get("company_name"))
    if not name or len(name) < 2 or len(name) > 80:
        errors["company_name"] = "Company name must be 2 to 80 characters."
    else:
        cleaned["company_name"] = name
    currency = _clean(data.get("currency"))
    if not currency or not re.fullmatch(r"[A-Za-z]{3}", currency):
        errors["currency"] = "Use a 3-letter currency code such as EGP."
    else:
        cleaned["currency"] = currency.upper()
    for field, label in (("work_start", "Work start"), ("late_after", "Late threshold")):
        text = _clean(data.get(field))
        if not text or not TIME_RE.match(text):
            errors[field] = f"{label} must be a time like 09:15."
        else:
            cleaned[field] = text
    try:
        hours = float(str(data.get("half_day_hours")).strip())
    except (TypeError, ValueError):
        hours = None
    if hours is None or hours <= 0 or hours > 12:
        errors["half_day_hours"] = "Half-day hours must be between 0 and 12."
    else:
        cleaned["half_day_hours"] = f"{hours:g}"
    if "work_start" in cleaned and "late_after" in cleaned and cleaned["late_after"] < cleaned["work_start"]:
        errors["late_after"] = "Late threshold cannot be earlier than the work start time."
    for field, label in (("late_grace_minutes", "Late grace"), ("early_grace_minutes", "Early departure grace")):
        if field not in data or data.get(field) in (None, ""):
            continue
        try:
            minutes = int(str(data.get(field)).strip())
        except (TypeError, ValueError):
            minutes = None
        if minutes is None or minutes < 0 or minutes > 180:
            errors[field] = f"{label} must be a whole number from 0 to 180."
        else:
            cleaned[field] = str(minutes)
    for field, label, required in (
        ("hr_email", "HR email", False),
        ("it_email", "IT email", False),
    ):
        if field not in data:
            continue
        text = _clean(data.get(field))
        if text is None:
            errors[field] = f"{label} contains invalid characters."
        elif not text:
            cleaned[field] = ""
        elif not EMAIL_RE.match(text):
            errors[field] = f"{label} must be a valid email address."
        else:
            cleaned[field] = text
    for field, label in (("hr_phone", "HR phone"), ("it_phone", "IT phone")):
        if field not in data:
            continue
        text = _clean(data.get(field))
        if text is None:
            errors[field] = f"{label} contains invalid characters."
        elif not text:
            cleaned[field] = ""
        elif not PHONE_RE.match(text):
            errors[field] = f"{label} must be 6 to 30 characters."
        else:
            cleaned[field] = text
    if "support_hours" in data:
        text = _clean(data.get("support_hours"))
        if text is None:
            errors["support_hours"] = "Support hours contain invalid characters."
        elif len(text) > 120:
            errors["support_hours"] = "Support hours must be 120 characters or fewer."
        else:
            cleaned["support_hours"] = text
    if errors:
        raise ServiceError("Please correct the highlighted fields.", 422, errors)
    return cleaned


def validate_attendance_correction(data):
    if not isinstance(data, dict):
        raise ServiceError("Invalid attendance correction.", 400)
    errors = {}
    cleaned = {}
    try:
        cleaned["date"] = datetime.strptime(str(data.get("date") or ""), "%Y-%m-%d").date()
    except ValueError:
        errors["date"] = "Enter a valid date."
    else:
        if cleaned["date"] > local_today():
            errors["date"] = "A correction cannot be requested for a future date."
    for field, label in (("check_in", "Check-in"), ("check_out", "Check-out")):
        text = _clean(data.get(field))
        if text is None:
            errors[field] = f"{label} contains invalid characters."
        elif not text:
            cleaned[field] = None
        elif not TIME_RE.match(text[:5]):
            errors[field] = f"{label} must be a time like 15:00."
        else:
            cleaned[field] = datetime.strptime(text[:5], "%H:%M").time()
    if not errors.get("check_in") and not errors.get("check_out") and not cleaned.get("check_in") and not cleaned.get("check_out"):
        errors["check_in"] = "Enter the check-in time, the check-out time, or both."
    reason = _clean(data.get("reason"))
    if reason is None:
        errors["reason"] = "Reason contains invalid characters."
    elif len(reason) < 3 or len(reason) > 500:
        errors["reason"] = "Reason must be 3 to 500 characters."
    else:
        cleaned["reason"] = reason
    if errors:
        raise ServiceError("Please correct the highlighted fields.", 422, errors)
    return cleaned


def truthy(value):
    return str(value).strip().lower() in ("1", "true", "yes", "on")
