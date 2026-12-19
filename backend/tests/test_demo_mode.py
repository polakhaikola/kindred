"""Demo sign-in for staging: DEMO_MODE with a fixed DEMO_CODE, never in production."""

import logging

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError

from app.core.config import Settings
from tests.api_fixtures import MakeApi
from tests.test_auth_tokens_api import bearer, code_for
from tests.test_config import DB_URL, HMAC_KEY, JWT_SECRET
from tests.test_models import DOMAIN
from tests.test_otp import FakeSender

DEMO_CODE = "482913"
STUDENT = f"demo.student@{DOMAIN}"


def demo_api(make_api: MakeApi, **overrides: object) -> TestClient:
    values: dict[str, object] = {
        "demo_mode": True,
        "demo_code": SecretStr(DEMO_CODE),
        "demo_email_domain": DOMAIN,
    }
    return make_api(**(values | overrides))


def demo_settings(**values: object) -> Settings:
    return Settings(
        _env_file=None,
        database_url=DB_URL,  # type: ignore[arg-type]
        auth_hmac_key=HMAC_KEY,  # type: ignore[arg-type]
        jwt_secret=JWT_SECRET,  # type: ignore[arg-type]
        **values,  # type: ignore[arg-type]
    )


# --- settings ---------------------------------------------------------------------------


def test_demo_mode_is_off_by_default() -> None:
    assert demo_settings().demo_mode is False


def test_demo_mode_cannot_start_in_production() -> None:
    with pytest.raises(ValidationError, match="never production"):
        demo_settings(app_env="production", demo_mode=True, demo_code=DEMO_CODE)


def test_demo_mode_starts_on_staging() -> None:
    s = demo_settings(app_env="staging", demo_mode=True, demo_code=DEMO_CODE)
    assert s.demo_mode is True
    assert s.demo_email_domain == "student.aiub.edu"
    assert DEMO_CODE not in repr(s)


@pytest.mark.parametrize("code", [None, "12345", "abcdef", "111111", "123456", "987654"])
def test_demo_mode_needs_a_six_digit_code_that_is_hard_to_guess(code: str | None) -> None:
    with pytest.raises(ValidationError):
        demo_settings(app_env="staging", demo_mode=True, demo_code=code)


# --- sign-in ----------------------------------------------------------------------------


def test_demo_address_signs_in_with_the_fixed_code_and_nothing_is_emailed(
    make_api: MakeApi, sender: FakeSender, caplog: pytest.LogCaptureFixture
) -> None:
    api = demo_api(make_api)
    caplog.set_level("INFO")
    logging.getLogger().addHandler(caplog.handler)
    assert api.post("/auth/request-code", json={"email": STUDENT}).status_code == 202
    assert sender.sent == []
    resp = api.post("/auth/verify", json={"email": STUDENT, "code": DEMO_CODE})
    assert resp.status_code == 200, resp.text
    assert api.get("/me", headers=bearer(resp.json())).json()["email"] == STUDENT
    assert "demo_code_requested" in caplog.text and "demo_login" in caplog.text
    # The code and the address never reach the logs (CLAUDE.md rule 5).
    assert DEMO_CODE not in caplog.text
    assert "demo.student" not in caplog.text


def test_demo_code_works_for_every_address_on_the_demo_domain(make_api: MakeApi) -> None:
    api = demo_api(make_api)
    for name in ("rumana", "tanvir.h"):
        resp = api.post("/auth/verify", json={"email": f"{name}@{DOMAIN}", "code": DEMO_CODE})
        assert resp.status_code == 200


def test_demo_code_does_not_work_off_the_demo_domain(make_api: MakeApi, sender: FakeSender) -> None:
    api = demo_api(make_api, demo_email_domain="student.aiub.edu")
    code_for(api, sender, STUDENT)  # not a demo address: a real code is emailed
    resp = api.post("/auth/verify", json={"email": STUDENT, "code": DEMO_CODE})
    assert resp.status_code == 400


def test_demo_code_is_ignored_when_demo_mode_is_off(make_api: MakeApi) -> None:
    api = demo_api(make_api, demo_mode=False)
    resp = api.post("/auth/verify", json={"email": STUDENT, "code": DEMO_CODE})
    assert resp.status_code == 400


def test_demo_code_is_ignored_in_production_even_if_set_in_code(make_api: MakeApi) -> None:
    # model_copy skips validation, as a careless override would; the route checks again.
    api = demo_api(make_api, app_env="production")
    resp = api.post("/auth/verify", json={"email": STUDENT, "code": DEMO_CODE})
    assert resp.status_code == 400


def test_wrong_demo_codes_are_rate_limited(make_api: MakeApi) -> None:
    api = demo_api(make_api)
    for _ in range(10):
        resp = api.post("/auth/verify", json={"email": STUDENT, "code": "135790"})
        assert resp.status_code == 400
    resp = api.post("/auth/verify", json={"email": STUDENT, "code": DEMO_CODE})
    assert resp.status_code == 429
