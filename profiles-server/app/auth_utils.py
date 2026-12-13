import hashlib
import secrets
from functools import wraps

from flask import g, request
from werkzeug.exceptions import Unauthorized

from . import db
from .models import Token, User, utcnow


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def create_token(user):
    """New login session. The plain token goes to the phone, only its hash is stored."""
    token = secrets.token_urlsafe(32)
    db.session.add(Token(token_hash=hash_token(token), user_id=user.id))
    return token


def require_auth(view):
    """Allows the request only with 'Authorization: Bearer <token>'. Sets g.user and g.token."""

    @wraps(view)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            raise Unauthorized("Missing token")
        token = db.session.get(Token, hash_token(header[len("Bearer "):].strip()))
        if token is None:
            raise Unauthorized("Invalid or expired session")
        user = db.session.get(User, token.user_id)
        if user is None:
            raise Unauthorized("Invalid or expired session")
        token.last_used_at = utcnow()
        g.user, g.token = user, token
        return view(*args, **kwargs)

    return wrapper
