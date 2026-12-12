"""Full-text search over people, using Postgres's built-in text search.

Words are split and accents removed here, in Python, the same way for what is stored and what is searched:
runs of letters and digits, so "O'Brien" is "o brien" and "Müller" is "muller". Every word typed must match the
start of a word ("comp" finds "computer"). A match in the name counts most, then the university and the
Pakistan links, then department and research, then the field.
"""
import re
import unicodedata

from sqlalchemy import bindparam, func, literal_column, select, text
from sqlalchemy.orm import Session, selectinload

from .models import Person, PersonSearch

_WORD = re.compile(r"[^\W_]+")


def words(value: str) -> list[str]:
    folded = unicodedata.normalize("NFKD", value.lower())
    return _WORD.findall("".join(ch for ch in folded if not unicodedata.combining(ch)))


def _plain(*values: str) -> str:
    return " ".join(w for v in values for w in words(v or ""))


def to_match_query(q: str) -> str | None:
    """Turn what someone typed into a safe tsquery: every word must match, as a prefix. Words are only letters
    and digits, so nothing typed can change the query's meaning."""
    found = words(q)[:12]
    return " & ".join(f"{w}:*" for w in found) or None


def matches(match_query: str):
    """Ids of people matching the query (person_id), with a relevance score (rank, higher is better)."""
    query = func.to_tsquery(literal_column("'simple'::regconfig"), bindparam("fts", match_query))
    return (select(PersonSearch.person_id.label("person_id"),
                   func.ts_rank(PersonSearch.doc, query, 1).label("rank"))
            .where(PersonSearch.doc.op("@@")(query)))


_UPSERT = text("""
    INSERT INTO person_search (person_id, doc) VALUES (:id,
        setweight(to_tsvector('simple', :name), 'A') ||
        setweight(to_tsvector('simple', :institution), 'B') ||
        setweight(to_tsvector('simple', :pakistan), 'B') ||
        setweight(to_tsvector('simple', :body), 'C') ||
        setweight(to_tsvector('simple', :field), 'D'))
    ON CONFLICT (person_id) DO UPDATE SET doc = EXCLUDED.doc""")


def _row(person: Person) -> dict:
    if person.details_hidden:  # found only by what still shows: name, university and field
        return {"id": person.id, "name": _plain(person.name), "institution": _plain(person.institution.name),
                "pakistan": "", "body": "", "field": _plain(person.field)}
    return {"id": person.id, "name": _plain(person.name), "institution": _plain(person.institution.name),
            "pakistan": _plain(person.connection, *(l.institution.name for l in person.pakistan_links)),
            "body": _plain(person.department, person.research, person.title),
            "field": _plain(person.field, person.field_listed)}


def index_person(db: Session, person) -> None:
    db.execute(_UPSERT, _row(person))


def unindex_person(db: Session, person_id: int) -> None:
    db.execute(text("DELETE FROM person_search WHERE person_id = :id"), {"id": person_id})


def rebuild(db: Session) -> int:
    db.execute(text("DELETE FROM person_search"))
    people = db.scalars(select(Person).options(selectinload(Person.pakistan_links))).unique().all()
    if people:
        db.execute(_UPSERT, [_row(p) for p in people])  # one batch, not a round trip per person
    return len(people)
