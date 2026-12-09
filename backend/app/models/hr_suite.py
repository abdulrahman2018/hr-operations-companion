from decimal import Decimal

from app.extensions import db
from app.utils.money import as_number
from app.utils.timeutil import iso, local_now


class HrRecord(db.Model):
    __abstract__ = True

    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=local_now, onupdate=local_now)

    def to_dict(self):
        data = {"id": self.id, "created_at": iso(self.created_at)}
        for column in self.__table__.columns:
            if column.name in {"id", "created_at", "updated_at"}:
                continue
            value = getattr(self, column.name)
            if isinstance(value, Decimal):
                value = as_number(value)
            else:
                value = iso(value) if hasattr(value, "isoformat") else value
            data[column.name] = value
        employee = getattr(self, "employee", None)
        if employee is not None:
            data["employee_name"] = employee.full_name
            data["employee_code"] = employee.employee_code
            data["employee_photo_path"] = employee.photo_path
            data["employee_photo_updated_at"] = iso(employee.updated_at)
        vacancy = getattr(self, "vacancy", None)
        if vacancy is not None:
            data["vacancy_title"] = vacancy.title
        candidate = getattr(self, "candidate", None)
        if candidate is not None:
            data["candidate_name"] = candidate.full_name
        case = getattr(self, "case", None)
        if case is not None and getattr(case, "employee", None) is not None:
            data["employee_name"] = case.employee.full_name
            data["employee_code"] = case.employee.employee_code
            data["employee_photo_path"] = case.employee.photo_path
            data["employee_photo_updated_at"] = iso(case.employee.updated_at)
        course = getattr(self, "course", None)
        if course is not None:
            data["course_title"] = course.title
        plan = getattr(self, "plan", None)
        if plan is not None:
            data["plan_name"] = plan.name
        return data


def _employee_fk():
    return db.Column(db.Integer, db.ForeignKey("employees.id"), nullable=False, index=True)


class JobVacancy(HrRecord):
    __tablename__ = "job_vacancies"

    title = db.Column(db.String(120), nullable=False)
    department_name = db.Column(db.String(120), nullable=True)
    openings = db.Column(db.Integer, nullable=False, default=1)
    status = db.Column(db.String(20), nullable=False, default="open", index=True)
    description = db.Column(db.String(1000), nullable=True)


class Candidate(HrRecord):
    __tablename__ = "candidates"

    vacancy_id = db.Column(db.Integer, db.ForeignKey("job_vacancies.id"), nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), nullable=True)
    phone = db.Column(db.String(30), nullable=True)
    stage = db.Column(db.String(20), nullable=False, default="applied", index=True)
    notes = db.Column(db.String(1000), nullable=True)
    vacancy = db.relationship("JobVacancy")


class Interview(HrRecord):
    __tablename__ = "interviews"

    candidate_id = db.Column(db.Integer, db.ForeignKey("candidates.id"), nullable=False, index=True)
    scheduled_at = db.Column(db.DateTime, nullable=False)
    interviewer = db.Column(db.String(120), nullable=False)
    outcome = db.Column(db.String(20), nullable=False, default="scheduled")
    notes = db.Column(db.String(1000), nullable=True)
    candidate = db.relationship("Candidate")


class OnboardingCase(HrRecord):
    __tablename__ = "onboarding_cases"

    employee_id = _employee_fk()
    start_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="in_progress", index=True)
    notes = db.Column(db.String(1000), nullable=True)
    employee = db.relationship("Employee")


class OnboardingTask(HrRecord):
    __tablename__ = "onboarding_tasks"

    case_id = db.Column(db.Integer, db.ForeignKey("onboarding_cases.id"), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    due_date = db.Column(db.Date, nullable=True)
    done = db.Column(db.Boolean, nullable=False, default=False)
    case = db.relationship("OnboardingCase")


class OffboardingCase(HrRecord):
    __tablename__ = "offboarding_cases"

    employee_id = _employee_fk()
    kind = db.Column(db.String(20), nullable=False)
    last_day = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="open", index=True)
    clearance = db.Column(db.String(1000), nullable=True)
    assets_returned = db.Column(db.Boolean, nullable=False, default=False)
    employee = db.relationship("Employee")


class Appraisal(HrRecord):
    __tablename__ = "appraisals"

    employee_id = _employee_fk()
    period = db.Column(db.String(40), nullable=False)
    rating = db.Column(db.Integer, nullable=False)
    summary = db.Column(db.String(1000), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="draft")
    employee = db.relationship("Employee")


class Objective(HrRecord):
    __tablename__ = "objectives"

    employee_id = _employee_fk()
    title = db.Column(db.String(160), nullable=False)
    target = db.Column(db.String(160), nullable=False)
    progress = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(20), nullable=False, default="open")
    employee = db.relationship("Employee")


class Course(HrRecord):
    __tablename__ = "courses"

    title = db.Column(db.String(160), nullable=False)
    provider = db.Column(db.String(120), nullable=True)
    hours = db.Column(db.Integer, nullable=False, default=1)


class CourseEnrollment(HrRecord):
    __tablename__ = "course_enrollments"

    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False, index=True)
    employee_id = _employee_fk()
    status = db.Column(db.String(20), nullable=False, default="enrolled")
    completed_on = db.Column(db.Date, nullable=True)
    course = db.relationship("Course")
    employee = db.relationship("Employee")


class EmployeeDocument(HrRecord):
    __tablename__ = "employee_documents"

    employee_id = _employee_fk()
    category = db.Column(db.String(20), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    reference = db.Column(db.String(80), nullable=True)
    expires_on = db.Column(db.Date, nullable=True)
    file_path = db.Column(db.String(255), nullable=True)
    visibility = db.Column(db.String(20), nullable=False, default="hr_only")
    version = db.Column(db.Integer, nullable=False, default=1)
    notes = db.Column(db.String(500), nullable=True)
    employee = db.relationship("Employee")


class BenefitPlan(HrRecord):
    __tablename__ = "benefit_plans"

    name = db.Column(db.String(120), nullable=False)
    provider = db.Column(db.String(120), nullable=True)
    category = db.Column(db.String(20), nullable=False, default="medical")


class BenefitEnrollment(HrRecord):
    __tablename__ = "benefit_enrollments"

    plan_id = db.Column(db.Integer, db.ForeignKey("benefit_plans.id"), nullable=False, index=True)
    employee_id = _employee_fk()
    start_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="active")
    plan = db.relationship("BenefitPlan")
    employee = db.relationship("Employee")


class ExpenseClaim(HrRecord):
    __tablename__ = "expense_claims"

    employee_id = _employee_fk()
    claim_date = db.Column(db.Date, nullable=False)
    category = db.Column(db.String(40), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    description = db.Column(db.String(500), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="submitted", index=True)
    employee = db.relationship("Employee")


class HrLetter(HrRecord):
    __tablename__ = "hr_letters"

    employee_id = _employee_fk()
    letter_type = db.Column(db.String(40), nullable=False)
    purpose = db.Column(db.String(500), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="requested")
    employee = db.relationship("Employee")


class DisciplinaryCase(HrRecord):
    __tablename__ = "disciplinary_cases"

    employee_id = _employee_fk()
    kind = db.Column(db.String(20), nullable=False)
    opened_on = db.Column(db.Date, nullable=False)
    summary = db.Column(db.String(1000), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="open")
    outcome = db.Column(db.String(500), nullable=True)
    employee = db.relationship("Employee")


class LifecycleChange(HrRecord):
    __tablename__ = "lifecycle_changes"

    employee_id = _employee_fk()
    change_type = db.Column(db.String(20), nullable=False)
    effective_date = db.Column(db.Date, nullable=False)
    previous_value = db.Column(db.String(160), nullable=True)
    new_value = db.Column(db.String(160), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="planned")
    notes = db.Column(db.String(500), nullable=True)
    employee = db.relationship("Employee")


class WorkSite(HrRecord):
    __tablename__ = "work_sites"

    name = db.Column(db.String(120), nullable=False)
    code = db.Column(db.String(40), nullable=True)
    city = db.Column(db.String(80), nullable=True)
    address = db.Column(db.String(250), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="active", index=True)


class HeadcountPlan(HrRecord):
    __tablename__ = "headcount_plans"

    site_id = db.Column(db.Integer, db.ForeignKey("work_sites.id"), nullable=True, index=True)
    department_name = db.Column(db.String(120), nullable=True)
    period = db.Column(db.String(40), nullable=False)
    target_headcount = db.Column(db.Integer, nullable=False, default=0)
    allocated_headcount = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(20), nullable=False, default="draft")
    notes = db.Column(db.String(500), nullable=True)
    site = db.relationship("WorkSite")

    def to_dict(self):
        data = super().to_dict()
        if self.site is not None:
            data["site_name"] = self.site.name
        return data


class EmployeeCertification(HrRecord):
    __tablename__ = "employee_certifications"

    employee_id = _employee_fk()
    name = db.Column(db.String(160), nullable=False)
    authority = db.Column(db.String(120), nullable=True)
    issued_on = db.Column(db.Date, nullable=True)
    expires_on = db.Column(db.Date, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="valid")
    reference = db.Column(db.String(80), nullable=True)
    employee = db.relationship("Employee")


class EquipmentIssue(HrRecord):
    __tablename__ = "equipment_issues"

    employee_id = _employee_fk()
    item_type = db.Column(db.String(40), nullable=False)
    item_name = db.Column(db.String(160), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    issued_on = db.Column(db.Date, nullable=False)
    returned_on = db.Column(db.Date, nullable=True)
    condition = db.Column(db.String(40), nullable=False, default="good")
    status = db.Column(db.String(20), nullable=False, default="issued")
    notes = db.Column(db.String(500), nullable=True)
    employee = db.relationship("Employee")


class ServiceCase(HrRecord):
    __tablename__ = "service_cases"

    employee_id = _employee_fk()
    category = db.Column(db.String(40), nullable=False)
    subject = db.Column(db.String(160), nullable=False)
    details = db.Column(db.String(1000), nullable=False)
    priority = db.Column(db.String(20), nullable=False, default="normal")
    status = db.Column(db.String(20), nullable=False, default="open", index=True)
    resolution = db.Column(db.String(1000), nullable=True)
    employee = db.relationship("Employee")


class GrievanceCase(HrRecord):
    __tablename__ = "grievance_cases"

    employee_id = _employee_fk()
    opened_on = db.Column(db.Date, nullable=False)
    subject = db.Column(db.String(160), nullable=False)
    details = db.Column(db.String(1000), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="open")
    outcome = db.Column(db.String(500), nullable=True)
    restricted = db.Column(db.Boolean, nullable=False, default=True)
    employee = db.relationship("Employee")


class ScheduleTemplate(HrRecord):
    __tablename__ = "schedule_templates"

    name = db.Column(db.String(120), nullable=False)
    shift_label = db.Column(db.String(80), nullable=False)
    start_time = db.Column(db.String(8), nullable=False)
    end_time = db.Column(db.String(8), nullable=False)
    day_off = db.Column(db.String(20), nullable=False, default="friday")
    rotation_days = db.Column(db.Integer, nullable=False, default=7)
    notes = db.Column(db.String(500), nullable=True)


class OvertimeRequest(HrRecord):
    __tablename__ = "overtime_requests"

    employee_id = _employee_fk()
    work_date = db.Column(db.Date, nullable=False)
    hours = db.Column(db.Numeric(5, 2), nullable=False)
    reason = db.Column(db.String(500), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    review_note = db.Column(db.String(500), nullable=True)
    employee = db.relationship("Employee")


class NotificationPreference(HrRecord):
    __tablename__ = "notification_preferences"

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, unique=True, index=True)
    leave_alerts = db.Column(db.Boolean, nullable=False, default=True)
    attendance_alerts = db.Column(db.Boolean, nullable=False, default=True)
    document_expiry = db.Column(db.Boolean, nullable=False, default=True)
    lifecycle_alerts = db.Column(db.Boolean, nullable=False, default=True)
    payroll_alerts = db.Column(db.Boolean, nullable=False, default=True)
    schedule_alerts = db.Column(db.Boolean, nullable=False, default=True)
    email_enabled = db.Column(db.Boolean, nullable=False, default=False)
    email_payslip = db.Column(db.Boolean, nullable=False, default=True)
    email_schedule = db.Column(db.Boolean, nullable=False, default=True)
    reminder_days = db.Column(db.Integer, nullable=False, default=14)
