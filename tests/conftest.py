import os
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from app.db import get_db, make_engine, postgres_url
from app.main import app


@pytest.fixture(scope="session")
def test_engine():
    value = os.getenv("TEST_DATABASE_URL")
    if not value:
        pytest.skip("Set TEST_DATABASE_URL to run local PostgreSQL integration tests.")
    url = postgres_url(value)
    if url.host not in {"127.0.0.1", "::1"} or url.database != "twiggy_genie_test" or url.query:
        pytest.fail("Integration tests require a loopback URL for twiggy_genie_test with no query parameters.")

    schema = f"test_{uuid4().hex}"
    admin = make_engine(url)
    with admin.begin() as connection:
        connection.execute(CreateSchema(schema))

    engine = make_engine(url.update_query_dict({"options": f"-c search_path={schema}"}))
    try:
        with engine.connect() as connection:
            config = Config("alembic.ini")
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            command.check(config)
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as connection:
            connection.execute(DropSchema(schema, cascade=True))
        admin.dispose()


@pytest.fixture
def client(test_engine):
    def get_test_db():
        with Session(test_engine, expire_on_commit=False) as db:
            yield db

    app.dependency_overrides[get_db] = get_test_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db)
