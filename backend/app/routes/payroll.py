from flask import Blueprint, request

from app.constants import ADMIN_ROLES, ROLE_SUPER_ADMIN
from app.services.payroll import (
    accountant_review,
    create_adjustment,
    create_allowance_type,
    create_payroll,
    create_payroll_batch,
    decide_adjustment,
    delete_payroll,
    export_payroll_csv,
    export_period_register_csv,
    get_payroll,
    create_line_of_business,
    delete_line_of_business,
    legal_rates,
    list_allowance_types,
    list_lines_of_business,
    list_payroll,
    list_my_payslips,
    open_payslip,
    payment_board,
    period_finance_report,
    set_payment_status,
    pilot_status,
    refuse_bank_transfer,
    update_line_of_business,
    update_pilot_controls,
    payroll_catalog,
    preview_payroll,
    transition_payroll,
    update_allowance_type,
    update_payroll,
)
from app.services.reconciliation import (
    cancel_import,
    commit_import,
    compare_import,
    export_run,
    list_discrepancies,
    preview_import,
    review_discrepancy,
    summary,
    template_workbook,
)
from app.utils.decorators import login_required, roles_required
from app.utils.requests import request_payload
from app.utils.responses import json_ok

bp = Blueprint("payroll", __name__)
admin_required = roles_required(*ADMIN_ROLES)
super_required = roles_required(ROLE_SUPER_ADMIN)


@bp.get("/export")
@admin_required
def export_payroll():
    return export_payroll_csv(request.args)


@bp.get("")
@admin_required
def collection():
    return json_ok(list_payroll(request.args))


@bp.get("/lines-of-business")
@admin_required
def lines_of_business():
    return json_ok(list_lines_of_business())


@bp.get("/my-payslips")
@login_required
def my_payslips():
    return json_ok(list_my_payslips())


@bp.get("/payment-board")
@admin_required
def payment_board_view():
    return json_ok(payment_board())


@bp.post("/<payroll_id>/payment-status")
@admin_required
def payment_status(payroll_id):
    data, _photo = request_payload()
    return json_ok(set_payment_status(payroll_id, data or {}))


@bp.post("/payslip")
@login_required
def payslip_lookup():
    data, _photo = request_payload()
    return json_ok(open_payslip(data))


@bp.post("/<payroll_id>/email")
@login_required
def email_payslip_route(payroll_id):
    from app.services.mailings import email_payslip

    return json_ok(email_payslip(payroll_id))


@bp.post("/lines-of-business")
@super_required
def add_line_of_business():
    data, _photo = request_payload()
    return json_ok(create_line_of_business(data), 201)


@bp.put("/lines-of-business/<lob_id>")
@super_required
def edit_line_of_business(lob_id):
    data, _photo = request_payload()
    return json_ok(update_line_of_business(lob_id, data))


@bp.delete("/lines-of-business/<lob_id>")
@super_required
def remove_line_of_business(lob_id):
    delete_line_of_business(lob_id)
    return json_ok({"deleted": True})


@bp.get("/catalog")
@admin_required
def catalog():
    return json_ok(payroll_catalog())


@bp.get("/pilot")
@admin_required
def pilot():
    return json_ok(pilot_status())


@bp.put("/pilot")
@super_required
def pilot_controls():
    data, _photo = request_payload()
    return json_ok(update_pilot_controls(data))


@bp.get("/legal-rates")
@admin_required
def rates():
    return json_ok(legal_rates())


@bp.get("/finance-reconciliation")
@admin_required
def finance_reconciliation():
    if str(request.args.get("export") or "").lower() in {"1", "true", "csv"}:
        return export_period_register_csv(request.args)
    return json_ok(period_finance_report(request.args))


@bp.post("/bank-transfer")
@admin_required
def bank_transfer_blocked():
    """Explicit bank-transfer entry point — refused until checklist + setting enable it."""
    data, _photo = request_payload()
    refuse_bank_transfer((data or {}).get("payroll_id"))
    return json_ok({"allowed": False})


@bp.post("/calculate")
@admin_required
def calculate():
    data, _photo = request_payload()
    return json_ok(preview_payroll(data))


@bp.get("/allowance-types")
@admin_required
def allowances():
    return json_ok(list_allowance_types())


@bp.post("/allowance-types")
@admin_required
def add_allowance():
    data, _photo = request_payload()
    return json_ok(create_allowance_type(data), 201)


@bp.put("/allowance-types/<allowance_id>")
@admin_required
def edit_allowance(allowance_id):
    data, _photo = request_payload()
    return json_ok(update_allowance_type(allowance_id, data))


@bp.post("/adjustments/<adjustment_id>/decision")
@admin_required
def adjustment_decision(adjustment_id):
    data, _photo = request_payload()
    return json_ok(decide_adjustment(adjustment_id, data))


@bp.get("/reconciliation/template")
@admin_required
def reconciliation_template():
    return template_workbook()


@bp.post("/reconciliation/preview")
@admin_required
def reconciliation_preview():
    return json_ok(preview_import(request.files.get("file"), request.form))


@bp.post("/reconciliation/imports")
@admin_required
def reconciliation_import():
    return json_ok(commit_import(request.files.get("file"), request.form), 201)


@bp.post("/reconciliation/imports/<int:import_id>/cancel")
@admin_required
def reconciliation_cancel(import_id):
    return json_ok(cancel_import(import_id))


@bp.post("/reconciliation/imports/<int:import_id>/compare")
@admin_required
def reconciliation_compare(import_id):
    return json_ok(compare_import(import_id), 201)


@bp.get("/reconciliation/runs/<int:run_id>")
@admin_required
def reconciliation_summary(run_id):
    return json_ok(summary(run_id))


@bp.get("/reconciliation/runs/<int:run_id>/export")
@admin_required
def reconciliation_export(run_id):
    return export_run(run_id)


@bp.get("/reconciliation/runs/<int:run_id>/discrepancies")
@admin_required
def reconciliation_items(run_id):
    return json_ok(list_discrepancies(run_id))


@bp.post("/reconciliation/discrepancies/<int:discrepancy_id>")
@admin_required
def reconciliation_review(discrepancy_id):
    data, _photo = request_payload()
    return json_ok(review_discrepancy(discrepancy_id, data))


@bp.get("/<payroll_id>")
@admin_required
def detail(payroll_id):
    return json_ok(get_payroll(payroll_id))


@bp.get("/<payroll_id>/accountant-review")
@admin_required
def review(payroll_id):
    return json_ok(accountant_review(payroll_id))


@bp.post("/<payroll_id>/transition")
@admin_required
def transition(payroll_id):
    data, _photo = request_payload()
    return json_ok(transition_payroll(payroll_id, data))


@bp.post("/<payroll_id>/adjustments")
@admin_required
def add_adjustment(payroll_id):
    data, _photo = request_payload()
    return json_ok(create_adjustment(payroll_id, data), 201)


@bp.post("")
@admin_required
def create():
    data, _photo = request_payload()
    return json_ok(create_payroll(data), 201)


@bp.post("/batch")
@admin_required
def create_batch():
    data, _photo = request_payload()
    return json_ok(create_payroll_batch(data), 201)


@bp.put("/<payroll_id>")
@admin_required
def update(payroll_id):
    data, _photo = request_payload()
    return json_ok(update_payroll(payroll_id, data))


@bp.delete("/<payroll_id>")
@admin_required
def remove(payroll_id):
    delete_payroll(payroll_id)
    return json_ok({"message": "Payroll record deleted."})
