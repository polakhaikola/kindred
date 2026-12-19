"""Profile, tags and consent API (day 13), including the "other user" cases."""

import unicodedata

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.main import create_app
from app.models import Consent, ConsentPurpose, User
from app.seed import seed_tags
from app.services import consents, profiles
from tests.test_auth_tokens_api import EMAIL, Tokens, bearer, sign_in
from tests.test_models import DOMAIN
from tests.test_otp import FakeSender

OTHER = f"nadia@{DOMAIN}"
VERSION = consents.CURRENT_POLICY_VERSION


@pytest.fixture(autouse=True)
def _tags(db_session: Session) -> None:
    seed_tags(db_session)


def give_core_consent(api: TestClient, tokens: Tokens) -> None:
    resp = api.post(
        "/consents",
        json={"purpose": "core", "policy_version": VERSION, "confirmed_18_plus": True},
        headers=bearer(tokens),
    )
    assert resp.status_code == 201, resp.text


@pytest.fixture
def student(api: TestClient, sender: FakeSender) -> Tokens:
    """Signed in, 18+ confirmed and core consent given."""
    tokens = sign_in(api, sender)
    give_core_consent(api, tokens)
    return tokens


def other_student(api: TestClient, sender: FakeSender) -> Tokens:
    tokens = sign_in(api, sender, OTHER)
    give_core_consent(api, tokens)
    return tokens


def consent_rows(db_session: Session, email: str = EMAIL) -> list[Consent]:
    user = db_session.scalars(select(User).where(User.email == email)).one()
    return list(db_session.scalars(select(Consent).where(Consent.user_id == user.id)))


# --- consent and the 18+ confirmation -------------------------------------------------


def test_core_consent_needs_the_18_plus_confirmation(
    api: TestClient, sender: FakeSender, db_session: Session
) -> None:
    tokens = sign_in(api, sender)
    resp = api.post(
        "/consents",
        json={"purpose": "core", "policy_version": VERSION, "confirmed_18_plus": False},
        headers=bearer(tokens),
    )
    assert resp.status_code == 422
    assert resp.json() == {"detail": "must_confirm_18_plus"}
    assert consent_rows(db_session) == []
    assert api.get("/me", headers=bearer(tokens)).json()["consent_required"] is True


def test_consent_is_stored_with_version_time_and_18_plus(
    api: TestClient, sender: FakeSender, db_session: Session
) -> None:
    tokens = sign_in(api, sender)
    give_core_consent(api, tokens)

    (row,) = consent_rows(db_session)
    assert row.purpose == ConsentPurpose.CORE
    assert row.policy_version == VERSION
    assert row.confirmed_18_plus is True
    assert row.granted_at is not None
    assert row.withdrawn_at is None
    assert api.get("/me", headers=bearer(tokens)).json()["consent_required"] is False

    listed = api.get("/consents", headers=bearer(tokens)).json()
    assert listed["current_policy_version"] == VERSION
    assert [c["purpose"] for c in listed["active"]] == ["core"]


def test_granting_again_for_the_same_text_adds_no_row(
    api: TestClient, student: Tokens, db_session: Session
) -> None:
    give_core_consent(api, student)
    assert len(consent_rows(db_session)) == 1


UNKNOWN_VERSION = {"purpose": "core", "policy_version": "1999-v0", "confirmed_18_plus": True}
DATING = {"purpose": "dating", "policy_version": VERSION}  # its own screen, later
BIRTH_DATE = {**UNKNOWN_VERSION, "policy_version": VERSION, "birth_date": "2000-01-01"}


@pytest.mark.parametrize(
    ("body", "detail"),
    [(UNKNOWN_VERSION, "unknown_policy_version"), (DATING, None), (BIRTH_DATE, None)],
)
def test_bad_consent_requests_are_refused(
    api: TestClient, sender: FakeSender, body: dict[str, object], detail: str | None
) -> None:
    tokens = sign_in(api, sender)
    resp = api.post("/consents", json=body, headers=bearer(tokens))
    assert resp.status_code == 422
    if detail:
        assert resp.json() == {"detail": detail}


def test_withdrawing_keeps_the_record_and_closes_the_profile(
    api: TestClient, student: Tokens, db_session: Session
) -> None:
    assert api.delete("/consents/core", headers=bearer(student)).status_code == 204

    (row,) = consent_rows(db_session)
    assert row.withdrawn_at is not None, "the record stays, marked withdrawn"
    assert api.get("/me", headers=bearer(student)).json()["consent_required"] is True
    assert api.get("/profile", headers=bearer(student)).json() == {"detail": "consent_required"}
    assert api.delete("/consents/core", headers=bearer(student)).status_code == 404


def test_optional_purposes_need_no_18_plus_flag(api: TestClient, student: Tokens) -> None:
    resp = api.post(
        "/consents",
        json={"purpose": "analytics", "policy_version": VERSION},
        headers=bearer(student),
    )
    assert resp.status_code == 201
    assert resp.json()["confirmed_18_plus"] is False


# --- profile --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", "/profile", None),
        ("PATCH", "/profile", {"display_name": "Rafi"}),
        ("GET", "/tags", None),
        ("POST", "/profile/tags", {"slug": "chess"}),
        ("DELETE", "/profile/tags/chess", None),
    ],
)
def test_profile_needs_the_core_consent_first(
    api: TestClient, sender: FakeSender, method: str, path: str, body: object
) -> None:
    tokens = sign_in(api, sender)
    resp = api.request(method, path, json=body, headers=bearer(tokens))
    assert resp.status_code == 403
    assert resp.json() == {"detail": "consent_required"}


def test_profile_needs_a_token(api: TestClient) -> None:
    assert api.get("/profile").status_code == 401
    assert api.patch("/profile", json={"display_name": "x"}).status_code == 401


def test_profile_is_created_by_the_first_save(api: TestClient, student: Tokens) -> None:
    assert api.get("/profile", headers=bearer(student)).json() == {"detail": "profile_not_found"}
    resp = api.patch("/profile", json={"department": "CSE"}, headers=bearer(student))
    assert resp.json() == {"detail": "display_name_required"}

    resp = api.patch(
        "/profile",
        json={"display_name": "  Rafi   Ahmed ", "department": "CSE", "year_of_study": 2},
        headers=bearer(student),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["display_name"] == "Rafi Ahmed"
    assert body["department"] == "CSE"
    assert body["year_of_study"] == 2
    assert body["tags"] == []
    assert api.get("/profile", headers=bearer(student)).json() == body


def test_patch_changes_only_what_is_sent(api: TestClient, student: Tokens) -> None:
    h = bearer(student)
    api.patch(
        "/profile", json={"display_name": "Rafi", "department": "CSE", "summary": "Hi"}, headers=h
    )

    body = api.patch("/profile", json={"department": None}, headers=h).json()
    assert body["display_name"] == "Rafi"
    assert body["department"] is None
    assert body["summary"] == "Hi"
    assert api.patch("/profile", json={"display_name": None}, headers=h).status_code == 422


def test_bangla_names_and_text_are_kept_and_normalised(api: TestClient, student: Tokens) -> None:
    # "রাফি আহমেদ" typed decomposed (NFD) comes back composed (NFC), letters untouched.
    name = "রাফি আহমেদ"
    summary = "গণিত আর ক্রিকেট ভালোবাসি।\nLove maths & cricket."
    resp = api.patch(
        "/profile",
        json={"display_name": unicodedata.normalize("NFD", name), "summary": summary},
        headers=bearer(student),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["display_name"] == unicodedata.normalize("NFC", name)
    assert resp.json()["summary"] == summary


def test_zero_width_joiners_used_in_bangla_are_allowed(api: TestClient, student: Tokens) -> None:
    name = "র‍যাব"  # ZWJ, as in র‍্যাব
    resp = api.patch("/profile", json={"display_name": name}, headers=bearer(student))
    assert resp.status_code == 200
    assert resp.json()["display_name"] == name


@pytest.mark.parametrize(
    "body",
    [
        {"display_name": ""},
        {"display_name": "x" * 41},
        {"display_name": "Rafi\u0000"},
        {"display_name": "Rafi‮imha"},  # right-to-left override
        {"year_of_study": 0},
        {"big5_o": 20},  # personality is scored by code, never set by the client
        {"photo_key": "someone-elses.jpg"},
        {"user_id": "00000000-0000-0000-0000-000000000000"},
    ],
)
def test_bad_profile_fields_are_refused(
    api: TestClient, student: Tokens, body: dict[str, object]
) -> None:
    api.patch("/profile", json={"display_name": "Rafi"}, headers=bearer(student))
    assert api.patch("/profile", json=body, headers=bearer(student)).status_code == 422


# --- tags -----------------------------------------------------------------------------


def test_tags_are_added_and_removed(api: TestClient, student: Tokens) -> None:
    h = bearer(student)
    vocabulary = api.get("/tags", headers=h).json()
    assert {"slug": "chess", "label": "chess", "category": "interest"} in vocabulary
    assert all(t["category"] == "music" for t in api.get("/tags?category=music", headers=h).json())

    added = api.post("/profile/tags", json={"slug": "chess"}, headers=h)
    assert added.status_code == 201
    assert added.json() == {
        "slug": "chess",
        "label": "chess",
        "category": "interest",
        "source": "user",
    }
    assert api.post("/profile/tags", json={"slug": "CHESS"}, headers=h).status_code == 200

    api.patch("/profile", json={"display_name": "Rafi"}, headers=h)
    assert [t["slug"] for t in api.get("/profile", headers=h).json()["tags"]] == ["chess"]

    assert api.delete("/profile/tags/chess", headers=h).status_code == 204
    assert api.delete("/profile/tags/chess", headers=h).json() == {"detail": "tag_not_on_profile"}
    assert api.get("/profile", headers=h).json()["tags"] == []


def test_students_cannot_invent_tags(api: TestClient, student: Tokens) -> None:
    resp = api.post("/profile/tags", json={"slug": "my-religion"}, headers=bearer(student))
    assert resp.status_code == 422
    assert resp.json() == {"detail": "unknown_tag"}


def test_tag_count_is_limited(
    api: TestClient, student: Tokens, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(profiles, "MAX_TAGS", 2)
    h = bearer(student)
    for slug in ("chess", "cricket"):
        assert api.post("/profile/tags", json={"slug": slug}, headers=h).status_code == 201
    resp = api.post("/profile/tags", json={"slug": "poetry"}, headers=h)
    assert resp.json() == {"detail": "too_many_tags"}


# --- the other user ---------------------------------------------------------------------


def test_another_student_cannot_read_or_edit_a_profile(
    api: TestClient, sender: FakeSender, student: Tokens
) -> None:
    mine = bearer(student)
    api.patch("/profile", json={"display_name": "Rafi", "summary": "private-ish"}, headers=mine)
    api.post("/profile/tags", json={"slug": "chess"}, headers=mine)
    before = api.get("/profile", headers=mine).json()

    theirs = bearer(other_student(api, sender))
    # Reading: they see only their own (not yet created) profile, never Rafi's.
    assert api.get("/profile", headers=theirs).json() == {"detail": "profile_not_found"}
    # Editing: their PATCH creates their own profile and leaves Rafi's alone.
    resp = api.patch("/profile", json={"display_name": "Nadia"}, headers=theirs)
    assert resp.json()["display_name"] == "Nadia"
    assert resp.json()["tags"] == []
    # Removing Rafi's tag through their own account does nothing to Rafi.
    assert api.delete("/profile/tags/chess", headers=theirs).status_code == 404
    # Withdrawing their consent leaves Rafi's in place.
    assert api.delete("/consents/core", headers=theirs).status_code == 204

    assert api.get("/profile", headers=mine).json() == before
    assert api.get("/me", headers=mine).json()["consent_required"] is False


def test_no_route_takes_a_user_id(settings: object) -> None:
    from app.openapi import export_settings

    paths = create_app(export_settings()).openapi()["paths"]
    for path in paths:
        if path.startswith(("/profile", "/consents", "/tags", "/me")):
            assert "{" not in path or path in ("/profile/tags/{slug}", "/consents/{purpose}"), path
