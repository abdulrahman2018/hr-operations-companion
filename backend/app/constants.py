ROLE_SUPER_ADMIN = "super_admin"
ROLE_HR_ADMIN = "hr_admin"
ROLE_TEAM_LEADER = "team_leader"
ROLE_EMPLOYEE = "employee"
ROLES = (ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_TEAM_LEADER, ROLE_EMPLOYEE)
ADMIN_ROLES = (ROLE_SUPER_ADMIN, ROLE_HR_ADMIN)
SELF_SCOPED_ROLES = (ROLE_TEAM_LEADER, ROLE_EMPLOYEE)

# Exclusive live Super Admin HRID. Public registration and ordinary user-management
# endpoints must not assign super_admin to any other account.
EXCLUSIVE_SUPER_ADMIN_USERNAME = "100045072"


def sees_only_own_records(role):
    return role in SELF_SCOPED_ROLES

EMPLOYMENT_TYPES = ("full_time", "part_time", "contract", "intern")
EMPLOYMENT_STATUSES = ("active", "inactive")
GENDERS = ("male", "female", "other", "undisclosed")

ATTENDANCE_STATUSES = ("present", "absent", "late", "half_day", "on_leave")
PRESENT_STATUSES = ("present", "late", "half_day")

LEAVE_TYPES = (
    "annual", "casual", "emergency", "sick", "maternity", "paternity",
    "examination", "hajj", "public_holiday", "unpaid", "half_day", "hourly", "other",
)
LEAVE_STATUSES = ("pending", "documents_requested", "approved", "rejected", "cancelled")

PAYMENT_STATUSES = ("pending", "paid")

DEFAULT_SETTINGS = {
    "company_name": "HR Management System",
    "currency": "EGP",
    "work_start": "09:00",
    "late_after": "09:15",
    "half_day_hours": "4",
    "late_grace_minutes": "10",
    "early_grace_minutes": "10",
    "employee_seq": "0",
    "payroll_reconciliation_required": "0",
    "payroll_block_critical": "1",
    "payroll_tolerance": "0.01",
    # Finance pilot: only the designated period may be finalized; bank transfers stay off.
    "payroll_pilot_mode": "1",
    "payroll_pilot_year": "2027",
    "payroll_pilot_month": "3",
    "payroll_bank_transfers_enabled": "0",
    "payroll_pilot_checklist_complete": "0",
    "hr_email": "hr@company.local",
    "hr_phone": "",
    "it_email": "it@company.local",
    "it_phone": "",
    "support_hours": "Sunday–Thursday, 10:00–18:00 Cairo time",
}
PUBLIC_SETTINGS = (
    "company_name",
    "currency",
    "work_start",
    "late_after",
    "half_day_hours",
    "late_grace_minutes",
    "early_grace_minutes",
    "payroll_pilot_mode",
    "payroll_pilot_year",
    "payroll_pilot_month",
    "payroll_bank_transfers_enabled",
    "hr_email",
    "hr_phone",
    "it_email",
    "it_phone",
    "support_hours",
)

# code, label, group. Each increase is added to gross pay. Taxable and insurable start on.
PAYROLL_INCREASES = (
    ("housing", "Housing allowance", "Allowances"),
    ("transport", "Transportation allowance", "Allowances"),
    ("meal", "Meal allowance", "Allowances"),
    ("phone", "Phone allowance", "Allowances"),
    ("cost_of_living", "Cost of living allowance", "Allowances"),
    ("nature_of_work", "Nature of work allowance", "Allowances"),
    ("representation", "Representation allowance", "Allowances"),
    ("clothing", "Clothing allowance", "Allowances"),
    ("car", "Car allowance", "Allowances"),
    ("fuel", "Fuel allowance", "Allowances"),
    ("internet", "Internet allowance", "Allowances"),
    ("education", "Education allowance", "Allowances"),
    ("family", "Family allowance", "Allowances"),
    ("hazard", "Hazard allowance", "Allowances"),
    ("acting", "Acting allowance", "Allowances"),
    ("language", "Language premium", "Allowances"),
    ("technical", "Technical allowance", "Allowances"),
    ("overtime", "Daytime overtime (Art. 121)", "Time and shifts"),
    ("overtime_night", "Night overtime (Art. 121)", "Time and shifts"),
    ("in_lieu", "In lieu of double pay", "Time and shifts"),
    ("weekend", "Weekend work", "Time and shifts"),
    ("holiday", "Public holiday pay (Art. 129)", "Time and shifts"),
    ("rest_day", "Rest day pay (Art. 121)", "Time and shifts"),
    ("shift", "Shift allowance", "Time and shifts"),
    ("night", "Night shift allowance (non-OT)", "Time and shifts"),
    ("on_call", "On-call allowance", "Time and shifts"),
    ("bonus", "Bonus", "Variable pay"),
    ("annual_bonus", "Annual bonus", "Variable pay"),
    ("attendance_bonus", "Attendance bonus", "Variable pay"),
    ("performance", "Performance bonus", "Variable pay"),
    ("incentive", "Incentive", "Variable pay"),
    ("kpi_incentive", "Base incentive (KPIs)", "Variable pay"),
    ("commission", "Commission", "Variable pay"),
    ("sales_bonus", "Sales bonus", "Variable pay"),
    ("referral", "Referral bonus", "Variable pay"),
    ("welcome", "Welcome bonus / SOR", "Variable pay"),
    ("legacy", "Legacy bonus", "Variable pay"),
    ("competition", "Competition incentive", "Variable pay"),
    ("raise", "Salary increase", "Adjustments"),
    ("retroactive", "Retroactive pay", "Adjustments"),
    ("leave_encashment", "Leave encashment", "Adjustments"),
    ("relocation", "Relocation allowance", "Adjustments"),
    ("refund_working", "Refund of working days", "Adjustments"),
    ("out_of_cycle_earning", "Cash in advance - out of cycle", "Adjustments"),
    ("other", "Other increase", "Adjustments"),
)
PAYROLL_DEDUCTIONS = (
    ("absence", "Absence", "Attendance"),
    ("lateness", "Lateness", "Attendance"),
    ("early_leave", "Early leave", "Attendance"),
    ("unpaid_leave", "Unpaid leave", "Attendance"),
    ("half_day", "Half day", "Attendance"),
    ("advance", "Salary advance", "Recoveries"),
    ("loan", "Loan installment", "Recoveries"),
    ("penalty", "Penalty", "Recoveries"),
    ("disciplinary", "Disciplinary actions", "Recoveries"),
    ("damage", "Damage or loss", "Recoveries"),
    ("medical", "Medical insurance", "Benefits and funds"),
    ("medical_extra", "Medical insurance extra", "Benefits and funds"),
    ("dependent", "Dependent deduction", "Benefits and funds"),
    ("life_insurance", "Life insurance", "Benefits and funds"),
    ("union", "Staff fund", "Benefits and funds"),
    ("syndicate", "Syndicate subscription", "Benefits and funds"),
    ("savings", "Savings fund", "Benefits and funds"),
    ("court", "Court order", "Other"),
    ("alimony", "Alimony", "Other"),
    ("uniform", "Uniform", "Other"),
    ("canteen", "Canteen", "Other"),
    ("phone_overage", "Phone overage", "Other"),
    ("parking", "Parking", "Other"),
    ("charity", "Charity", "Other"),
    ("out_of_cycle", "Deduction - out of cycle", "Other"),
    ("other", "Other deduction", "Other"),
)


def payroll_labels(rows):
    return {code: label for code, label, *_rest in rows}
INSURANCE_DEDUCTION_REASON = (
    "Employee share of 11% of the insurable wage under Social Insurance and Pensions Law No. 148 of 2019: "
    "9% for old age, disability and death, 1% for the end-of-service reward, and 1% for sickness."
)
TAX_DEDUCTION_REASON = (
    "Monthly salary tax under Income Tax Law No. 91 of 2005, as amended by Law No. 7 of 2024. "
    "The year's taxable pay, after this insurance share and the personal exemption, is rounded down to the nearest ten pounds, "
    "taxed on the legal brackets, and divided by 12. The exemption is EGP 20,000, or EGP 30,000 when the employee has a disability."
)
MARTYR_DEDUCTION_REASON = (
    "0.05% of gross salary under Law No. 16 of 2018, as amended by Law No. 4 of 2021. "
    "That is five pounds in every ten thousand. It is taken after salary tax and is separate from social insurance."
)
EMPLOYER_INSURANCE_REASON = (
    "Employer share of 18.75% of the insurable wage under Social Insurance and Pensions Law No. 148 of 2019: "
    "12% old age, disability and death, 1% end-of-service reward, 1.5% work injury, 3.25% sickness, and 1% unemployment. "
    "It is not taken from the employee."
)
