"""The FastAPI app. Run it with:

    uvicorn app.main:create_app --factory --reload
"""
import threading

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from . import config, db, site_search
from .routers import admin, auth, public, site


def create_app(database_url: str | None = None, schema: str | None = None) -> FastAPI:
    db.configure(database_url or config.DATABASE_URL, schema or config.DATABASE_SCHEMA)
    site.clear_cache()  # built files belong to the database they were built from
    db.init_db()

    app = FastAPI(title="Hum Watan API", version="0.1.0",
                  description="Pakistani-origin academics abroad, with the public source for each Pakistan link.")
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_credentials=False,
                       allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Authorization", "Content-Type"])

    @app.middleware("http")
    async def cache_headers(request: Request, call_next):
        response = await call_next(request)
        path = request.url.path
        if "cache-control" not in response.headers:
            public_read = (request.method == "GET" and response.status_code == 200
                           and not path.startswith(("/api/admin", "/api/auth")))
            response.headers["cache-control"] = (
                f"public, max-age={config.PUBLIC_CACHE_SECONDS}, stale-while-revalidate=600"
                if public_read else "no-store")
        return response

    app.include_router(public.router, prefix="/api", tags=["directory"])
    app.include_router(auth.router, prefix="/api")
    app.include_router(admin.router, prefix="/api")
    app.include_router(site.router, prefix="/api")

    if config.WARM_SEARCH:
        @app.on_event("startup")
        def warm_search() -> None:
            threading.Thread(target=_warm, daemon=True).start()
    return app


def _warm() -> None:
    db_ = db.SessionLocal()
    try:
        site_search.corpus(db_)
    except Exception:  # a failed warm-up only means the first search builds it instead
        pass
    finally:
        db_.close()
