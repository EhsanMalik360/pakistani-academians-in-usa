"""Command-line tasks. Run from the backend folder:

    python -m app.cli import-legacy            # load the static site's data files (once)
    python -m app.cli create-user --email you@example.org --role admin
    python -m app.cli reindex                  # rebuild the search index
    python -m app.cli import-research-links    # load research_links.json (Scholar, ResearchGate, Academia.edu)

The database is HUMWATAN_DATABASE_URL (from the environment or backend/.env). Supabase backs it up daily.
"""
import argparse
import getpass
import json
import os
import sys
from pathlib import Path

from sqlalchemy import select

from . import config, db, search
from .constants import USER_ROLES
from .importer import import_legacy, import_research_links
from .models import User
from .security import hash_password


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("import-legacy", help="Import data.js, publications.js, grants.js and supervision.js")
    p.add_argument("--source", type=Path, default=config.REPO_DIR, help="Folder with the generated .js files")
    p.add_argument("--replace", action="store_true", help="Wipe people already in the database first")

    p = sub.add_parser("create-user", help="Add an editor or admin account")
    p.add_argument("--email", required=True)
    p.add_argument("--name", default="")
    p.add_argument("--role", choices=USER_ROLES, default="editor")

    sub.add_parser("reindex", help="Rebuild the full-text search index")

    p = sub.add_parser("import-research-links", help="Replace research profiles with those in research_links.json")
    p.add_argument("--file", type=Path, default=config.REPO_DIR / "research_links.json")

    args = parser.parse_args(argv)
    db.configure(config.DATABASE_URL, config.DATABASE_SCHEMA)
    db.init_db()

    if args.command == "import-legacy":
        with db.write_session() as s:
            result = import_legacy(s, args.source, replace=args.replace)
            s.commit()
        print(json.dumps(result, indent=2))

    elif args.command == "create-user":
        # The password comes from HUMWATAN_PASSWORD (for scripts) or a prompt, never the command line.
        password = os.environ.get("HUMWATAN_PASSWORD") or getpass.getpass("Password (12+ characters): ")
        if len(password) < 12:
            sys.exit("The password must be at least 12 characters.")
        with db.write_session() as s:
            email = args.email.strip().lower()
            if s.scalar(select(User.id).where(User.email == email)):
                sys.exit("There is already an account with that email.")
            s.add(User(email=email, name=args.name, role=args.role, password_hash=hash_password(password)))
            s.commit()
        print(f"Created {args.role} account for {email}")

    elif args.command == "reindex":
        with db.write_session() as s:
            n = search.rebuild(s)
            s.commit()
        print(f"Indexed {n} people")

    elif args.command == "import-research-links":
        with db.write_session() as s:
            result = import_research_links(s, args.file)
            s.commit()
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
