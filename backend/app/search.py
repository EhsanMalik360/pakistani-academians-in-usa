"""Full-text search over people, using SQLite's built-in FTS5."""
import re

from sqlalchemy import Column, Float, Integer, MetaData, Table, Text, select, text
from sqlalchemy.orm import Session

# Kept out of the main metadata: it is created with its own SQL below.
person_search = Table(
    "person_search", MetaData(),
    Column("rowid", Integer), Column("name", Text), Column("institution", Text), Column("department", Text),
    Column("research", Text), Column("field", Text), Column("pakistan", Text), Column("rank", Float),
)

# A match in the name counts most, then the university, then the rest.
WEIGHTS = "bm25(10.0, 4.0, 2.0, 2.0, 1.0, 3.0)"


def create_search_index(conn) -> None:
    exists = conn.exec_driver_sql(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'person_search'").first()
    if exists:
        return
    conn.exec_driver_sql(
        "CREATE VIRTUAL TABLE person_search USING fts5("
        "name, institution, department, research, field, pakistan, "
        "tokenize = 'unicode61 remove_diacritics 2')")
    conn.exec_driver_sql(f"INSERT INTO person_search(person_search, rank) VALUES ('rank', '{WEIGHTS}')")


def to_match_query(q: str) -> str | None:
    """Turn what someone typed into a safe FTS5 query: every word must match, as a prefix ("comp" finds "computer")."""
    words = re.findall(r"\w+", q.lower())[:12]
    return " ".join(f'"{w}"*' for w in words) or None


def matches(match_query: str):
    """Ids of people matching the query, with a relevance rank (lower is better)."""
    return (select(person_search.c.rowid, person_search.c.rank)
            .where(text("person_search MATCH :fts").bindparams(fts=match_query)))


def index_person(db: Session, person) -> None:
    db.execute(text("DELETE FROM person_search WHERE rowid = :id"), {"id": person.id})
    pakistan = " ".join([person.connection] + [l.institution.name for l in person.pakistan_links])
    db.execute(text(
        "INSERT INTO person_search(rowid, name, institution, department, research, field, pakistan) "
        "VALUES (:id, :name, :institution, :department, :research, :field, :pakistan)"),
        {"id": person.id, "name": person.name, "institution": person.institution.name,
         "department": person.department, "research": f"{person.research} {person.title}",
         "field": f"{person.field} {person.field_listed}", "pakistan": pakistan})


def unindex_person(db: Session, person_id: int) -> None:
    db.execute(text("DELETE FROM person_search WHERE rowid = :id"), {"id": person_id})


def rebuild(db: Session) -> int:
    from .models import Person
    db.execute(text("DELETE FROM person_search"))
    people = db.scalars(select(Person)).unique().all()
    for p in people:
        index_person(db, p)
    return len(people)
