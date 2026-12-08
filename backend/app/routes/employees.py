from flask import Blueprint, g, request

from app.constants import ADMIN_ROLES
from app.services.excel_import import import_employee_workbook
from app.services.employees import (
    assign_department,
    create_employee,
    delete_employee,
    employee_options,
    export_employees_csv,
    get_employee,
    list_employees,
    own_profile,
    update_employee,
    update_own_contact,
)
from app.services.errors import ServiceError
from app.utils.decorators import login_required, roles_required
from app.utils.requests import request_payload
from app.utils.responses import json_ok

bp = Blueprint("employees", __name__)
admin_required = roles_required(*ADMIN_ROLES)
directory_required = roles_required(*ADMIN_ROLES, "team_leader")
team_manager_required = roles_required(*ADMIN_ROLES, "team_leader")


@bp.get("/options")
@admin_required
def options():
    return json_ok(employee_options())


@bp.get("/export")
@directory_required
def export_employees():
    return export_employees_csv(request.args)


@bp.get("/me")
@login_required
def my_profile():
    return json_ok(own_profile())


@bp.put("/me")
@login_required
def update_my_profile():
    data, photo = request_payload()
    update_own_contact(g.current_user, data, photo)
    return json_ok(own_profile())


@bp.get("")
@directory_required
def collection():
    return json_ok(list_employees(request.args, include_sensitive=True))


@bp.post("/import")
@admin_required
def import_workbook():
    return json_ok(import_employee_workbook(request.files.get("file")))


@bp.post("")
@team_manager_required
def create():
    data, photo = request_payload()
    return json_ok(create_employee(data, photo), 201)


@bp.get("/<employee_id>")
@directory_required
def detail(employee_id):
    return json_ok(get_employee(employee_id, include_sensitive=True))


@bp.post("/<employee_id>/temporary-password")
@admin_required
def temporary_password(employee_id):
    from app.services.temp_passwords import generate_temporary_password

    data, _photo = request_payload()
    if not isinstance(data, dict) or not data.get("confirm"):
        raise ServiceError(
            "Confirm that you want to generate a temporary password.",
            422,
            {"confirm": "Confirmation is required."},
        )
    return json_ok(generate_temporary_password(employee_id))


@bp.put("/<employee_id>")
@team_manager_required
def update(employee_id):
    data, photo = request_payload()
    return json_ok(update_employee(employee_id, data, photo))


@bp.patch("/<employee_id>/department")
@admin_required
def assign(employee_id):
    data, _photo = request_payload()
    return json_ok(assign_department(employee_id, data.get("department_id")))


@bp.delete("/<employee_id>")
@admin_required
def remove(employee_id):
    delete_employee(employee_id)
    return json_ok({"message": "Employee deleted."})
