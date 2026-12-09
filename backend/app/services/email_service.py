"""Outbound email helper (SMTP) with Supabase outbox logging."""

from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage

from flask import g, session

from app.services.errors import ServiceError
from app.services.supabase_api import supabase_configured
from app.services.supabase_repo import insert_row, update_one
from app.utils.timeutil import local_now
from app.utils.validators import EMAIL_RE, UUID_RE


def smtp_configured():
    return bool(os.environ.get("SMTP_HOST") and os.environ.get("SMTP_FROM"))


def _auth_user_id():
    value = str(session.get("auth_user_id") or getattr(getattr(g, "current_user", None), "auth_user_id", "") or "").strip()
    return value if UUID_RE.match(value) else None


def _queue_row(kind, to_email, subject, body_text, body_html="", related_entity_type=None, related_entity_id=None, metadata=None):
    if not supabase_configured():
        return {
            "id": None,
            "status": "queued_local",
            "to_email": to_email,
            "subject": subject,
        }
    return insert_row(
        "email_outbox",
        {
            "kind": str(kind)[:60],
            "to_email": to_email,
            "subject": str(subject)[:200],
            "body_text": body_text or "",
            "body_html": body_html or "",
            "status": "pending",
            "related_entity_type": related_entity_type,
            "related_entity_id": None if related_entity_id is None else str(related_entity_id),
            "requested_by": _auth_user_id(),
            "metadata": metadata or {},
        },
    )


def _send_smtp(to_email, subject, body_text, body_html=""):
    host = os.environ.get("SMTP_HOST")
    port = int(os.environ.get("SMTP_PORT") or 587)
    username = os.environ.get("SMTP_USER") or ""
    password = os.environ.get("SMTP_PASSWORD") or ""
    sender = os.environ.get("SMTP_FROM")
    use_tls = str(os.environ.get("SMTP_TLS") or "1").strip().lower() not in ("0", "false", "no")
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = to_email
    message.set_content(body_text or "")
    if body_html:
        message.add_alternative(body_html, subtype="html")
    with smtplib.SMTP(host, port, timeout=30) as server:
        if use_tls:
            server.starttls()
        if username:
            server.login(username, password)
        server.send_message(message)


def send_email(kind, to_email, subject, body_text, body_html="", related_entity_type=None, related_entity_id=None, metadata=None):
    email = str(to_email or "").strip()
    if not EMAIL_RE.match(email):
        raise ServiceError("A valid recipient email is required.", 422, {"email": "Enter a valid email address."})
    row = _queue_row(kind, email, subject, body_text, body_html, related_entity_type, related_entity_id, metadata)
    row_id = row.get("id") if isinstance(row, dict) else None
    if not smtp_configured():
        return {
            "queued": True,
            "sent": False,
            "status": "pending",
            "id": row_id,
            "message": "Email was queued. Add SMTP_HOST and SMTP_FROM in the server .env to deliver mail.",
        }
    try:
        _send_smtp(email, subject, body_text, body_html)
        if row_id and supabase_configured():
            update_one(
                "email_outbox",
                {"id": row_id},
                {"status": "sent", "sent_at": local_now().isoformat(), "error_message": None},
            )
        return {"queued": True, "sent": True, "status": "sent", "id": row_id, "message": "Email sent."}
    except Exception as exc:
        if row_id and supabase_configured():
            update_one(
                "email_outbox",
                {"id": row_id},
                {"status": "failed", "error_message": str(exc)[:400]},
            )
        raise ServiceError("The email could not be sent. Check SMTP settings and try again.", 502) from exc
