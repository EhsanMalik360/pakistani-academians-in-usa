"""Slugs and sort keys, matching the ones the static site already uses so old links keep working."""
import re

from sqlalchemy import select
from sqlalchemy.orm import Session


def slugify(text: str, max_len: int = 60) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:max_len].rstrip("-")


def person_slug_base(name: str, institution: str) -> str:
    """Same as slug() in scripts/build_data.py."""
    return slugify(f"{name} {institution}") or "person"


def short_school(name: str) -> str:
    """Same as short() in scripts/build_widget.py: drop the trailing ", City" and "(campus not stated)"."""
    return re.sub(r"\s*\(campus not stated\)", "", re.sub(r",\s*[^,]+$", "", name))


def sort_name(name: str) -> str:
    """Surname first, as the directory has always been ordered."""
    parts = name.split()
    return f"{parts[-1].lower() if parts else ''} {name.lower()}"


def unique_slug(db: Session, column, base: str, ignore_id: int | None = None) -> str:
    """base, or base-2, base-3, ... whichever is free in the given slug column."""
    model = column.class_
    slug, i = base, 2
    while True:
        row = db.execute(select(model.id).where(column == slug)).scalar_one_or_none()
        if row is None or row == ignore_id:
            return slug
        slug, i = f"{base}-{i}", i + 1
