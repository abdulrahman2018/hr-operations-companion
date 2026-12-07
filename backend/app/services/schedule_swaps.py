"""Day / day-off swap requests: Agent → Team Leader → peer agent → both agree → schedule updates.

Admins and team leaders can also open an exchange form, choose agents by name or HRID,
pick day / selected days / full week, and apply with confirmation notifications.
"""

from __future__ import annotations

from flask import g, session

from app.constants import ADMIN_ROLES
from app.services.activity import log_activity
from app.services.errors import ServiceError
from app.services.remote_hr import own_employee_id, own_team_leader_id, using_remote
from app.services.remote_notifications import notify_user
from app.services.supabase_repo import assert_uuid, insert_row, require_remote_ops, select_one, select_rows, update_one
from app.services.supabase_api import supabase_request
from app.services.supabase_schedules import DISPLAY_DAYS, assert_twelve_hour_rest
from app.utils.timeutil import local_now
from app.utils.validators import UUID_RE

WEEKDAY_BY_NAME = {name: number for number, name, _title in DISPLAY_DAYS}
WEEKDAY_TITLE = {number: title for number, _name, title in DISPLAY_DAYS}
WEEKDAY_ORDER = [number for number, _name, _title in DISPLAY_DAYS]
OPEN_STATUSES = ("pending_tl", "awaiting_peer")
REQUEST_TYPES = ("swap_days", "swap_off", "swap_both")
SCOPES = ("single_day", "selected_days", "full_week")
TYPE_LABELS = {
    "swap_days": "working days",
    "swap_off": "off days",
    "swap_both": "days and off",
}


def _auth_user_id():
    return str(session.get("auth_user_id") or getattr(g.current_user, "auth_user_id", "") or "").strip() or None


def _employee_row(employee_id):
    row = select_one(
        "employees",
        select="id,full_name,employee_code,team_leader_id,status,email",
        filters={"id": assert_uuid(employee_id, "employee_id")},
    )
    if row is None:
        raise ServiceError("Employee not found.", 404)
    return row


def _auth_ids_for_employee(employee_id):
    accounts = select_rows(
        "login_accounts",
        select="auth_user_id",
        filters={"employee_id": employee_id},
        limit=5,
    )
    return [row["auth_user_id"] for row in accounts if row.get("auth_user_id")]


def _auth_ids_for_team_leader(team_leader_id):
    if not team_leader_id:
        return []
    accounts = select_rows(
        "login_accounts",
        select="auth_user_id",
        filters={"team_leader_id": team_leader_id},
        limit=10,
    )
    return [row["auth_user_id"] for row in accounts if row.get("auth_user_id")]


def _notify_ids(auth_ids, kind, title, body, dedupe_key, employee_id=None, entity_id=None):
    for auth_id in auth_ids:
        notify_user(
            auth_id,
            kind,
            title,
            body,
            dedupe_key,
            employee_id=employee_id,
            entity_type="schedule_swap",
            entity_id=entity_id,
        )


def _parse_weekday(value, field):
    if isinstance(value, int) or (isinstance(value, str) and value.isdigit()):
        number = int(value)
        if number in WEEKDAY_TITLE:
            return number
    key = str(value or "").strip().lower()
    if key in WEEKDAY_BY_NAME:
        return WEEKDAY_BY_NAME[key]
    raise ServiceError(f"Choose a valid weekday for {field}.", 422, {field: "Choose Saturday through Friday."})


def _parse_weekday_list(values, field):
    if values is None:
        return []
    if isinstance(values, str):
        values = [part.strip() for part in values.split(",") if part.strip()]
    if not isinstance(values, (list, tuple)):
        raise ServiceError(f"Choose which days to change for {field}.", 422, {field: "Choose one or more days."})
    parsed = []
    seen = set()
    for value in values:
        number = _parse_weekday(value, field)
        if number in seen:
            continue
        seen.add(number)
        parsed.append(number)
    return parsed


def _pairs_from_payload(payload):
    scope = str(payload.get("scope") or "single_day").strip().lower()
    if scope not in SCOPES:
        raise ServiceError("Choose one day, selected days, or the full week.", 422, {"scope": "Choose a valid scope."})

    if scope == "full_week":
        pairs = [{"requester_weekday": day, "target_weekday": day} for day in WEEKDAY_ORDER]
        return scope, pairs

    if scope == "selected_days":
        selected = _parse_weekday_list(payload.get("selected_weekdays") or payload.get("weekdays"), "selected_weekdays")
        if not selected:
            raise ServiceError("Select at least one day to exchange.", 422, {"selected_weekdays": "Select one or more days."})
        pairs = [{"requester_weekday": day, "target_weekday": day} for day in selected]
        return scope, pairs

    requester_days = _parse_weekday_list(payload.get("requester_weekdays"), "requester_weekdays")
    target_days = _parse_weekday_list(payload.get("target_weekdays"), "target_weekdays")
    if requester_days or target_days:
        if len(requester_days) != len(target_days) or not requester_days:
            raise ServiceError("Match each of your days with one of their days.", 422)
        pairs = [
            {"requester_weekday": left, "target_weekday": right}
            for left, right in zip(requester_days, target_days)
        ]
        return scope, pairs

    requester_weekday = _parse_weekday(payload.get("requester_weekday"), "requester_weekday")
    target_weekday = _parse_weekday(payload.get("target_weekday"), "target_weekday")
    return scope, [{"requester_weekday": requester_weekday, "target_weekday": target_weekday}]


def _pairs_from_swap(swap):
    raw = swap.get("day_pairs") or []
    if isinstance(raw, str):
        import json

        try:
            raw = json.loads(raw)
        except Exception:
            raw = []
    pairs = []
    if isinstance(raw, list):
        for item in raw:
            if not isinstance(item, dict):
                continue
            try:
                pairs.append(
                    {
                        "requester_weekday": int(item["requester_weekday"]),
                        "target_weekday": int(item["target_weekday"]),
                    }
                )
            except (KeyError, TypeError, ValueError):
                continue
    if pairs:
        return pairs
    return [
        {
            "requester_weekday": int(swap["requester_weekday"]),
            "target_weekday": int(swap["target_weekday"]),
        }
    ]


def _days_summary(pairs):
    labels = []
    for pair in pairs:
        left = WEEKDAY_TITLE.get(int(pair["requester_weekday"]), "?")
        right = WEEKDAY_TITLE.get(int(pair["target_weekday"]), "?")
        labels.append(left if left == right else f"{left} ↔ {right}")
    return ", ".join(labels)


def _day_snapshot(employee_id, weekday):
    _status, rows = supabase_request(
        "GET",
        f"/rest/v1/weekly_schedules?select=id,employee_id,weekday,is_rest_day,start_time,end_time"
        f"&employee_id=eq.{employee_id}&weekday=eq.{weekday}",
    )
    if not rows:
        raise ServiceError("One of these days is missing from the weekly schedule.", 422)
    return rows[0]


def _validate_pairs(requester_id, target_id, request_type, pairs):
    if not pairs:
        raise ServiceError("Choose which days will be changed.", 422)
    seen_req = set()
    seen_tgt = set()
    for pair in pairs:
        rw = int(pair["requester_weekday"])
        tw = int(pair["target_weekday"])
        if rw in seen_req or tw in seen_tgt:
            raise ServiceError("Each selected day can only be exchanged once.", 422)
        seen_req.add(rw)
        seen_tgt.add(tw)
        requester_day = _day_snapshot(requester_id, rw)
        target_day = _day_snapshot(target_id, tw)
        if request_type == "swap_off":
            if not requester_day.get("is_rest_day") and not target_day.get("is_rest_day"):
                raise ServiceError(
                    f"Off-day exchange needs an off day on {WEEKDAY_TITLE[rw]} or {WEEKDAY_TITLE[tw]}.",
                    422,
                )
        if request_type == "swap_days":
            if requester_day.get("is_rest_day") and target_day.get("is_rest_day"):
                raise ServiceError(
                    f"Working-day exchange cannot use two off days ({WEEKDAY_TITLE[rw]} / {WEEKDAY_TITLE[tw]}).",
                    422,
                )


def _row_dict(row, requester=None, target=None):
    requester = requester or {}
    target = target or {}
    pairs = _pairs_from_swap(row)
    return {
        "id": row.get("id"),
        "requester_employee_id": row.get("requester_employee_id"),
        "requester_name": requester.get("full_name"),
        "requester_hrid": requester.get("employee_code"),
        "requester_email": requester.get("email"),
        "target_employee_id": row.get("target_employee_id"),
        "target_name": target.get("full_name"),
        "target_hrid": target.get("employee_code"),
        "target_email": target.get("email"),
        "team_leader_id": row.get("team_leader_id"),
        "request_type": row.get("request_type"),
        "scope": row.get("scope") or "single_day",
        "day_pairs": pairs,
        "days_summary": _days_summary(pairs),
        "requester_weekday": row.get("requester_weekday"),
        "requester_day": WEEKDAY_TITLE.get(row.get("requester_weekday")),
        "target_weekday": row.get("target_weekday"),
        "target_day": WEEKDAY_TITLE.get(row.get("target_weekday")),
        "message": row.get("message") or "",
        "status": row.get("status"),
        "requester_agreed": bool(row.get("requester_agreed")),
        "peer_agreed": bool(row.get("peer_agreed")),
        "tl_forwarded_at": row.get("tl_forwarded_at"),
        "peer_decided_at": row.get("peer_decided_at"),
        "applied_at": row.get("applied_at"),
        "confirm_notified_at": row.get("confirm_notified_at"),
        "review_note": row.get("review_note"),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def _enrich(rows):
    if not rows:
        return []
    ids = {row["requester_employee_id"] for row in rows} | {row["target_employee_id"] for row in rows}
    people = {}
    for employee_id in ids:
        person = select_one(
            "employees",
            select="id,full_name,employee_code,email",
            filters={"id": employee_id},
        )
        if person:
            people[employee_id] = person
    return [_row_dict(row, people.get(row["requester_employee_id"]), people.get(row["target_employee_id"])) for row in rows]


def _visible_query_filters(user):
    if user.role in ADMIN_ROLES:
        return None
    if user.role == "team_leader":
        leader_id = own_team_leader_id()
        if not leader_id:
            return {"id": "00000000-0000-0000-0000-000000000000"}
        return {"team_leader_id": leader_id}
    employee_id = own_employee_id()
    if not employee_id:
        return {"id": "00000000-0000-0000-0000-000000000000"}
    return {"_or_employee": employee_id}


def list_swap_requests(status=None):
    require_remote_ops("Schedule swaps")
    user = g.current_user
    filters = _visible_query_filters(user)
    extra = []
    query_filters = {}
    if status:
        query_filters["status"] = status
    if filters and "_or_employee" in filters:
        employee_id = filters["_or_employee"]
        extra.append(f"or=(requester_employee_id.eq.{employee_id},target_employee_id.eq.{employee_id})")
    elif filters:
        query_filters.update(filters)
    rows = select_rows(
        "schedule_swap_requests",
        select="*",
        filters=query_filters or None,
        order="created_at.desc",
        limit=100,
        extra=extra or None,
    )
    return {"items": _enrich(rows)}


def _send_confirmation(requester, target, swap, *, applied):
    summary = _days_summary(_pairs_from_swap(swap))
    kind = TYPE_LABELS.get(swap.get("request_type"), "schedule")
    actor = "An administrator or team leader" if applied else "Your team"
    action = "confirmed and applied" if applied else "requested"
    body = (
        f"{actor} {action} a {kind} exchange between "
        f"{requester.get('full_name')} ({requester.get('employee_code')}) and "
        f"{target.get('full_name')} ({target.get('employee_code')}) for {summary}. "
        f"Confirmation also noted for {requester.get('email') or 'no email'} / "
        f"{target.get('email') or 'no email'}."
    )
    targets = _auth_ids_for_employee(requester["id"]) + _auth_ids_for_employee(target["id"])
    _notify_ids(
        targets,
        "schedule_swap",
        "Schedule exchange confirmation" if applied else "Schedule exchange request",
        body[:500],
        f"swap-confirm-{swap['id']}-{'applied' if applied else 'request'}",
        employee_id=requester["id"],
        entity_id=swap["id"],
    )
    return local_now().isoformat()


def create_swap_request(payload):
    require_remote_ops("Schedule swaps")
    if not using_remote():
        raise ServiceError("Schedule swaps require Supabase.", 503)
    user = g.current_user
    if user.role not in (*ADMIN_ROLES, "team_leader", "employee"):
        raise ServiceError("You cannot request a schedule swap.", 403)

    is_editor = user.role in (*ADMIN_ROLES, "team_leader")
    if user.role == "employee":
        requester_id = own_employee_id()
    else:
        requester_id = str(payload.get("requester_employee_id") or "").strip()
    if not requester_id or not UUID_RE.match(str(requester_id)):
        raise ServiceError(
            "Choose the first agent (name or HRID).",
            422,
            {"requester_employee_id": "Choose the first agent."},
        )

    target_id = assert_uuid(payload.get("target_employee_id"), "target_employee_id")
    if str(target_id) == str(requester_id):
        raise ServiceError("Choose two different agents.", 422, {"target_employee_id": "Choose another agent."})

    requester = _employee_row(requester_id)
    target = _employee_row(target_id)
    if user.role == "team_leader":
        leader_id = str(own_team_leader_id() or "")
        if str(requester.get("team_leader_id") or "") != leader_id or str(target.get("team_leader_id") or "") != leader_id:
            raise ServiceError("You can only manage swaps inside your own team.", 403)
    if user.role == "employee" and str(requester.get("team_leader_id") or "") != str(target.get("team_leader_id") or ""):
        raise ServiceError("You can only swap with someone on your team.", 422, {"target_employee_id": "Choose a teammate."})

    request_type = str(payload.get("request_type") or "swap_days").strip()
    if request_type not in REQUEST_TYPES:
        raise ServiceError("Choose days only, off only, or both.", 422, {"request_type": "Choose a valid type."})

    scope, pairs = _pairs_from_payload(payload or {})
    _validate_pairs(requester_id, target_id, request_type, pairs)

    message = str(payload.get("message") or "").strip()
    if len(message) < 3:
        if is_editor:
            message = "Schedule exchange confirmed by administrator or team leader."
        else:
            raise ServiceError("Add a short message for your team leader.", 422, {"message": "Write a short message."})

    open_rows = select_rows(
        "schedule_swap_requests",
        select="id",
        filters={"requester_employee_id": requester_id, "status": "pending_tl"},
        limit=20,
    )
    open_rows += select_rows(
        "schedule_swap_requests",
        select="id",
        filters={"requester_employee_id": requester_id, "status": "awaiting_peer"},
        limit=20,
    )
    if len(open_rows) >= 5:
        raise ServiceError("This agent already has several open swap requests. Wait for those to finish.", 422)

    apply_immediately = bool(payload.get("apply_immediately")) and is_editor
    first = pairs[0]
    now = local_now().isoformat()
    # Agents need TL/admin approval. Editors either apply now or send straight to the peer.
    initial_status = "pending_tl"
    if apply_immediately:
        initial_status = "completed"
    elif is_editor:
        initial_status = "awaiting_peer"

    insert_payload = {
        "requester_employee_id": requester_id,
        "target_employee_id": target_id,
        "team_leader_id": requester.get("team_leader_id"),
        "request_type": request_type,
        "scope": scope,
        "day_pairs": pairs,
        "requester_weekday": first["requester_weekday"],
        "target_weekday": first["target_weekday"],
        "message": message[:500],
        "status": initial_status,
        "requester_agreed": True,
        "peer_agreed": False,
        "created_by_auth_user_id": _auth_user_id(),
        "updated_by_auth_user_id": _auth_user_id(),
    }

    if apply_immediately:
        insert_payload.update(
            {
                "peer_agreed": True,
                "tl_forwarded_at": now,
                "peer_decided_at": now,
                "applied_at": now,
            }
        )
    elif is_editor:
        insert_payload["tl_forwarded_at"] = now

    try:
        row = insert_row("schedule_swap_requests", insert_payload)
    except ServiceError:
        # Older databases may not have scope / day_pairs yet.
        legacy = dict(insert_payload)
        legacy.pop("scope", None)
        legacy.pop("day_pairs", None)
        legacy.pop("confirm_notified_at", None)
        row = insert_row("schedule_swap_requests", legacy)
        row = {**row, "scope": scope, "day_pairs": pairs}

    if apply_immediately:
        try:
            _apply_swap(row)
        except Exception:
            update_one(
                "schedule_swap_requests",
                {"id": row["id"]},
                {
                    "status": "rejected",
                    "review_note": "Exchange could not be applied. Schedules were left unchanged.",
                    "updated_by_auth_user_id": _auth_user_id(),
                    "updated_at": local_now().isoformat(),
                },
            )
            raise
        confirmed_at = _send_confirmation(requester, target, row, applied=True)
        row = update_one(
            "schedule_swap_requests",
            {"id": row["id"]},
            {
                "confirm_notified_at": confirmed_at,
                "review_note": message[:500],
                "updated_by_auth_user_id": _auth_user_id(),
                "updated_at": local_now().isoformat(),
            },
        )
        log_activity(
            "update",
            "schedule_swap",
            entity_id=row["id"],
            details=f"Admin/TL applied schedule exchange for {_days_summary(pairs)}.",
        )
    elif is_editor:
        summary = _days_summary(pairs)
        body = (
            f"An administrator or team leader proposed exchanging {summary} between "
            f"{requester.get('full_name')} and you. Please agree or decline."
        )
        _notify_ids(
            _auth_ids_for_employee(target_id),
            "schedule_swap",
            "Schedule swap needs your agreement",
            body[:500],
            f"swap-awaiting-peer-{row['id']}",
            employee_id=target_id,
            entity_id=row["id"],
        )
        confirmed_at = _send_confirmation(requester, target, row, applied=False)
        row = update_one(
            "schedule_swap_requests",
            {"id": row["id"]},
            {
                "confirm_notified_at": confirmed_at,
                "updated_by_auth_user_id": _auth_user_id(),
                "updated_at": local_now().isoformat(),
            },
        )
        log_activity(
            "create",
            "schedule_swap",
            entity_id=row["id"],
            details=f"Admin/TL proposed schedule exchange for {summary}.",
        )
    else:
        kind_label = TYPE_LABELS.get(request_type, "schedule")
        body = (
            f"{requester.get('full_name')} wants to exchange {kind_label} "
            f"({_days_summary(pairs)}) with {target.get('full_name')}. {message}"
        )
        _notify_ids(
            _auth_ids_for_team_leader(requester.get("team_leader_id")),
            "schedule_swap",
            "Schedule swap waiting for approval",
            body[:500],
            f"swap-pending-tl-{row['id']}",
            employee_id=requester_id,
            entity_id=row["id"],
        )
        log_activity("create", "schedule_swap", entity_id=row["id"], details=body[:240])

    from app.extensions import db

    db.session.commit()
    return _enrich([row])[0]


def forward_swap_request(swap_id, payload=None):
    require_remote_ops("Schedule swaps")
    user = g.current_user
    if user.role not in (*ADMIN_ROLES, "team_leader"):
        raise ServiceError("Only a team leader or admin can send this to the other agent.", 403)
    swap = select_one("schedule_swap_requests", select="*", filters={"id": assert_uuid(swap_id)})
    if swap is None:
        raise ServiceError("Swap request not found.", 404)
    if swap.get("status") != "pending_tl":
        raise ServiceError("This request is not waiting for a team leader.", 422)
    if user.role == "team_leader" and str(swap.get("team_leader_id") or "") != str(own_team_leader_id() or ""):
        raise ServiceError("You can only forward swaps for your own team.", 403)

    note = str((payload or {}).get("review_note") or "").strip()
    updated = update_one(
        "schedule_swap_requests",
        {"id": swap["id"]},
        {
            "status": "awaiting_peer",
            "tl_forwarded_at": local_now().isoformat(),
            "review_note": note[:500] if note else swap.get("review_note"),
            "updated_by_auth_user_id": _auth_user_id(),
            "updated_at": local_now().isoformat(),
        },
    )
    requester = _employee_row(swap["requester_employee_id"])
    target = _employee_row(swap["target_employee_id"])
    summary = _days_summary(_pairs_from_swap(swap))
    body = (
        f"{requester.get('full_name')} asked to exchange {summary} with you. "
        f"Your team leader or admin sent this for your agreement."
    )
    _notify_ids(
        _auth_ids_for_employee(swap["target_employee_id"]),
        "schedule_swap",
        "Schedule swap needs your agreement",
        body[:500],
        f"swap-awaiting-peer-{swap['id']}",
        employee_id=swap["target_employee_id"],
        entity_id=swap["id"],
    )
    _send_confirmation(requester, target, updated, applied=False)
    log_activity("update", "schedule_swap", entity_id=swap["id"], details="Team leader forwarded a schedule swap.")
    from app.extensions import db

    db.session.commit()
    return _enrich([updated])[0]


def peer_decide(swap_id, payload):
    require_remote_ops("Schedule swaps")
    decision = str((payload or {}).get("decision") or "").strip().lower()
    if decision not in ("accepted", "rejected"):
        raise ServiceError("Choose accepted or rejected.", 422, {"decision": "Choose accepted or rejected."})
    swap = select_one("schedule_swap_requests", select="*", filters={"id": assert_uuid(swap_id)})
    if swap is None:
        raise ServiceError("Swap request not found.", 404)
    if swap.get("status") != "awaiting_peer":
        raise ServiceError("This request is not waiting for the other agent.", 422)

    user = g.current_user
    own_id = str(own_employee_id() or "")
    is_target = own_id and own_id == str(swap.get("target_employee_id"))
    if user.role in ADMIN_ROLES:
        pass
    elif is_target:
        pass
    else:
        raise ServiceError("Only the other agent can agree to this swap.", 403)

    note = str((payload or {}).get("review_note") or "").strip()
    if decision == "rejected":
        updated = update_one(
            "schedule_swap_requests",
            {"id": swap["id"]},
            {
                "status": "rejected",
                "peer_agreed": False,
                "peer_decided_at": local_now().isoformat(),
                "review_note": note[:500] if note else "Rejected by the other agent.",
                "updated_by_auth_user_id": _auth_user_id(),
                "updated_at": local_now().isoformat(),
            },
        )
        _notify_ids(
            _auth_ids_for_employee(swap["requester_employee_id"]) + _auth_ids_for_team_leader(swap.get("team_leader_id")),
            "schedule_swap",
            "Schedule swap rejected",
            "The other agent did not agree to the schedule swap.",
            f"swap-rejected-{swap['id']}",
            employee_id=swap["requester_employee_id"],
            entity_id=swap["id"],
        )
        from app.extensions import db

        db.session.commit()
        return _enrich([updated])[0]

    _apply_swap(swap)
    requester = _employee_row(swap["requester_employee_id"])
    target = _employee_row(swap["target_employee_id"])
    confirmed_at = _send_confirmation(requester, target, swap, applied=True)
    updated = update_one(
        "schedule_swap_requests",
        {"id": swap["id"]},
        {
            "status": "completed",
            "peer_agreed": True,
            "peer_decided_at": local_now().isoformat(),
            "applied_at": local_now().isoformat(),
            "confirm_notified_at": confirmed_at,
            "review_note": note[:500] if note else swap.get("review_note"),
            "updated_by_auth_user_id": _auth_user_id(),
            "updated_at": local_now().isoformat(),
        },
    )
    log_activity("update", "schedule_swap", entity_id=swap["id"], details="Schedule swap applied after both agents agreed.")
    from app.extensions import db

    db.session.commit()
    return _enrich([updated])[0]


def reject_or_cancel(swap_id, payload=None, *, as_cancel=False):
    require_remote_ops("Schedule swaps")
    swap = select_one("schedule_swap_requests", select="*", filters={"id": assert_uuid(swap_id)})
    if swap is None:
        raise ServiceError("Swap request not found.", 404)
    if swap.get("status") not in OPEN_STATUSES:
        raise ServiceError("This swap request is already closed.", 422)

    user = g.current_user
    own_id = str(own_employee_id() or "")
    note = str((payload or {}).get("review_note") or "").strip()
    if as_cancel:
        if user.role == "employee" and own_id != str(swap.get("requester_employee_id")):
            raise ServiceError("Only the requester can cancel this swap.", 403)
        status = "cancelled"
        title = "Schedule swap cancelled"
        body = "The schedule swap request was cancelled."
    else:
        if user.role not in (*ADMIN_ROLES, "team_leader"):
            raise ServiceError("Only a team leader or admin can reject this swap.", 403)
        if user.role == "team_leader" and str(swap.get("team_leader_id") or "") != str(own_team_leader_id() or ""):
            raise ServiceError("You can only reject swaps for your own team.", 403)
        status = "rejected"
        title = "Schedule swap rejected"
        body = note or "Your team leader rejected the schedule swap."

    updated = update_one(
        "schedule_swap_requests",
        {"id": swap["id"]},
        {
            "status": status,
            "review_note": note[:500] if note else body,
            "updated_by_auth_user_id": _auth_user_id(),
            "updated_at": local_now().isoformat(),
        },
    )
    targets = _auth_ids_for_employee(swap["requester_employee_id"])
    if not as_cancel:
        targets += _auth_ids_for_employee(swap["target_employee_id"])
    _notify_ids(targets, "schedule_swap", title, body[:500], f"swap-{status}-{swap['id']}", employee_id=swap["requester_employee_id"], entity_id=swap["id"])
    from app.extensions import db

    db.session.commit()
    return _enrich([updated])[0]


def _week_days_for_employee(employee_id):
    _status, rows = supabase_request(
        "GET",
        f"/rest/v1/weekly_schedules?select=id,employee_id,weekday,is_rest_day,start_time,end_time&employee_id=eq.{employee_id}",
    )
    if not rows or len(rows) != 7:
        raise ServiceError("A weekly schedule needs all seven days before a swap can be applied.", 422)
    return rows


def _cell_payload(day):
    return {
        "id": day["id"],
        "weekday": int(day["weekday"]),
        "is_rest_day": bool(day.get("is_rest_day")),
        "start_time": "" if day.get("is_rest_day") else str(day.get("start_time") or "")[:5],
        "end_time": "" if day.get("is_rest_day") else str(day.get("end_time") or "")[:5],
    }


def _apply_swap(swap):
    requester_id = swap["requester_employee_id"]
    target_id = swap["target_employee_id"]
    pairs = _pairs_from_swap(swap)

    requester_week = _week_days_for_employee(requester_id)
    target_week = _week_days_for_employee(target_id)
    req_by_wd = {int(day["weekday"]): day for day in requester_week}
    tgt_by_wd = {int(day["weekday"]): day for day in target_week}

    req_source = {}
    tgt_source = {}
    for pair in pairs:
        rw = int(pair["requester_weekday"])
        tw = int(pair["target_weekday"])
        if rw not in req_by_wd or tw not in tgt_by_wd:
            raise ServiceError("One of the selected days is missing from the weekly schedule.", 422)
        req_source[rw] = tgt_by_wd[tw]
        tgt_source[tw] = req_by_wd[rw]

    def build_week(week, replacements):
        out = []
        for day in week:
            weekday = int(day["weekday"])
            source = replacements.get(weekday)
            if source is None:
                out.append(_cell_payload(day))
            else:
                cell = _cell_payload(source)
                cell["id"] = day["id"]
                cell["weekday"] = weekday
                out.append(cell)
        return out

    new_requester = build_week(requester_week, req_source)
    new_target = build_week(target_week, tgt_source)
    assert_twelve_hour_rest(new_requester)
    assert_twelve_hour_rest(new_target)

    def _patch_day(day):
        supabase_request(
            "PATCH",
            f"/rest/v1/weekly_schedules?id=eq.{day['id']}",
            {
                "is_rest_day": day["is_rest_day"],
                "start_time": None if day["is_rest_day"] else day["start_time"] + ":00",
                "end_time": None if day["is_rest_day"] else day["end_time"] + ":00",
            },
            {"Prefer": "return=minimal"},
        )

    changed = [day for day in new_requester if int(day["weekday"]) in req_source]
    changed += [day for day in new_target if int(day["weekday"]) in tgt_source]
    for day in changed:
        _patch_day(day)
