from flask import Blueprint

from app.services.notifications import (
    get_preferences,
    list_notifications,
    mark_all_notifications_read,
    mark_notification_read,
    save_preferences,
)
from app.utils.decorators import login_required
from app.utils.requests import request_payload
from app.utils.responses import json_ok

bp = Blueprint("notifications", __name__)


@bp.get("")
@login_required
def collection():
    return json_ok(list_notifications())


@bp.post("/<notification_id>/read")
@login_required
def read(notification_id):
    return json_ok(mark_notification_read(notification_id))


@bp.post("/read-all")
@login_required
def read_all():
    return json_ok(mark_all_notifications_read())


@bp.get("/preferences")
@login_required
def preferences():
    return json_ok(get_preferences())


@bp.put("/preferences")
@login_required
def update_preferences():
    data, _photo = request_payload()
    return json_ok(save_preferences(data))
