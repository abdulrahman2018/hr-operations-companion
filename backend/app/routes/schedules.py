from flask import Blueprint, g, request

from app.constants import ADMIN_ROLES, ROLE_SUPER_ADMIN
from app.services.errors import ServiceError
from app.services.schedule_marketplace import (
    approve_marketplace_match,
    cancel_marketplace_request,
    expire_due_requests,
    get_marketplace_request,
    list_marketplace_requests,
    publish_marketplace_request,
    refresh_marketplace_matches,
    reject_marketplace_match,
)
from app.services.schedule_swaps import (
    create_swap_request,
    forward_swap_request,
    list_swap_requests,
    peer_decide,
    reject_or_cancel,
)
from app.services.schedules import get_schedule, save_schedule, visible_employee_id, week_summary
from app.services.supabase_schedules import (
    add_roster_member,
    export_supabase_schedules,
    import_supabase_schedules,
    list_roster_candidates,
    list_supabase_schedules,
    remove_roster_member,
    schedule_for_hrid,
    update_supabase_schedule,
)
from app.utils.decorators import login_required, roles_required
from app.utils.requests import request_payload
from app.utils.responses import json_ok

bp = Blueprint("schedules", __name__)
admin_required = roles_required(*ADMIN_ROLES)
editor_required = roles_required(*ADMIN_ROLES, "team_leader")
roster_required = roles_required(ROLE_SUPER_ADMIN, "team_leader")


@bp.get("/supabase/me")
@login_required
def supabase_mine():
    employee = g.current_user.employee
    if employee is None:
        raise ServiceError("No weekly schedule is saved for this employee yet.", 404)
    return json_ok(schedule_for_hrid(employee.employee_code))


@bp.post("/email-weekly")
@login_required
def email_weekly():
    from app.services.mailings import email_weekly_schedule

    data, _photo = request_payload()
    employee_id = (data or {}).get("employee_id")
    return json_ok(email_weekly_schedule(employee_id))


@bp.get("/supabase")
@login_required
def supabase_roster():
    return json_ok(list_supabase_schedules())


@bp.get("/supabase/export")
@login_required
def supabase_export():
    return export_supabase_schedules()


@bp.post("/supabase/import")
@editor_required
def supabase_import():
    upload = request.files.get("file") or request.files.get("workbook")
    return json_ok(import_supabase_schedules(upload))


@bp.get("/supabase/candidates")
@roster_required
def supabase_candidates():
    return json_ok(list_roster_candidates(request.args.get("search") or ""))


@bp.post("/supabase/members")
@roster_required
def supabase_add_member():
    data, _photo = request_payload()
    return json_ok(add_roster_member(data or {}), 201)


@bp.delete("/supabase/members/<employee_id>")
@roster_required
def supabase_remove_member(employee_id):
    return json_ok(remove_roster_member(employee_id))


@bp.put("/supabase/<employee_id>")
@editor_required
def supabase_update(employee_id):
    data, _photo = request_payload()
    return json_ok(update_supabase_schedule(employee_id, data))


@bp.get("/swaps")
@login_required
def swaps_list():
    status = (request.args.get("status") or "").strip() or None
    return json_ok(list_swap_requests(status))


@bp.post("/swaps")
@login_required
def swaps_create():
    data, _photo = request_payload()
    return json_ok(create_swap_request(data or {}), 201)


@bp.post("/swaps/<swap_id>/forward")
@editor_required
def swaps_forward(swap_id):
    data, _photo = request_payload()
    return json_ok(forward_swap_request(swap_id, data or {}))


@bp.post("/swaps/<swap_id>/peer-decide")
@login_required
def swaps_peer_decide(swap_id):
    data, _photo = request_payload()
    return json_ok(peer_decide(swap_id, data or {}))


@bp.post("/swaps/<swap_id>/reject")
@editor_required
def swaps_reject(swap_id):
    data, _photo = request_payload()
    return json_ok(reject_or_cancel(swap_id, data or {}, as_cancel=False))


@bp.post("/swaps/<swap_id>/cancel")
@login_required
def swaps_cancel(swap_id):
    data, _photo = request_payload()
    return json_ok(reject_or_cancel(swap_id, data or {}, as_cancel=True))


@bp.get("/marketplace")
@login_required
def marketplace_list():
    scope = (request.args.get("scope") or "active").strip() or "active"
    return json_ok(list_marketplace_requests(scope))


@bp.post("/marketplace")
@login_required
def marketplace_publish():
    data, _photo = request_payload()
    return json_ok(publish_marketplace_request(data or {}), 201)


@bp.get("/marketplace/<request_id>")
@login_required
def marketplace_detail(request_id):
    return json_ok(get_marketplace_request(request_id))


@bp.post("/marketplace/<request_id>/refresh")
@login_required
def marketplace_refresh(request_id):
    return json_ok(refresh_marketplace_matches(request_id))


@bp.post("/marketplace/<request_id>/cancel")
@login_required
def marketplace_cancel(request_id):
    data, _photo = request_payload()
    return json_ok(cancel_marketplace_request(request_id, data or {}))


@bp.post("/marketplace/matches/<match_id>/approve")
@editor_required
def marketplace_approve(match_id):
    data, _photo = request_payload()
    return json_ok(approve_marketplace_match(match_id, data or {}))


@bp.post("/marketplace/matches/<match_id>/reject")
@editor_required
def marketplace_reject(match_id):
    data, _photo = request_payload()
    return json_ok(reject_marketplace_match(match_id, data or {}))


@bp.post("/marketplace/expire-due")
@editor_required
def marketplace_expire_due():
    return json_ok({"expired": expire_due_requests(notify=True)})


@bp.get("/summary")
@login_required
def summary():
    return json_ok(week_summary(request.args))


@bp.get("/<int:employee_id>")
@login_required
def detail(employee_id):
    # Admins may open any schedule; team leaders and employees are scoped in visible_employee_id.
    if g.current_user.role not in ADMIN_ROLES:
        visible_employee_id(employee_id)
    return json_ok(get_schedule(employee_id))


@bp.put("/<int:employee_id>")
@admin_required
def update(employee_id):
    data, _photo = request_payload()
    return json_ok(save_schedule(employee_id, data))
