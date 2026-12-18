"""Pydantic schemas for user registration, authentication, profile, and relations."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class UserRegisterRequest(BaseModel):
    """Payload for creating a new user account."""

    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    birth_date: date
    name: str | None = Field(default=None, max_length=150)
    dni: str | None = Field(default=None, max_length=32)
    diseases: list[str] = Field(default_factory=list)
    sports: list[str] = Field(default_factory=list)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@", 1)[-1]:
            raise ValueError("Invalid email format")
        return cleaned

    @field_validator("birth_date")
    @classmethod
    def validate_birth_date(cls, value: date) -> date:
        if value > date.today():
            raise ValueError("birth_date cannot be in the future")
        return value

    @field_validator("dni")
    @classmethod
    def normalize_dni(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().upper()
        return cleaned or None

    @field_validator("diseases", "sports")
    @classmethod
    def normalize_tag_list(cls, items: list[str]) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for item in items:
            cleaned = item.strip()
            key = cleaned.lower()
            if cleaned and key not in seen:
                seen.add(key)
                result.append(cleaned)
        return result


class UserLoginRequest(BaseModel):
    """Credentials payload for user login."""

    email: str
    password: str

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class UserSummary(BaseModel):
    """Public user profile representation with dynamically computed age."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    dni: str | None
    birth_date: date
    age: int
    diseases: list[str]
    sports: list[str]
    created_at: datetime


class UserProfileResponse(UserSummary):
    """Detailed user profile including linked children and parents/tutors."""

    children: list[UserSummary] = Field(default_factory=list)
    parents: list[UserSummary] = Field(default_factory=list)


class LoginResponse(BaseModel):
    """Authentication response containing prototype bearer token and user info."""

    access_token: str
    token_type: str = "bearer"
    user: UserSummary


class UserRelationResponse(BaseModel):
    """Response confirming a parent-child supervision link."""

    parent_id: int
    child_id: int
    created_at: datetime
    message: str


class UserUpdateRequest(BaseModel):
    """Partial or full profile update payload (personal details, diseases, sports)."""

    name: str | None = Field(default=None, max_length=150)
    email: str | None = Field(default=None, min_length=5, max_length=255)
    dni: str | None = Field(default=None, max_length=32)
    birth_date: date | None = None
    diseases: list[str] | None = None
    sports: list[str] | None = None

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@", 1)[-1]:
            raise ValueError("Invalid email format")
        return cleaned

    @field_validator("birth_date")
    @classmethod
    def validate_birth_date(cls, value: date | None) -> date | None:
        if value is not None and value > date.today():
            raise ValueError("birth_date cannot be in the future")
        return value

    @field_validator("dni")
    @classmethod
    def normalize_dni(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().upper()
        return cleaned or None

    @field_validator("diseases", "sports")
    @classmethod
    def normalize_tag_list(cls, items: list[str] | None) -> list[str] | None:
        if items is None:
            return None
        seen: set[str] = set()
        result: list[str] = []
        for item in items:
            cleaned = item.strip()
            key = cleaned.lower()
            if cleaned and key not in seen:
                seen.add(key)
                result.append(cleaned)
        return result
