from flask import Flask
from flask_login import LoginManager, UserMixin
from app.config import Config
from pathlib import Path
import logging
from logging.handlers import RotatingFileHandler
import os


class User(UserMixin):
    def __init__(self, id, username, password):
        self.id = id
        self.username = username
        self.password = password


def _setup_logging(app: Flask):
    log_dir = Path(Config.BASE_DIR) / "data"
    log_dir.mkdir(exist_ok=True, parents=True)
    log_file = log_dir / "app.log"

    handler = RotatingFileHandler(log_file, maxBytes=1_000_000, backupCount=3)
    handler.setLevel(logging.INFO)
    formatter = logging.Formatter(
        "[%(asctime)s] %(levelname)s in %(module)s: %(message)s"
    )
    handler.setFormatter(formatter)

    app.logger.setLevel(logging.INFO)
    app.logger.addHandler(handler)


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Ensure uploads directory exists
    uploads_dir = Path(app.config.get("UPLOAD_FOLDER", "uploads"))
    uploads_dir.mkdir(parents=True, exist_ok=True)

    # Logging
    _setup_logging(app)

    # Initialize the login manager.
    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = "main.login"

    @login_manager.user_loader
    def load_user(user_id):
        # demo-only single admin user
        if user_id == "1":
            return User("1", "admin", "adminpass")
        return None

    # Initialize database
    from app.database import init_db
    init_db()

    # Register blueprints.
    from app.routes import main_blueprint
    app.register_blueprint(main_blueprint)

    from app.bi_routes import bi_blueprint
    app.register_blueprint(bi_blueprint, url_prefix="/bi")

    from app.admin_routes import admin_blueprint
    app.register_blueprint(admin_blueprint, url_prefix="/admin")

    return app
