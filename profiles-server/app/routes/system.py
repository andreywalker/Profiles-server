from flask import Blueprint, jsonify
from sqlalchemy import text

from .. import db
from ..models import utcnow

system_bp = Blueprint("system", __name__)


@system_bp.get("/health")
def health():
    """No login needed: is the server (and its database) reachable?"""
    try:
        db.session.execute(text("SELECT 1"))
    except Exception:
        db.session.rollback()
        return jsonify({"status": "error", "error": "Database unavailable"}), 503
    return jsonify({"status": "ok", "time": utcnow().isoformat()}), 200
