from flask import Blueprint, request

from app.constants import ADMIN_ROLES, ROLE_SUPER_ADMIN
from app.services.team_leaders import (
    create_team_leader,
    delete_team_leader,
    list_team_leaders,
    org_chain,
    reassign_by_bp,
    review_records,
    update_org_chain,
    update_team_leader,
)
from app.utils.decorators import roles_required
from app.utils.requests import request_payload
from app.utils.responses import json_ok

bp = Blueprint("team_leaders", __name__)
admin_required = roles_required(*ADMIN_ROLES)
reader_required = roles_required(*ADMIN_ROLES, "team_leader")
super_required = roles_required(ROLE_SUPER_ADMIN)


@bp.get("")
@reader_required
def collection():
    return json_ok(list_team_leaders(request.args.get("source")))


@bp.get("/review")
@admin_required
def review():
    return json_ok(review_records())


@bp.post("/reassign")
@admin_required
def reassign():
    """Change an employee's team leader by BP ID and save the history in Supabase."""
    data, _photo = request_payload()
    return json_ok(reassign_by_bp(data))


@bp.get("/<leader_id>/org-chain")
@super_required
def chain(leader_id):
    """Super Admin: team roster and director→agent chain for one team leader."""
    return json_ok(org_chain(leader_id))


@bp.put("/<leader_id>/org-chain")
@super_required
def save_chain(leader_id):
    """Super Admin: add or update Director / Manager / Supervisor for this team."""
    data, _photo = request_payload()
    return json_ok(update_org_chain(leader_id, data))


@bp.post("")
@super_required
def create():
    data, photo = request_payload()
    return json_ok(create_team_leader(data, photo), 201)


@bp.put("/<leader_id>")
@super_required
def update(leader_id):
    data, photo = request_payload()
    return json_ok(update_team_leader(leader_id, data, photo))


@bp.delete("/<leader_id>")
@super_required
def remove(leader_id):
    delete_team_leader(leader_id)
    return json_ok({"message": "Team leader deleted."})
