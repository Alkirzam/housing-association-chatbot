import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))

    SECRET_KEY = os.getenv("FLASK_SECRET_KEY") or os.getenv("SECRET_KEY", "dev-key")
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
    DB_NAME = os.getenv("DB_NAME", os.path.join(BASE_DIR, "housing_association.db"))

    EMAIL_CONFIG = {
        "SMTP_SERVER": os.getenv("SMTP_SERVER", "smtp.gmail.com"),
        "SMTP_PORT": int(os.getenv("SMTP_PORT", 587)),
        "SENDER_EMAIL": os.getenv("SENDER_EMAIL", ""),
        "APP_PASSWORD": os.getenv("APP_PASSWORD", ""),
    }
