"""In-app Help, User Policy, and Security Policy content."""

from __future__ import annotations

from app.services import remote_settings, settings as local_settings
from app.services.remote_hr import using_remote


def _setting(key, default=""):
    try:
        if using_remote():
            value = remote_settings.get_setting(key, default)
        else:
            value = local_settings.get_setting(key, default)
    except Exception:
        value = default
    if value is None:
        return default
    return str(value).strip()


def support_contacts():
    return {
        "hr_email": _setting("hr_email", "hr@company.local"),
        "hr_phone": _setting("hr_phone", ""),
        "it_email": _setting("it_email", "it@company.local"),
        "it_phone": _setting("it_phone", ""),
        "support_hours": _setting("support_hours", "Sunday–Thursday, 10:00–18:00 Cairo time"),
        "company_name": _setting("company_name", "HR Management System"),
    }


def help_payload():
    contacts = support_contacts()
    return {
        "contacts": contacts,
        "faq": [
            {
                "q": "How do I check in?",
                "a": "Open Attendance from the left menu. Use Check in when your shift starts, then Check out when you finish.",
            },
            {
                "q": "Where do I request leave?",
                "a": "Open Leave, choose the leave type and dates, then submit. Pending requests wait for HR or your team leader.",
            },
            {
                "q": "Where is my payslip?",
                "a": "Open Payroll (or Payslip). After payroll is approved you can view, print, download PDF, or email it to yourself.",
            },
            {
                "q": "How do I change my password or photo?",
                "a": "Open My profile from the top-right menu. Update your phone, emergency contacts, photo, or password there.",
            },
            {
                "q": "Who do I contact for HR or IT help?",
                "a": f"HR: {contacts['hr_email'] or 'not set'} {contacts['hr_phone']}. IT: {contacts['it_email'] or 'not set'} {contacts['it_phone']}. Hours: {contacts['support_hours']}.",
            },
        ],
        "user_policy": {
            "title": "User policy",
            "sections": [
                {
                    "heading": "Acceptable use",
                    "body": "Use this HR system only for work attendance, leave, schedules, payroll self-service, and people operations. Do not share your password or sign in for another person.",
                },
                {
                    "heading": "Your information",
                    "body": "You may update your phone, address, emergency contacts, and profile photo. Legal name, job title, salary, and role changes are made by HR or Super Admin.",
                },
                {
                    "heading": "Records and honesty",
                    "body": "Check-in, leave requests, schedule exchanges, and expense claims must be accurate. False punches or forged documents can lead to disciplinary action under company policy.",
                },
                {
                    "heading": "Privacy",
                    "body": "Payslips, national ID, bank details, and medical notes are confidential. Access is limited by role. Do not export or forward other people’s personal data outside approved channels.",
                },
            ],
        },
        "security_policy": {
            "title": "Security policy",
            "sections": [
                {
                    "heading": "Accounts and passwords",
                    "body": "Keep your temporary password private and change it at first sign-in. Use a strong unique password. Sign out on shared computers. Super Admin and HR accounts must never be shared.",
                },
                {
                    "heading": "Sessions",
                    "body": "The app uses a secure session cookie with inactivity timeout. If you leave your desk, lock the screen or sign out.",
                },
                {
                    "heading": "Data protection",
                    "body": "Operational data is stored in the company Supabase project. Service keys stay on the server only. The browser never receives the service-role key.",
                },
                {
                    "heading": "Reporting issues",
                    "body": f"Report suspected account misuse, phishing, or data leaks to IT at {contacts['it_email'] or 'the IT contact in Settings'} and inform HR when people data may be affected.",
                },
            ],
        },
    }
