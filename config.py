
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# Project directories
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "output"
TEMP_DIR = BASE_DIR / "temp"
LOG_DIR = BASE_DIR / "logs"

for directory in (DATA_DIR, OUTPUT_DIR, TEMP_DIR, LOG_DIR):
    directory.mkdir(parents=True, exist_ok=True)

# API configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
YOUTUBE_CLIENT_SECRETS_FILE = os.getenv(
    "YOUTUBE_CLIENT_SECRETS_FILE",
    str(BASE_DIR / "client_secret.json")
)

# Video configuration
VIDEO_WIDTH = 1920
VIDEO_HEIGHT = 1080
VIDEO_FPS = 30
VIDEO_FORMAT = "mp4"

# Content configuration
DEFAULT_LANGUAGE = "hi"
DEFAULT_CATEGORY = "general"
DEFAULT_PRIVACY_STATUS = "public"

# Logging configuration
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

def validate_config():
    return {
        "base_dir_exists": BASE_DIR.exists(),
        "output_dir_exists": OUTPUT_DIR.exists(),
        "gemini_api_configured": bool(GEMINI_API_KEY),
    }
