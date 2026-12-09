from flask import Blueprint

from app.services.help_content import help_payload
from app.utils.decorators import login_required
from app.utils.responses import json_ok

bp = Blueprint("help", __name__)


@bp.get("")
@login_required
def help_home():
    return json_ok(help_payload())
