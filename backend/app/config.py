"""Settings, read from environment variables (see .env.example). For local work, a .env file in backend/ or the
repository folder is read too; real environment variables win over it."""
import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent


def _load_env_file(path: Path) -> None:
    """KEY=VALUE lines, # comments. Enough for a local .env without another dependency."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        os.environ.setdefault(key.strip(), value)


_load_env_file(BACKEND_DIR / ".env")
_load_env_file(REPO_DIR / ".env")


def _list(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


# The Postgres database (Supabase): its connection string, e.g.
# postgresql://postgres.<project>:<password>@aws-1-us-west-2.pooler.supabase.com:5432/postgres
DATABASE_URL = os.environ.get("HUMWATAN_DATABASE_URL", "")

# The schema the tables live in. Not "public", so Supabase's automatic Data API never exposes them.
DATABASE_SCHEMA = os.environ.get("HUMWATAN_DB_SCHEMA", "humwatan")

# Sites allowed to call the API from a browser, e.g. the Next.js frontend.
CORS_ORIGINS = _list(os.environ.get("HUMWATAN_CORS_ORIGINS", "http://localhost:3000"))

# How long an editor stays signed in.
SESSION_DAYS = int(os.environ.get("HUMWATAN_SESSION_DAYS", "14"))

# How long browsers and Cloudflare may cache public GET responses, in seconds.
PUBLIC_CACHE_SECONDS = int(os.environ.get("HUMWATAN_PUBLIC_CACHE_SECONDS", "60"))

# How many proxies in front of the API add the visitor's address to X-Forwarded-For. 0: use the connection's
# own address (local work, or uvicorn's --proxy-headers). On Cloud Run: 1 (see deploy/README.md).
PROXY_HOPS = int(os.environ.get("HUMWATAN_PROXY_HOPS", "0"))

# Build the search index as soon as the server starts, so the first visitor's search doesn't wait for it.
# On for the live service (deploy/cloudbuild.yaml); off by default, so tests and local runs start at once.
WARM_SEARCH = os.environ.get("HUMWATAN_WARM_SEARCH", "") == "1"
