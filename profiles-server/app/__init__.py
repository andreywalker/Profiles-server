import os

from flask import Flask, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.exceptions import HTTPException

from .config import Config

db = SQLAlchemy()


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)
    if not app.config["SQLALCHEMY_DATABASE_URI"]:
        db_path = os.path.join(app.instance_path, "profiles.db")
        app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_path}"
    app.config.setdefault("PHOTO_DIR", os.path.join(app.instance_path, "photos"))

    db.init_app(app)

    from .routes.auth import auth_bp
    from .routes.photos import photos_bp
    from .routes.sync import sync_bp
    from .routes.system import system_bp

    app.register_blueprint(system_bp, url_prefix="/api")
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(sync_bp, url_prefix="/api/sync")
    app.register_blueprint(photos_bp, url_prefix="/api/photos")

    # Every error is JSON: {"error": "..."}
    @app.errorhandler(HTTPException)
    def http_error(e):
        return jsonify({"error": e.description or e.name}), e.code

    @app.errorhandler(Exception)
    def unexpected_error(e):
        app.logger.exception("Unexpected error")
        db.session.rollback()
        return jsonify({"error": "Internal server error"}), 500

    with app.app_context():
        from . import models  # noqa: F401  (registers the tables)
        db.create_all()

    return app
