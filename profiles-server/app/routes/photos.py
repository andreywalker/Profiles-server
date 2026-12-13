"""Compressed profile photos, named by the sha256 of their bytes."""
import hashlib
import os

from flask import Blueprint, current_app, g, jsonify, request, send_file
from werkzeug.exceptions import BadRequest, NotFound, RequestEntityTooLarge

from .. import db
from ..auth_utils import require_auth
from ..validation import HASH_RE, get, json_body

photos_bp = Blueprint("photos", __name__)


def _path(user_id, photo_hash):
    folder = os.path.join(current_app.config["PHOTO_DIR"], str(user_id))
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, f"{photo_hash}.jpg")


def _check_hash(photo_hash):
    if not HASH_RE.match(photo_hash):
        raise BadRequest("Photo id must be a sha256 hex string")


@photos_bp.post("/missing")
@require_auth
def missing():
    """Which of these photos does the server not have yet? Avoids re-uploading."""
    hashes = get(json_body(), "hashes", list)
    for h in hashes:
        if not isinstance(h, str):
            raise BadRequest("hashes must be strings")
        _check_hash(h)
    db.session.commit()
    return jsonify({"missing": [h for h in hashes if not os.path.exists(_path(g.user.id, h))]}), 200


@photos_bp.put("/<photo_hash>")
@require_auth
def upload(photo_hash):
    _check_hash(photo_hash)
    body = request.get_data(cache=False)
    if not body:
        raise BadRequest("Empty body")
    if len(body) > current_app.config["MAX_PHOTO_BYTES"]:
        raise RequestEntityTooLarge("Photo is too large")
    if not body.startswith(b"\xff\xd8"):
        raise BadRequest("Photo must be a JPEG")
    if hashlib.sha256(body).hexdigest() != photo_hash:
        raise BadRequest("Photo bytes don't match its id")

    path = _path(g.user.id, photo_hash)
    if not os.path.exists(path):
        tmp = path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(body)
        os.replace(tmp, path)                 # never leaves a half-written file
    db.session.commit()
    return jsonify({"id": photo_hash}), 201


@photos_bp.get("/<photo_hash>")
@require_auth
def download(photo_hash):
    _check_hash(photo_hash)
    path = _path(g.user.id, photo_hash)
    if not os.path.exists(path):
        raise NotFound("Photo not found")
    db.session.commit()
    response = send_file(path, mimetype="image/jpeg")
    response.headers["Cache-Control"] = "private, max-age=31536000, immutable"
    return response
