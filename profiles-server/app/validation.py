import re

from flask import request
from werkzeug.exceptions import BadRequest

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
UUID_RE = re.compile(r"^[0-9a-fA-F-]{32,36}$")
HASH_RE = re.compile(r"^[0-9a-f]{64}$")


def json_body():
    """The request's JSON object, or 400."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise BadRequest("Body must be a JSON object")
    return data


def get(obj, key, kind, where="body", required=True):
    """obj[key] checked for type. bool is not accepted where int is expected."""
    if not isinstance(obj, dict):
        raise BadRequest(f"{where} must be an object")
    if key not in obj or obj[key] is None:
        if required:
            raise BadRequest(f"{where}: '{key}' is required")
        return None
    value = obj[key]
    if not isinstance(value, kind) or (kind is int and isinstance(value, bool)):
        raise BadRequest(f"{where}: '{key}' has a wrong type")
    return value


def text(obj, key, where="body", max_len=200, required=True):
    value = get(obj, key, str, where, required)
    if value is None:
        return None
    value = value.strip()
    if required and not value:
        raise BadRequest(f"{where}: '{key}' must not be empty")
    if len(value) > max_len:
        raise BadRequest(f"{where}: '{key}' is too long (max {max_len})")
    return value
