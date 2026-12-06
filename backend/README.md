# Humwatan API

FastAPI + SQLite backend for the directory. The Next.js frontend (to come) reads from it; editors use its
`/api/admin` endpoints to add, edit and review.

```
backend/
  app/
    main.py        the app (create_app)
    models.py      database tables
    schemas.py     request and response shapes, with validation
    services.py    create / update / delete people, with a change log
    search.py      full-text search (SQLite FTS5)
    filters.py     directory filters and facet counts
    security.py    passwords (scrypt), sign-in sessions, rate limits
    importer.py    one-time import of the static site's data files
    cli.py         import, create-user, reindex, backup
    routers/       public.py, auth.py, admin.py
  tests/           pytest, against a copy of the real data
```

## Run it locally

```
cd backend
python -m venv .venv
.venv\Scripts\activate            # Windows   (source .venv/bin/activate on Linux/macOS)
pip install -r requirements-dev.txt
python -m app.cli import-legacy   # loads ../data.js, publications.js, grants.js, supervision.js
python -m app.cli create-user --email you@example.org --role admin
uvicorn app.main:create_app --factory --reload --port 8010
```

Interactive API docs: http://127.0.0.1:8010/docs. Tests: `pytest -q`.

`import-legacy` refuses to run on a database that already has people, so it can't wipe edits by accident.
`--replace` forces it.

## Endpoints

Public (cached for 60 s by browsers and Cloudflare):

| | |
|---|---|
| `GET /api/people` | Search and filter: `q`, `country`, `region`, `field`, `role`, `status`, `link`, `tier`, `institution`, `pakistan`, `accepting`, `grants`, `publications`, `sort`, `page`, `per_page`. List filters repeat: `?country=US&country=GB` |
| `GET /api/people/facets` | How many people each filter option would show, given the other filters |
| `GET /api/people/{slug}` | Full profile. Old profile addresses answer with a 301 to the current one |
| `GET /api/institutions`, `/api/institutions/{slug}` | Universities abroad, largest first |
| `GET /api/pakistan-institutions`, `/{slug}` | Schools in Pakistan and their alumni abroad (the widget) |
| `GET /api/meta` | Totals, last update, region names, field list |
| `POST /api/submissions` | Suggest a new person or a correction. Goes to the review queue; nothing changes until an editor approves |

Editors (`Authorization: Bearer <token>` from `POST /api/auth/login`):

| | |
|---|---|
| `GET/POST /api/admin/people`, `GET/PATCH/DELETE /api/admin/people/{slug}` | Add, edit, hide (`"published": false`) or delete people |
| `PATCH /api/admin/institutions/{slug}` | Rename, or set the research tier (R1, R2, RCU, ...) |
| `GET /api/admin/submissions`, `POST .../{id}/approve`, `POST .../{id}/reject` | Review suggestions. Approve can take an edited version of the changes |
| `GET /api/admin/changes?person=slug` | Every change: who, when, before and after |
| `GET/POST /api/admin/users`, `PATCH /api/admin/users/{id}` | Editor accounts (admins only) |

## Notes on SQLite

- WAL mode: readers never wait for writers. Writes take the lock up front and wait up to 15 s for each
  other, so simultaneous edits queue instead of failing.
- On the server, run uvicorn with `--workers 2 --proxy-headers`. The sign-in and suggestion rate limits live in
  memory in each worker, so with two workers they are effectively twice as generous. That's fine at this scale.
- Back up with `python -m app.cli backup backups/humwatan-$(date +%F).sqlite3` (safe while the site runs) and copy the
  file off the server nightly.
- Moving to PostgreSQL later means changing the connection in `db.py`, dropping the FTS5 search for Postgres
  full-text search, and copying the data across.

## Privacy

The data files imported here hold no emails. Suggestion forms collect an optional contact email: it is visible
to editors only and is never returned by a public endpoint. The database file is git-ignored; never commit it.
