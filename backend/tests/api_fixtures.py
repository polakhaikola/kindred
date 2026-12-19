"""Fixtures for API tests on the test database (loaded by conftest.py as a plugin):
`api`, an app with fakeredis and a recording email sender; `make_api` for settings
overrides; `sender` to read the codes it "emailed"."""

from collections.abc import Callable, Iterator

import fakeredis
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.deps import email_sender
from app.core.config import Settings
from app.core.db import get_session
from app.core.redis import get_redis
from app.main import create_app
from tests.test_models import make_university
from tests.test_otp import FakeSender

MakeApi = Callable[..., TestClient]


@pytest.fixture
def sender() -> FakeSender:
    return FakeSender()


@pytest.fixture
def make_api(settings: Settings, db_session: Session, sender: FakeSender) -> Iterator[MakeApi]:
    """An app on the test database with fakeredis; pass settings overrides as keywords."""
    make_university(db_session)
    clients: list[TestClient] = []

    def build(**overrides: object) -> TestClient:
        app = create_app(settings.model_copy(update=overrides))
        redis = fakeredis.FakeRedis()
        app.dependency_overrides[get_session] = lambda: db_session
        app.dependency_overrides[get_redis] = lambda: redis
        app.dependency_overrides[email_sender] = lambda: sender
        client = TestClient(app)
        clients.append(client)
        return client

    yield build
    for c in clients:
        c.close()


@pytest.fixture
def api(make_api: MakeApi) -> TestClient:
    return make_api()
