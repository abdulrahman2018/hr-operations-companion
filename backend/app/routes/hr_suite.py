from flask import Blueprint

from app.services.hr_suite import create_record, delete_record, list_records, manager_service, self_service, update_record
from app.utils.decorators import login_required
from app.utils.requests import request_payload
from app.utils.responses import json_ok

bp = Blueprint("hr_suite", __name__)


@bp.get("/self")
@login_required
def own_workspace():
    return json_ok(self_service())


@bp.get("/manager")
@login_required
def manager_workspace():
    return json_ok(manager_service())


@bp.get("/<resource>")
@login_required
def collection(resource):
    return json_ok(list_records(resource))


@bp.post("/<resource>")
@login_required
def create(resource):
    data, _photo = request_payload()
    return json_ok(create_record(resource, data), 201)


@bp.put("/<resource>/<record_id>")
@login_required
def update(resource, record_id):
    """Update an HR-suite row. IDs are UUIDs under Supabase (not integers)."""
    data, _photo = request_payload()
    return json_ok(update_record(resource, record_id, data))


@bp.delete("/<resource>/<record_id>")
@login_required
def remove(resource, record_id):
    """Delete an HR-suite row. IDs are UUIDs under Supabase (not integers)."""
    delete_record(resource, record_id)
    return json_ok({"message": "Record deleted."})
