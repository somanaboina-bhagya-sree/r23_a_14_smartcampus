import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]


def _load_env():
    f = BASE_DIR / ".env"
    if f.exists():
        for line in f.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


_load_env()


class Settings:
    DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'smartcampus_dev.db'}")
    JWT_SECRET = os.getenv("JWT_SECRET", "dev-only-insecure-secret")
    JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "720"))
    UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "uploads")))
    MODEL_DIR = Path(os.getenv("MODEL_DIR", str(BASE_DIR / "models_store")))
    DOCS_DIR = BASE_DIR / "campus_docs"
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    YOLO_WEIGHTS = os.getenv("YOLO_WEIGHTS", "")
    YOLO_MIN_CONF = float(os.getenv("YOLO_MIN_CONF", "0.35"))
    IOT_DEVICE_KEY = os.getenv("IOT_DEVICE_KEY", "change-me-device-key")
    ALLOW_OPEN_ADMIN_SIGNUP = os.getenv("ALLOW_OPEN_ADMIN_SIGNUP", "false").lower() == "true"
    CONFIDENCE_REVIEW_THRESHOLD = 0.55
    COMPLAINT_RETENTION_DAYS = int(os.getenv("COMPLAINT_RETENTION_DAYS", "30"))  # auto-delete complaints older than this
    CAMPUS_LAT = float(os.getenv("CAMPUS_LAT", "15.430368"))   # PACE Institute of Technology and Sciences, Vallur, Ongole
    CAMPUS_LNG = float(os.getenv("CAMPUS_LNG", "80.043264"))


settings = Settings()
