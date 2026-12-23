import os
import re
import secrets
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from functools import lru_cache
from hashlib import sha256
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg.errors import UniqueViolation
from pwdlib import PasswordHash
from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    StringConstraints,
    field_validator,
    model_validator,
)
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import AuthSession, Profile, User

router = APIRouter(prefix="/api", tags=["accounts"])
password_hash = PasswordHash.recommended()
bearer = HTTPBearer(auto_error=False)
token_format = re.compile(r"[A-Za-z0-9_-]{43}")
Database = Annotated[Session, Depends(get_db)]
Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class EvalProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    diet: Diet
    allergens: list[Label] = Field(max_length=100)
    city: Label
    budget: Decimal = Field(ge=0, max_digits=12, decimal_places=2)

    @field_validator("budget", mode="before", json_schema_input_type=float)
    @classmethod
    def budget_is_numeric(cls, value: object) -> object:
        if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
            raise ValueError("Budget must be a number in rupees.")
        return value

    def profile_values(self) -> dict:
        return {
            "city": self.city,
            "diet": self.diet,
            "allergens": self.allergens,
            "budget_paise": int(self.budget * 100),
        }


class AccountProfile(EvalProfile):
    address: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    delivery_lat: float | None = Field(default=None, ge=-90, le=90)
    delivery_lng: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def coordinates_are_paired(self):
        if (self.delivery_lat is None) != (self.delivery_lng is None):
            raise ValueError("Provide both delivery coordinates together.")
        return self

    def profile_values(self) -> dict:
        return super().profile_values() | {
            "address": self.address,
            "delivery_lat": self.delivery_lat,
            "delivery_lng": self.delivery_lng,
        }


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: SecretStr = Field(min_length=1, max_length=128)


class Signup(AccountProfile):
    email: EmailStr
    password: SecretStr = Field(min_length=8, max_length=128)


class TokenResponse(BaseModel):
    token: str


class ProfileResponse(BaseModel):
    user_id: UUID
    city: str
    address: str | None
    diet: str
    allergens: list[str]
    budget: float
    delivery_lat: float | None
    delivery_lng: float | None


def profile_response(profile: Profile) -> ProfileResponse:
    return ProfileResponse(
        user_id=profile.user_id,
        city=profile.city,
        address=profile.address,
        diet=profile.diet,
        allergens=profile.allergens,
        budget=profile.budget_paise / 100,
        delivery_lat=profile.delivery_lat,
        delivery_lng=profile.delivery_lng,
    )


def token_digest(token: str) -> str:
    return sha256(token.encode("ascii")).hexdigest()


def issue_token(db: Session, user: User, response: Response) -> TokenResponse:
    lifetime = int(os.getenv("AUTH_TOKEN_TTL_SECONDS", "86400"))
    if lifetime <= 0:
        raise ValueError("AUTH_TOKEN_TTL_SECONDS must be positive.")
    token = secrets.token_urlsafe(32)
    db.add(AuthSession(
        token_digest=token_digest(token),
        user=user,
        expires_at=datetime.now(UTC) + timedelta(seconds=lifetime),
    ))
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return TokenResponse(token=token)


def validate_token(db: Session, token: str) -> AuthSession | None:
    """Resolve a bearer token to its active session for REST or MCP."""
    if not token_format.fullmatch(token):
        return None
    return db.scalar(select(AuthSession).where(
        AuthSession.token_digest == token_digest(token),
        AuthSession.revoked_at.is_(None),
        AuthSession.expires_at > datetime.now(UTC),
    ))


def current_session(
    db: Database,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> AuthSession:
    session = validate_token(db, credentials.credentials) if credentials else None
    if session is None:
        raise HTTPException(
            status_code=401,
            detail="Valid bearer token required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return session


ActiveSession = Annotated[AuthSession, Depends(current_session)]


@lru_cache(maxsize=1)
def dummy_password_hash() -> str:
    return password_hash.hash(secrets.token_urlsafe(32))


@router.post("/auth/signup", status_code=201)
def signup(data: Signup, db: Database, response: Response) -> TokenResponse:
    user = User(
        email=data.email.lower(),
        password_hash=password_hash.hash(data.password.get_secret_value()),
        profile=Profile(**data.profile_values()),
    )
    try:
        return issue_token(db, user, response)
    except IntegrityError as exc:
        db.rollback()
        if isinstance(exc.orig, UniqueViolation) and exc.orig.diag.constraint_name == "uq_users_email":
            raise HTTPException(409, "An account with that email already exists.") from None
        raise


@router.post("/auth/login")
def login(data: Login, db: Database, response: Response) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    stored_hash = user.password_hash if user and user.password_hash else dummy_password_hash()
    valid = password_hash.verify(data.password.get_secret_value(), stored_hash)
    if user is None or not valid:
        raise HTTPException(401, "Invalid email or password.")
    return issue_token(db, user, response)


@router.post("/auth/logout", status_code=204)
def logout(db: Database, session: ActiveSession) -> None:
    session.revoked_at = datetime.now(UTC)
    db.commit()


@router.post("/eval/token")
def eval_token(data: EvalProfile, db: Database, response: Response) -> TokenResponse:
    user = User(profile=Profile(**data.profile_values()))
    return issue_token(db, user, response)


@router.get("/profile")
def get_profile(session: ActiveSession) -> ProfileResponse:
    return profile_response(session.user.profile)


@router.put("/profile")
def update_profile(data: AccountProfile, db: Database, session: ActiveSession) -> ProfileResponse:
    profile = db.get(Profile, session.user_id, with_for_update=True, populate_existing=True)
    changes = {key: value for key, value in data.profile_values().items() if getattr(profile, key) != value}
    if changes:
        for field, value in changes.items():
            setattr(profile, field, value)
        profile.checkout_revision += 1
    db.commit()
    return profile_response(profile)
