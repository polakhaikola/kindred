"""Account deletion and data export (day 17).

The tracker's check: a test shows no personal data remains for a deleted user. Every
table is searched for the user's id and email after DELETE /me.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import Base, DataRequest, DataRequestKind, MatchSuggestion, User
from app.seed import seed_scoring_configs, seed_tags
from app.services import consents
from tests.test_auth_tokens_api import EMAIL, Tokens, bearer, refresh, sign_in
from tests.test_otp import FakeSender
from tests.test_profile_api import OTHER, give_core_consent, other_student

VERSION = consents.CURRENT_POLICY_VERSION


def full_student(api: TestClient, tokens: Tokens, name: str) -> None:
    """Consent, profile, tags, modes and dating: data in as many tables as today allows."""
    h = bearer(tokens)
    give_core_consent(api, tokens)
    assert (
        api.patch(
            "/profile", json={"display_name": name, "department": "CSE"}, headers=h
        ).status_code
        == 200
    )
    for slug in ("chess", "lo-fi", "night-owl"):
        assert api.post("/profile/tags", json={"slug": slug}, headers=h).status_code == 201
    opt_in = {"policy_version": VERSION, "i_understand": True}
    assert api.post("/modes/dating/opt-in", json=opt_in, headers=h).status_code == 200
    assert api.patch("/modes", json={"study": False}, headers=h).status_code == 200


@pytest.fixture
def two_students(api: TestClient, sender: FakeSender, db_session: Session) -> tuple[Tokens, Tokens]:
    seed_tags(db_session)
    seed_scoring_configs(db_session)
    rafi = sign_in(api, sender)
    full_student(api, rafi, "Rafi")
    nadia = sign_in(api, sender, OTHER)
    full_student(api, nadia, "নাদিয়া")
    # Each appears in the other's matches, so rows about Rafi exist under Nadia's id too.
    for tokens in (rafi, nadia):
        assert api.get("/matches", headers=bearer(tokens)).json()["matches"]
    return rafi, nadia


def rows_mentioning(session: Session, needle: str) -> dict[str, int]:
    """Tables with a row whose text form contains needle (any column)."""
    found = {}
    for table in Base.metadata.sorted_tables:
        # Table names come from our own models, never from input.
        count = session.scalar(
            text(f'SELECT count(*) FROM "{table.name}" t WHERE t::text ILIKE :needle'),  # noqa: S608
            {"needle": f"%{needle}%"},
        )
        if count:
            found[table.name] = count
    return found


def test_deleting_the_account_leaves_no_personal_data(
    api: TestClient, db_session: Session, two_students: tuple[Tokens, Tokens]
) -> None:
    rafi, _nadia = two_students
    user = db_session.scalars(select(User).where(User.email == EMAIL)).one()
    user_id = str(user.id)
    assert len(rows_mentioning(db_session, user_id)) >= 6  # the search does find rows

    assert api.delete("/me", headers=bearer(rafi)).status_code == 204

    db_session.expire_all()
    assert rows_mentioning(db_session, user_id) == {}
    assert rows_mentioning(db_session, EMAIL) == {}
    assert rows_mentioning(db_session, "rafi") == {}


def test_deletion_signs_out_everywhere(
    api: TestClient, two_students: tuple[Tokens, Tokens]
) -> None:
    rafi, _ = two_students
    assert api.delete("/me", headers=bearer(rafi)).status_code == 204
    assert api.get("/me", headers=bearer(rafi)).status_code == 401
    assert refresh(api, rafi)[0] == 401
    assert api.delete("/me", headers=bearer(rafi)).status_code == 401


def test_deletion_leaves_other_students_alone_and_keeps_an_anonymous_record(
    api: TestClient, db_session: Session, two_students: tuple[Tokens, Tokens]
) -> None:
    rafi, nadia = two_students
    api.delete("/me", headers=bearer(rafi))
    db_session.expire_all()
    assert api.get("/profile", headers=bearer(nadia)).json()["display_name"] == "নাদিয়া"
    nadia_user = db_session.scalars(select(User).where(User.email == OTHER)).one()
    # Nadia's suggestions no longer show Rafi.
    for row in db_session.scalars(select(MatchSuggestion)):
        assert row.user_id == nadia_user.id
    (record,) = db_session.scalars(
        select(DataRequest).where(DataRequest.kind == DataRequestKind.DELETE)
    )
    assert record.user_id is None and record.completed_at is not None


def test_one_student_cannot_delete_another(
    api: TestClient, sender: FakeSender, db_session: Session
) -> None:
    rafi = sign_in(api, sender)
    nadia = other_student(api, sender)
    assert api.delete("/me", headers=bearer(rafi)).status_code == 204
    # There is no user id to aim at: DELETE /me only ever deletes the caller.
    assert api.get("/me", headers=bearer(nadia)).status_code == 200
    assert db_session.scalars(select(User).where(User.email == OTHER)).one_or_none() is not None
    assert api.delete("/me").status_code == 401


def test_export_holds_your_data_and_nobody_elses(
    api: TestClient, two_students: tuple[Tokens, Tokens]
) -> None:
    rafi, _ = two_students
    resp = api.get("/me/export", headers=bearer(rafi))
    assert resp.status_code == 200
    data = resp.json()
    assert data["account"]["email"] == EMAIL
    assert data["profile"]["display_name"] == "Rafi"
    assert {t["slug"] for t in data["tags"]} == {"chess", "lo-fi", "night-owl"}
    assert data["modes"] == {"study": False, "dating": True}
    assert {c["purpose"] for c in data["consents"]} == {"core", "dating"}
    assert "নাদিয়া" not in resp.text and OTHER not in resp.text
    assert api.get("/me/export").status_code == 401


def test_the_public_deletion_page(client: TestClient) -> None:
    resp = client.get("/account/delete")
    assert resp.status_code == 200 and resp.headers["content-type"].startswith("text/html")
    assert "Delete account" in resp.text and "Google Play listing" in resp.text


def test_the_deletion_page_shows_the_contact_address(make_api: object) -> None:
    from tests.api_fixtures import MakeApi

    build: MakeApi = make_api  # type: ignore[assignment]
    resp = build(privacy_contact_email="privacy@example.org").get("/account/delete")
    assert "mailto:privacy@example.org" in resp.text
