"""Applying change blocks.

A block = all changes of one user action on one phone, e.g.
    {"op": "upsert", "kind": "person", "id": "<uuid>", "data": {...full person...}}
    {"op": "delete", "kind": "group",  "id": "<uuid>"}

Blocks are applied whole, ordered by the time of their last change
(then by arrival). If a block arrives that is older than one already applied,
the user's data is rebuilt by replaying every block in the right order.
"""
from datetime import timezone

from sqlalchemy import delete, func, select
from werkzeug.exceptions import BadRequest

from . import db
from .models import KINDS, Block, Record, utcnow
from .validation import UUID_RE, get


def iso(dt):
    """ISO time with a UTC offset (SQLite drops the time zone when reading back)."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def parse_block(raw, index):
    where = f"blocks[{index}]"
    block_id = get(raw, "id", str, where)
    if not UUID_RE.match(block_id):
        raise BadRequest(f"{where}: 'id' must be a UUID")
    device_id = get(raw, "device_id", str, where)[:64]
    last_change_at = get(raw, "last_change_at", int, where)
    ops = get(raw, "ops", list, where)
    if not ops:
        raise BadRequest(f"{where}: 'ops' must not be empty")

    clean = []
    for j, op in enumerate(ops):
        w = f"{where}.ops[{j}]"
        kind = get(op, "kind", str, w)
        if kind not in KINDS:
            raise BadRequest(f"{w}: unknown kind '{kind}'")
        rec_id = get(op, "id", str, w)
        if not UUID_RE.match(rec_id):
            raise BadRequest(f"{w}: 'id' must be a UUID")
        action = get(op, "op", str, w)
        if action == "upsert":
            clean.append({"op": "upsert", "kind": kind, "id": rec_id, "data": get(op, "data", dict, w)})
        elif action == "delete":
            clean.append({"op": "delete", "kind": kind, "id": rec_id})
        else:
            raise BadRequest(f"{w}: 'op' must be 'upsert' or 'delete'")

    return {"block_id": block_id, "device_id": device_id, "last_change_at": last_change_at, "ops": clean}


def _apply(user_id, block):
    for op in block.ops:
        key = (user_id, op["kind"], op["id"])
        record = db.session.get(Record, key)
        if op["op"] == "delete":
            if record is not None:
                db.session.delete(record)
        elif record is None:
            db.session.add(Record(user_id=user_id, kind=op["kind"], id=op["id"],
                                  data=op["data"], block_seq=block.seq))
        else:
            record.data = op["data"]          # full record: the whole object is replaced
            record.block_seq = block.seq
        db.session.flush()


def _ordered_blocks(user_id):
    return db.session.scalars(
        select(Block).where(Block.user_id == user_id).order_by(Block.last_change_at, Block.seq)
    ).all()


def rebuild(user_id):
    """Throw away the current state and replay every block in order."""
    db.session.execute(delete(Record).where(Record.user_id == user_id))
    db.session.flush()
    for block in _ordered_blocks(user_id):
        _apply(user_id, block)


def push_blocks(user, raw_blocks):
    """Store new blocks and update the current data. Returns how many were new."""
    parsed = [parse_block(b, i) for i, b in enumerate(raw_blocks)]

    # sending the same block twice is safe: already stored ones are skipped
    ids = [p["block_id"] for p in parsed]
    known = set(db.session.scalars(
        select(Block.block_id).where(Block.user_id == user.id, Block.block_id.in_(ids))
    ))
    new, seen = [], set()
    for p in parsed:
        if p["block_id"] not in known and p["block_id"] not in seen:
            seen.add(p["block_id"])
            new.append(p)
    if not new:
        return 0

    latest = db.session.scalar(select(func.max(Block.last_change_at)).where(Block.user_id == user.id))

    stored = []
    for p in new:
        block = Block(user_id=user.id, **p)
        db.session.add(block)
        stored.append(block)
    db.session.flush()                        # assigns seq

    if latest is not None and any(b.last_change_at < latest for b in stored):
        rebuild(user.id)                       # an older block arrived late
    else:
        for block in sorted(stored, key=lambda b: (b.last_change_at, b.seq)):
            _apply(user.id, block)

    user.revision += len(stored)
    user.updated_at = utcnow()
    return len(stored)


def snapshot(user):
    records = db.session.scalars(
        select(Record).where(Record.user_id == user.id).order_by(Record.kind, Record.id)
    ).all()
    result = {"groups": [], "fields": [], "persons": []}
    for r in records:
        result[r.kind + "s"].append({**r.data, "id": r.id})
    return result
