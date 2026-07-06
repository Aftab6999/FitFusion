import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
INSTANCE_DIR.mkdir(exist_ok=True)

class Config:
    # Use env var if provided, otherwise a safe default
    SECRET_KEY = os.environ.get("SECRET_KEY", "fitfusion-dev-secret-change-me")
    # SQLite DB inside instance folder
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{INSTANCE_DIR / 'fitfusion.sqlite'}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # other config
    BCRYPT_LOG_ROUNDS = int(os.environ.get("BCRYPT_LOG_ROUNDS", 12))
