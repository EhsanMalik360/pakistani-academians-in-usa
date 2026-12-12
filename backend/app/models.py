"""Database tables."""
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Institution(Base):
    """A university or hospital abroad where people work."""
    __tablename__ = "institutions"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    name: Mapped[str] = mapped_column(String(255, collation="C"), unique=True)  # lists sort byte by byte, as always
    country: Mapped[str] = mapped_column(String(2), index=True)
    region: Mapped[str] = mapped_column(String(10), default="", index=True)  # US state or e.g. GB-ENG
    tier: Mapped[str | None] = mapped_column(String(10), index=True)          # R1, R2, RCU, ...

    people: Mapped[list["Person"]] = relationship(back_populates="institution")


class PakistanInstitution(Base):
    """A school or employer in Pakistan that people studied or worked at."""
    __tablename__ = "pakistan_institutions"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(255, collation="C"), unique=True)
    short_name: Mapped[str] = mapped_column(String(255))


class PersonPakistanLink(Base):
    """Person studied (or worked) at a Pakistani institution."""
    __tablename__ = "person_pakistan_institutions"
    __table_args__ = (UniqueConstraint("person_id", "institution_id", "relation"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("people.id", ondelete="CASCADE"), index=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey("pakistan_institutions.id"), index=True)
    relation: Mapped[str] = mapped_column(String(10))  # studied | worked
    position: Mapped[int] = mapped_column(Integer, default=0)

    institution: Mapped[PakistanInstitution] = relationship(lazy="joined")


class Person(Base):
    __tablename__ = "people"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    name: Mapped[str] = mapped_column(String(255))
    # Surname first. Sorted byte by byte ("C"), as the static site always was, whatever the server's language.
    sort_name: Mapped[str] = mapped_column(String(255, collation="C"), index=True)
    title: Mapped[str] = mapped_column(Text, default="")
    department: Mapped[str] = mapped_column(Text, default="")
    field: Mapped[str] = mapped_column(String(60), index=True)       # one of constants.FIELDS
    field_listed: Mapped[str] = mapped_column(Text, default="")      # field as their profile says it
    research: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(10), default="active", index=True)
    role: Mapped[str] = mapped_column(String(12), default="professor", index=True)
    profile_url: Mapped[str] = mapped_column(Text, default="")
    has_public_email: Mapped[bool] = mapped_column(Boolean, default=False)

    institution_id: Mapped[int] = mapped_column(ForeignKey("institutions.id"), index=True)
    institution: Mapped[Institution] = relationship(back_populates="people", lazy="joined")

    # The Pakistan connection and its public source.
    link_type: Mapped[str] = mapped_column(String(10), index=True)
    connection: Mapped[str] = mapped_column(Text, default="")
    evidence_url: Mapped[str] = mapped_column(Text, default="")
    evidence_quote: Mapped[str] = mapped_column(Text, default="")

    supervision: Mapped[str | None] = mapped_column(Text)            # e.g. "Accepting PhD students"
    supervision_url: Mapped[str | None] = mapped_column(Text)        # the page that says so, when not the profile
    openalex_id: Mapped[str | None] = mapped_column(String(20))
    works_count: Mapped[int | None] = mapped_column(Integer)

    published: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    # They asked to show only their name, university, field and faculty profile link: see services.HIDDEN.
    details_hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    pakistan_links: Mapped[list[PersonPakistanLink]] = relationship(
        cascade="all, delete-orphan", order_by=PersonPakistanLink.position)
    publications: Mapped[list["Publication"]] = relationship(
        cascade="all, delete-orphan", order_by="Publication.position")
    grants: Mapped[list["Grant"]] = relationship(cascade="all, delete-orphan", order_by="Grant.position")
    research_profiles: Mapped[list["ResearchProfile"]] = relationship(
        cascade="all, delete-orphan", order_by="ResearchProfile.site")


class Publication(Base):
    """Recent work from OpenAlex."""
    __tablename__ = "publications"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("people.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(Text)
    year: Mapped[int | None] = mapped_column(Integer)
    venue: Mapped[str] = mapped_column(Text, default="")
    url: Mapped[str] = mapped_column(Text, default="")
    position: Mapped[int] = mapped_column(Integer, default=0)


class Grant(Base):
    """An active research grant the person leads (NIH, NSF, UKRI, ARC)."""
    __tablename__ = "grants"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("people.id", ondelete="CASCADE"), index=True)
    source: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(Text)
    ends_on: Mapped[str] = mapped_column(String(10), default="")
    url: Mapped[str] = mapped_column(Text, default="")
    position: Mapped[int] = mapped_column(Integer, default=0)


class ResearchProfile(Base):
    """Their profile on Google Scholar, ResearchGate or Academia.edu, from a source that's theirs (their faculty
    page, their ORCID record, or Wikidata by ORCID iD): see scripts/build_research_links.py."""
    __tablename__ = "research_profiles"
    __table_args__ = (UniqueConstraint("person_id", "site"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("people.id", ondelete="CASCADE"), index=True)
    site: Mapped[str] = mapped_column(String(20))   # one of constants.RESEARCH_SITES
    url: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(20), default="")  # where we found it


class SlugAlias(Base):
    """An old profile address that now points to another person, so old links keep working."""
    __tablename__ = "slug_aliases"

    old_slug: Mapped[str] = mapped_column(String(100, collation="C"), primary_key=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("people.id", ondelete="CASCADE"))


class PersonSearch(Base):
    """Each person's searchable words, weighted: name most, then university and Pakistan links, then the rest.
    Kept up to date by search.index_person."""
    __tablename__ = "person_search"
    __table_args__ = (Index("ix_person_search_doc", "doc", postgresql_using="gin"),)

    person_id: Mapped[int] = mapped_column(ForeignKey("people.id", ondelete="CASCADE"), primary_key=True)
    doc: Mapped[str] = mapped_column(TSVECTOR)


class DataVersion(Base):
    """One row, counting changes to anything the public site shows. The site's data files are cached against it."""
    __tablename__ = "data_version"

    id: Mapped[int] = mapped_column(primary_key=True)
    n: Mapped[int] = mapped_column(Integer, default=0)


class SiteMeta(Base):
    """Small site-wide values: last update, how many universities were checked, region names."""
    __tablename__ = "site_meta"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[dict | list | str | int | None] = mapped_column(JSON)


class User(Base):
    """Someone who can edit the directory."""
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    name: Mapped[str] = mapped_column(String(255), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(10), default="editor")  # admin | editor
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AuthSession(Base):
    """A signed-in editor. Only a hash of the token is stored."""
    __tablename__ = "auth_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)

    user: Mapped[User] = relationship(lazy="joined")


class Submission(Base):
    """A suggested new person or correction from the public, waiting for review."""
    __tablename__ = "submissions"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(12))                     # new | correction
    person_id: Mapped[int | None] = mapped_column(ForeignKey("people.id", ondelete="SET NULL"))
    changes: Mapped[dict] = mapped_column(JSON, default=dict)
    message: Mapped[str] = mapped_column(Text, default="")
    contact_name: Mapped[str] = mapped_column(String(200), default="")
    contact_email: Mapped[str] = mapped_column(String(200), default="")  # private, never shown publicly
    status: Mapped[str] = mapped_column(String(10), default="pending", index=True)
    review_note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    reviewer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    person: Mapped[Person | None] = relationship()


class ChangeLog(Base):
    """Every change to a person: who, when, and the values before and after."""
    __tablename__ = "change_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int | None] = mapped_column(ForeignKey("people.id", ondelete="SET NULL"), index=True)
    person_slug: Mapped[str] = mapped_column(String(100), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    submission_id: Mapped[int | None] = mapped_column(ForeignKey("submissions.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(10))  # create | update | delete
    before: Mapped[dict | None] = mapped_column(JSON)
    after: Mapped[dict | None] = mapped_column(JSON)
    at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class RateHit(Base):
    """One attempt counted by a rate limit (failed sign-ins, suggestions). Kept in the database so every copy
    of the API counts the same attempts. Old rows are deleted as new ones arrive."""
    __tablename__ = "rate_hits"
    __table_args__ = (Index("ix_rate_hits_bucket_key_at", "bucket", "key", "at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    bucket: Mapped[str] = mapped_column(String(20))
    key: Mapped[str] = mapped_column(String(64))
    at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
