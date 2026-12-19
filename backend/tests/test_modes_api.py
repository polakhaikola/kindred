"""Modes (day 16): friends and study toggles, and dating behind its own opt-in."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Consent, ConsentPurpose, User
from app.services import consents
from tests.test_auth_tokens_api import EMAIL, Tokens, bearer, sign_in
from tests.test_otp import FakeSender
from tests.test_profile_api import give_core_consent, other_student

VERSION = consents.CURRENT_POLICY_VERSION


@pytest.fixture
def me_tokens(api: TestClient, sender: FakeSender) -> Tokens:
    """Rafi: signed in, 18+ confirmed and core consent given."""
    tokens = sign_in(api, sender)
    give_core_consent(api, tokens)
    return tokens


OPT_IN = {"policy_version": VERSION, "i_understand": True}


def modes(api: TestClient, tokens: Tokens) -> dict[str, object]:
    resp = api.get("/modes", headers=bearer(tokens))
    assert resp.status_code == 200, resp.text
    body: dict[str, object] = resp.json()
    return body


def dating_consents(db_session: Session, email: str = EMAIL) -> list[Consent]:
    user = db_session.scalars(select(User).where(User.email == email)).one()
    return list(
        db_session.scalars(
            select(Consent).where(
                Consent.user_id == user.id, Consent.purpose == ConsentPurpose.DATING
            )
        )
    )


def test_friends_and_study_are_on_and_dating_is_off_by_default(
    api: TestClient,
    me_tokens: Tokens,
) -> None:
    assert modes(api, me_tokens) == {
        "friends": True,
        "study": True,
        "dating": False,
        "dating_policy_version": VERSION,
    }


def test_friends_and_study_can_be_switched(api: TestClient, me_tokens: Tokens) -> None:
    resp = api.patch("/modes", json={"study": False}, headers=bearer(me_tokens))
    assert resp.status_code == 200
    assert resp.json()["study"] is False and resp.json()["friends"] is True
    assert modes(api, me_tokens)["study"] is False  # stored, survives a restart of the app


def test_dating_cannot_be_switched_on_with_the_other_modes(
    api: TestClient,
    me_tokens: Tokens,
) -> None:
    resp = api.patch("/modes", json={"dating": True}, headers=bearer(me_tokens))
    assert resp.status_code == 422
    resp = api.post(
        "/consents",
        json={"purpose": "dating", "policy_version": VERSION},
        headers=bearer(me_tokens),
    )
    assert resp.status_code == 422
    assert modes(api, me_tokens)["dating"] is False


def test_dating_opt_in_needs_the_explicit_confirmation(
    api: TestClient,
    me_tokens: Tokens,
) -> None:
    for body in (
        {"policy_version": VERSION},
        {"policy_version": VERSION, "i_understand": False},
        {"policy_version": "1999-v0", "i_understand": True},
    ):
        resp = api.post("/modes/dating/opt-in", json=body, headers=bearer(me_tokens))
        assert resp.status_code == 422, body
    assert modes(api, me_tokens)["dating"] is False


def test_opting_in_records_the_consent_and_switching_off_withdraws_it(
    api: TestClient,
    me_tokens: Tokens,
    db_session: Session,
) -> None:
    resp = api.post("/modes/dating/opt-in", json=OPT_IN, headers=bearer(me_tokens))
    assert resp.status_code == 200 and resp.json()["dating"] is True
    (row,) = dating_consents(db_session)
    assert row.policy_version == VERSION and row.withdrawn_at is None

    resp = api.patch("/modes", json={"dating": False}, headers=bearer(me_tokens))
    assert resp.status_code == 200 and resp.json()["dating"] is False
    (row,) = dating_consents(db_session)
    assert row.withdrawn_at is not None  # the record stays, marked withdrawn


def test_modes_need_consent_and_a_token(api: TestClient, sender: FakeSender) -> None:
    assert api.get("/modes").status_code == 401
    tokens = sign_in(api, sender)
    assert api.get("/modes", headers=bearer(tokens)).status_code == 403
    assert api.post("/modes/dating/opt-in", json=OPT_IN, headers=bearer(tokens)).status_code == 403


def test_one_students_modes_never_change_anothers(
    api: TestClient,
    sender: FakeSender,
    me_tokens: Tokens,
    db_session: Session,
) -> None:
    other = other_student(api, sender)
    api.post("/modes/dating/opt-in", json=OPT_IN, headers=bearer(other))
    api.patch("/modes", json={"friends": False}, headers=bearer(other))
    assert modes(api, me_tokens) == {
        "friends": True,
        "study": True,
        "dating": False,
        "dating_policy_version": VERSION,
    }
    assert dating_consents(db_session) == []
