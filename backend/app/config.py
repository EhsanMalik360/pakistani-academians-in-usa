"""Settings, read from environment variables (see .env.example)."""
import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent


def _list(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


# The SQLite file. Keep it on a persistent disk and back it up (see README).
DATABASE_PATH = Path(os.environ.get("HUMWATAN_DB", BACKEND_DIR / "data" / "humwatan.sqlite3"))

# Sites allowed to call the API from a browser, e.g. the Next.js frontend.
CORS_ORIGINS = _list(os.environ.get("HUMWATAN_CORS_ORIGINS", "http://localhost:3000"))

# How long an editor stays signed in.
SESSION_DAYS = int(os.environ.get("HUMWATAN_SESSION_DAYS", "14"))

# How long browsers and Cloudflare may cache public GET responses, in seconds.
PUBLIC_CACHE_SECONDS = int(os.environ.get("HUMWATAN_PUBLIC_CACHE_SECONDS", "60"))
