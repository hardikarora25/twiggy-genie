import secrets
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import token_digest, validate_token
from app.models import AuthSession, User

EVAL_PROFILE = {"diet": "eggetarian", "allergens": ["egg"], "city": "Delhi", "budget": 499.25}


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_signup_login_and_profile_ownership(client, test_engine):
    password = secrets.token_urlsafe(24)
    email = f"{uuid4().hex}@example.com"
    profile = dict(EVAL_PROFILE, address="Example delivery address")
    credentials = {"email": email, "password": password}

    created = client.post("/api/auth/signup", json=profile | credentials)
    assert created.status_code == 201
    assert created.headers["Cache-Control"] == "no-store"
    assert client.post("/api/auth/signup", json=profile | credentials).status_code == 409
    assert client.post("/api/auth/login", json=credentials | {"password": "wrong"}).status_code == 401
    assert client.post("/api/auth/login", json=credentials | {"email": "missing@example.com"}).status_code == 401
    invalid = client.post("/api/auth/signup", json=profile | credentials | {"password": "short"})
    assert invalid.status_code == 422
    assert "input" not in invalid.json()["detail"][0]

    logged_in = client.post("/api/auth/login", json=credentials | {"email": email.upper()})
    assert logged_in.status_code == 200
    auth = bearer(logged_in.json()["token"])
    own = client.get("/api/profile", headers=auth).json()
    assert own["address"] == profile["address"]
    assert own["budget"] == 499.25

    other_token = client.post("/api/eval/token", json=EVAL_PROFILE).json()["token"]
    other_auth = bearer(other_token)
    other = client.get("/api/profile", headers=other_auth).json()
    assert other["user_id"] != own["user_id"]
    assert client.put("/api/profile", headers=other_auth, json=profile | {"user_id": own["user_id"]}).status_code == 422
    assert client.put("/api/profile", headers=other_auth, json=profile | {"budget": 100}).status_code == 200
    assert client.get("/api/profile", headers=auth).json() == own

    with Session(test_engine) as db:
        user = db.scalar(select(User).where(User.email == email))
        assert user.password_hash.startswith("$argon2id$")
        assert user.password_hash != password
        active = validate_token(db, logged_in.json()["token"])
        assert active.user_id == user.id
        assert active.token_digest != logged_in.json()["token"]


def test_eval_mints_fresh_users_and_rejects_revoked_or_expired_sessions(client, test_engine):
    assert client.get("/api/profile").status_code == 401
    assert client.get("/api/profile", headers=bearer("invalid")).status_code == 401
    assert client.post("/api/eval/token", json=EVAL_PROFILE | {"budget": "500"}).status_code == 422
    assert client.post("/api/eval/token", json=EVAL_PROFILE | {"budget": 499.251}).status_code == 422

    first = client.post("/api/eval/token", json=EVAL_PROFILE)
    second = client.post("/api/eval/token", json=EVAL_PROFILE)
    assert first.status_code == second.status_code == 200
    assert set(first.json()) == set(second.json()) == {"token"}
    first_token, second_token = first.json()["token"], second.json()["token"]
    assert first_token != second_token
    first_profile = client.get("/api/profile", headers=bearer(first_token)).json()
    second_profile = client.get("/api/profile", headers=bearer(second_token)).json()
    assert first_profile["user_id"] != second_profile["user_id"]
    assert first_profile["address"] is None
    assert first_profile["budget"] == 499.25

    assert client.post("/api/auth/logout", headers=bearer(first_token)).status_code == 204
    rejected = client.get("/api/profile", headers=bearer(first_token))
    assert rejected.status_code == 401
    assert rejected.headers["WWW-Authenticate"] == "Bearer"
    assert client.get("/api/profile", headers=bearer(second_token)).status_code == 200

    with Session(test_engine) as db:
        db.get(AuthSession, token_digest(second_token)).expires_at = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()
    assert client.get("/api/profile", headers=bearer(second_token)).status_code == 401
