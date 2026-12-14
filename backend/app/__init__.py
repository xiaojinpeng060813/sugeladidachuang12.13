import logging
from flask import Flask
from flask_migrate import Migrate

from .api import api
from .config import Config, ROOT
from .models import db
from .models import knowledge, learning, research
from .utils.errors import handle_error


def create_app(overrides=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config.update(overrides or {})
    logging.basicConfig(level=app.config["LOG_LEVEL"])
    (ROOT / "data").mkdir(exist_ok=True)
    db.init_app(app)
    Migrate(app, db, directory=str(ROOT / "backend" / "migrations"))
    from .api import library, chat, search, learning, research, assessments, extracts
    from .api.auth import init_admin

    app.cli.add_command(init_admin)
    app.config["MAX_CONTENT_LENGTH"] = 65536
    app.register_blueprint(api)
    app.register_error_handler(Exception, handle_error)
    return app
