"""Tables.

users      - accounts
tokens     - login sessions (only a hash of each token is stored)
blocks     - every change block a phone sent: the full history, applied in order
records    - the current data built from the blocks (groups, fields, persons)
"""
from datetime import datetime, timezone

from . import db

KINDS = ("group", "field", "person")


def utcnow():
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(254), unique=True, nullable=False)       # always lowercase
    display_name = db.Column(db.String(100), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    revision = db.Column(db.Integer, nullable=False, default=0)          # +1 per accepted block
    updated_at = db.Column(db.DateTime(timezone=True), nullable=True)    # time of the last accepted block


class Token(db.Model):
    __tablename__ = "tokens"

    token_hash = db.Column(db.String(64), primary_key=True)              # sha256 of the token
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    last_used_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)


class Block(db.Model):
    """One user action from one phone: all its changes, applied as a whole."""

    __tablename__ = "blocks"
    __table_args__ = (db.UniqueConstraint("user_id", "block_id"),)

    seq = db.Column(db.Integer, primary_key=True)                        # arrival order (tie-breaker)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    block_id = db.Column(db.String(36), nullable=False)                  # UUID made by the phone
    device_id = db.Column(db.String(64), nullable=False)
    last_change_at = db.Column(db.BigInteger, nullable=False)            # ms since 1970, phone clock
    received_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    ops = db.Column(db.JSON, nullable=False)


class Record(db.Model):
    """Current state of one group / field / person of one user."""

    __tablename__ = "records"

    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    kind = db.Column(db.String(10), primary_key=True)                    # group | field | person
    id = db.Column(db.String(36), primary_key=True)                      # UUID, same on every phone
    data = db.Column(db.JSON, nullable=False)
    block_seq = db.Column(db.Integer, nullable=False)                    # the block that wrote it last
