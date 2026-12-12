# Hum Watan API

FastAPI + Postgres (Supabase) backend for the directory. The Next.js site reads from it; editors use its
`/api/admin` endpoints to add, edit and review. Deploying: [deploy/README.md](../deploy/README.md).

```
backend/
  app/
    main.py        the app (create_app)
    models.py      database tables
    schemas.py     request and response shapes, with validation
    services.py    create / update / delete people, with a change log
    search.py      full-text search (Postgres text search)
    filters.py     directory filters and facet counts
    security.py    passwords (scrypt), sign-in sessions, rate limits
    importer.py    one-time import of the static site's data files
    cli.py         import, create-user, reindex
    routers/       public.py, auth.py, admin.py
  tests/           pytest, against a copy of the real data in a Postgres schema of its own
```

## Run it locally

You need a Postgres database: make a free Supabase project for development (not the live one) and copy its
**Session pooler** connection string (Connect → Session pooler, port 5432).

```
cd backend
python -m venv .venv
.venv\Scriptsctivate            # Windows   (source .venv/bin/activate on Linux/macOS)
pip install -r requirements-dev.txt
copy .env.example .env            # then put the connection string in HUMWATAN_DATABASE_URL
python -m app.cli import-legacy   # loads ../data.js, publications.js, grants.js, supervision.js
python -m app.cli create-user --email you@example.org --role admin
uvicorn app.main:create_app --factory --reload --port 8010
```

Interactive API docs: http://127.0.0.1:8010/docs. Tests: `pytest -q`. They import the directory once into a
schema named `hwtest_seed_...`, give each test a copy in a schema of its own, and drop them all at the end; the
`humwatan` schema is never touched. Set `HUMWATAN_TEST_DATABASE_URL` to test against a different database.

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

## Notes on the database

- Tables live in the `humwatan` schema (`HUMWATAN_DB_SCHEMA`), not `public`, so Supabase's automatic Data API
  never serves them. Row-level security is on for every table, with no rules: Supabase's `anon` and
  `authenticated` roles can read nothing. The API connects as the tables' owner.
- Use Supabase's session pooler or the direct connection. The transaction pooler (port 6543) loses the schema
  setting between statements, so the API refuses it.
- Writes take a lock for their transaction (`pg_advisory_xact_lock`), so simultaneous edits queue instead of
  failing, as before. Reads never wait.
- Search: each person's words are stored in `person_search` as a weighted `tsvector` (name, then university and
  Pakistan links, then department and research, then field), with accents removed. Every word typed must match
  the start of a word.
- Sorting by surname is byte by byte (`COLLATE "C"`), so the site lists people in exactly the order it always has.
- The sign-in and suggestion rate limits are stored in `rate_hits`, so every copy of the API counts the same
  attempts.

## Privacy

The data files imported here hold no emails. Suggestion forms collect an optional contact email: it is visible
to editors only and is never returned by a public endpoint. The database file is git-ignored; never commit it.
