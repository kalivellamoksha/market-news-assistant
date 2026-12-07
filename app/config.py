import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

APP_NAME = "Market News Assistant"
APP_VERSION = "0.1.0"

DATABASE_PATH = Path(
    os.getenv(
        "DATABASE_PATH",
        str(BASE_DIR / "market_news.db")
    )
)

FEED_URL = os.getenv(
    "FEED_URL",
    "http://localhost:9000"
)

FEED_API_KEY = os.getenv("FEED_API_KEY", "demo-key")

REQUEST_TIMEOUT = 5.0
MAX_RETRIES = 6
RETRY_BASE_DELAY = 1.0
MAX_RETRY_DELAY = 15.0

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")