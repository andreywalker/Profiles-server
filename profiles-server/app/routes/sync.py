from flask import Blueprint, current_app, g, jsonify, request
from werkzeug.exceptions import BadRequest

from .. import db
from ..auth_utils import require_auth
from ..sync_service import iso, push_blocks, snapshot
from ..validation import get, json_body

sync_bp = Blueprint("sync", __name__)


def status_json(user):
    return {"revision": user.revision, "updated_at": iso(user.updated_at)}


@sync_bp.get("/status")
@require_auth
def status():
    """Cheap check: has the server data changed since the phone's last pull?"""
    db.session.commit()
    return jsonify(status_json(g.user)), 200


@sync_bp.post("/push")
@require_auth
def push():
    blocks = get(json_body(), "blocks", list)
    if len(blocks) > current_app.config["MAX_BLOCKS_PER_PUSH"]:
        raise BadRequest("Too many blocks in one request")
    accepted = push_blocks(g.user, blocks)
    db.session.commit()
    return jsonify({**status_json(g.user), "accepted": accepted}), 200


@sync_bp.get("/pull")
@require_auth
def pull():
    """The whole current data. ?since=<revision>: nothing is sent if it hasn't changed."""
    since = request.args.get("since", type=int)
    db.session.commit()
    if since is not None and since == g.user.revision:
        return jsonify({**status_json(g.user), "changed": False}), 200
    return jsonify({**status_json(g.user), "changed": True, **snapshot(g.user)}), 200
