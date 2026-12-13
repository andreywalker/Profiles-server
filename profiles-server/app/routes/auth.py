from flask import Blueprint, g, jsonify
from sqlalchemy import func, select
from werkzeug.exceptions import BadRequest, Conflict, Unauthorized
from werkzeug.security import check_password_hash, generate_password_hash

from .. import db
from ..auth_utils import create_token, require_auth
from ..models import Record, User
from ..sync_service import iso
from ..validation import EMAIL_RE, json_body, text

auth_bp = Blueprint("auth", __name__)

MIN_PASSWORD = 8


def user_json(user):
    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "created_at": iso(user.created_at),
    }


@auth_bp.post("/register")
def register():
    data = json_body()
    email = text(data, "email", max_len=254).lower()
    name = text(data, "display_name", max_len=100)
    password = data.get("password")
    if not EMAIL_RE.match(email):
        raise BadRequest("Invalid email")
    if not isinstance(password, str) or len(password) < MIN_PASSWORD:
        raise BadRequest(f"Password must be at least {MIN_PASSWORD} characters")
    if db.session.scalar(select(User).where(User.email == email)):
        raise Conflict("An account with this email already exists")

    user = User(email=email, display_name=name, password_hash=generate_password_hash(password))
    db.session.add(user)
    db.session.flush()                       # get user.id
    token = create_token(user)
    db.session.commit()
    return jsonify({"token": token, "user": user_json(user)}), 201


@auth_bp.post("/login")
def login():
    data = json_body()
    email = text(data, "email", max_len=254).lower()
    password = data.get("password")
    user = db.session.scalar(select(User).where(User.email == email))
    # same message for "no such user" and "wrong password"
    if user is None or not isinstance(password, str) or not check_password_hash(user.password_hash, password):
        raise Unauthorized("Wrong email or password")
    token = create_token(user)
    db.session.commit()
    return jsonify({"token": token, "user": user_json(user)}), 200


@auth_bp.post("/logout")
@require_auth
def logout():
    db.session.delete(g.token)               # this session only
    db.session.commit()
    return jsonify({"message": "Logged out"}), 200


@auth_bp.get("/me")
@require_auth
def me():
    """Profile + backup summary for the Account screen."""
    counts = dict(
        db.session.execute(
            select(Record.kind, func.count()).where(Record.user_id == g.user.id).group_by(Record.kind)
        ).all()
    )
    db.session.commit()                      # saves token.last_used_at
    return jsonify({
        "user": user_json(g.user),
        "backup": {
            "revision": g.user.revision,
            "updated_at": iso(g.user.updated_at),
            "persons": counts.get("person", 0),
            "groups": counts.get("group", 0),
            "fields": counts.get("field", 0),
        },
    }), 200
