import os
from io import BytesIO

from flask import Blueprint, current_app, g, send_file, send_from_directory
from werkzeug.utils import secure_filename

from app.constants import ADMIN_ROLES
from app.models import Employee
from app.utils.decorators import login_required
from app.utils.responses import json_error

bp = Blueprint("uploads", __name__)


@bp.get("/photos/<path:filename>")
@login_required
def photo(filename):
    if ".." in filename.split("/") or filename.startswith("/"):
        return json_error("File not found.", 404)
    if "/" in filename:
        from app.services.remote_hr import get_private_photo, can_view_private_photo
        if not can_view_private_photo(filename):
            return json_error("You do not have permission to view this photo.", 403)
        try:
            content, content_type = get_private_photo(filename)
        except Exception:
            return json_error("File not found.", 404)
        response = send_file(BytesIO(content), mimetype=content_type, max_age=0)
        response.headers["Cache-Control"] = "private, no-store"
        return response
    if secure_filename(filename) != filename:
        return json_error("File not found.", 404)
    employee = Employee.query.filter_by(photo_path=filename).first()
    if employee is None:
        return json_error("File not found.", 404)
    if g.current_user.role not in ADMIN_ROLES and g.current_user.employee_id != employee.id:
        return json_error("You do not have permission to view this file.", 403)
    folder = current_app.config["UPLOAD_FOLDER"]
    if not os.path.isfile(os.path.join(folder, filename)):
        return json_error("File not found.", 404)
    response = send_from_directory(folder, filename)
    response.headers["Cache-Control"] = "private, no-store"
    return response
