import os
from dotenv import load_dotenv

load_dotenv()

def _env(key, default=""):
    return os.getenv(key, default)

def _env_int(key, default=0):
    try:
        return int(os.getenv(key, str(default)))
    except (ValueError, TypeError):
        return default

MODE = _env("MODE", "prod").lower()
SEND_DELAY_MIN = _env_int("SEND_DELAY_MIN", 2)
SEND_DELAY_MAX = _env_int("SEND_DELAY_MAX", 6)
EMAIL_API_URL = "https://mail-resume.vercel.app"
