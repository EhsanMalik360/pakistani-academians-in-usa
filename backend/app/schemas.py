"""Request and response shapes."""
import re
from datetime import datetime
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from .constants import FIELDS, LINK_TYPES, ROLES, STATUSES, SUBMISSION_KINDS, TIERS

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    total: int
    page: int
    per_page: int
    pages: int
    items: list[T]


# ---------- public responses ----------

class InstitutionRef(BaseModel):
    slug: str
    name: str
    country: str
    region: str
    tier: str | None = None


class InstitutionOut(InstitutionRef):
    people: int


class PakistanInstitutionRef(BaseModel):
    slug: str
    name: str
    short_name: str


class PakistanInstitutionOut(PakistanInstitutionRef):
    people: int


class PersonSummary(BaseModel):
    slug: str
    name: str
    title: str
    department: str
    field: str
    role: str
    status: str
    link_type: str
    connection: str
    institution: InstitutionRef | None  # None when they chose to show only their name
    accepting_students: bool
    has_grants: bool
    has_publications: bool
    details_hidden: bool = False


class PublicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    title: str
    year: int | None
    venue: str
    url: str


class GrantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    source: str
    title: str
    ends_on: str
    url: str


class PersonDetail(PersonSummary):
    field_listed: str
    research: str
    profile_url: str
    has_public_email: bool
    evidence_url: str
    evidence_quote: str
    supervision: str | None
    supervision_url: str | None
    studied_at: list[PakistanInstitutionRef]
    worked_at: list[PakistanInstitutionRef]
    openalex_id: str | None
    works_count: int | None
    publications: list[PublicationOut]
    grants: list[GrantOut]
    published: bool
    updated_at: datetime


# ---------- editing ----------

_URL = re.compile(r"^https?://\S+$", re.I)


def _clean(v):
    return v.strip() if isinstance(v, str) else v


class PersonFields(BaseModel):
    """Every editable field. All optional here; PersonCreate makes the essentials required."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(None, min_length=2, max_length=200)
    title: str | None = Field(None, max_length=500)
    department: str | None = Field(None, max_length=500)
    field: str | None = None
    field_listed: str | None = Field(None, max_length=200)
    research: str | None = Field(None, max_length=2000)
    status: str | None = None
    role: str | None = None
    profile_url: str | None = Field(None, max_length=1000)
    has_public_email: bool | None = None
    institution: str | None = Field(None, min_length=2, max_length=255)
    country: str | None = Field(None, description="Two-letter code, needed when the institution is new")
    region: str | None = Field(None, max_length=10)
    link_type: str | None = None
    connection: str | None = Field(None, max_length=1000)
    evidence_url: str | None = Field(None, max_length=1000)
    evidence_quote: str | None = Field(None, max_length=2000)
    supervision: str | None = Field(None, max_length=200)
    supervision_url: str | None = Field(None, max_length=1000)
    studied_at: list[str] | None = Field(None, max_length=20)
    worked_at: list[str] | None = Field(None, max_length=20)
    published: bool | None = None
    details_hidden: bool | None = None

    @field_validator("field")
    @classmethod
    def _field(cls, v):
        if v is not None and v not in FIELDS:
            raise ValueError(f"must be one of: {', '.join(FIELDS)}")
        return v

    @field_validator("status")
    @classmethod
    def _status(cls, v):
        if v is not None and v not in STATUSES:
            raise ValueError(f"must be one of: {', '.join(STATUSES)}")
        return v

    @field_validator("role")
    @classmethod
    def _role(cls, v):
        if v is not None and v not in ROLES:
            raise ValueError(f"must be one of: {', '.join(ROLES)}")
        return v

    @field_validator("link_type")
    @classmethod
    def _link(cls, v):
        if v is not None and v not in LINK_TYPES:
            raise ValueError(f"must be one of: {', '.join(LINK_TYPES)}")
        return v

    @field_validator("country")
    @classmethod
    def _country(cls, v):
        if v is not None:
            v = v.strip().upper()
            if not re.fullmatch(r"[A-Z]{2}", v):
                raise ValueError("must be a two-letter country code, e.g. US")
        return v

    @field_validator("profile_url", "evidence_url", "supervision_url")
    @classmethod
    def _url(cls, v):
        if v and not _URL.match(v):
            raise ValueError("must be a full http(s) address")
        return v

    @field_validator("studied_at", "worked_at")
    @classmethod
    def _names(cls, v):
        if v is None:
            return v
        out = []
        for name in v:
            name = _clean(name)
            if not name or len(name) > 255:
                raise ValueError("each name must be 1 to 255 characters")
            if name not in out:
                out.append(name)
        return out

    @field_validator("supervision", "supervision_url")
    @classmethod
    def _supervision(cls, v):
        return v or None


class PersonCreate(PersonFields):
    name: str = Field(min_length=2, max_length=200)
    institution: str = Field(min_length=2, max_length=255)
    field: str
    link_type: str


class PersonUpdate(PersonFields):
    @model_validator(mode="after")
    def _no_nulls_for_required(self):
        for key in ("name", "institution", "field", "link_type", "status", "role"):
            if key in self.model_fields_set and getattr(self, key) is None:
                raise ValueError(f"{key} cannot be empty")
        return self


class InstitutionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str | None = Field(None, min_length=2, max_length=255)
    country: str | None = None
    region: str | None = Field(None, max_length=10)
    tier: str | None = None

    @field_validator("tier")
    @classmethod
    def _tier(cls, v):
        if v is not None and v not in TIERS:
            raise ValueError(f"must be one of: {', '.join(TIERS)}")
        return v

    @field_validator("country")
    @classmethod
    def _country(cls, v):
        if v is not None:
            v = v.strip().upper()
            if not re.fullmatch(r"[A-Z]{2}", v):
                raise ValueError("must be a two-letter country code")
        return v


# ---------- public submissions ----------

class SubmissionIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    kind: Literal["new", "correction"]
    person: str | None = Field(None, description="Profile slug, for a correction")
    changes: dict[str, Any] = Field(default_factory=dict)
    message: str = Field("", max_length=4000)
    contact_name: str = Field("", max_length=200)
    contact_email: str = Field("", max_length=200)
    website: str = Field("", description="Leave empty. Bots fill it in.")

    @field_validator("contact_email")
    @classmethod
    def _email(cls, v):
        if v and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
            raise ValueError("is not a valid email address")
        return v

    @model_validator(mode="after")
    def _check(self):
        if self.kind == "correction" and not self.person:
            raise ValueError("a correction needs the person's profile slug")
        if self.kind == "correction" and not self.changes and not self.message:
            raise ValueError("describe the correction in changes or message")
        model = PersonCreate if self.kind == "new" else PersonUpdate
        try:
            checked = model(**self.changes)
        except ValidationError as e:
            problems = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())
            raise ValueError(f"changes are not valid ({problems})") from None
        self.changes = checked.model_dump(exclude_unset=True)
        return self


class SubmissionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    kind: str
    person_slug: str | None
    changes: dict[str, Any]
    message: str
    contact_name: str
    contact_email: str
    status: str
    review_note: str
    created_at: datetime
    reviewed_at: datetime | None


class ReviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    note: str = Field("", max_length=2000)
    changes: dict[str, Any] | None = Field(None, description="Edited version of the submitted changes, if any")


class SubmissionAck(BaseModel):
    id: int
    status: str


# ---------- auth ----------

class LoginIn(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(max_length=500)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    name: str
    role: str


class LoginOut(BaseModel):
    token: str
    expires_at: datetime
    user: UserOut


class ChangeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    person_slug: str
    action: str
    user_id: int | None
    submission_id: int | None
    before: dict | None
    after: dict | None
    at: datetime
