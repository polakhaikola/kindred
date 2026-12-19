"""GET /matches with the demo students, the stored suggestions, and the "other user"
cases: only your own suggestions, never yourself, never someone who is not eligible."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    ConsentPurpose,
    MatchSuggestion,
    Mode,
    Profile,
    ScoringConfig,
    University,
    User,
    UserMode,
    UserStatus,
)
from app.seed import PILOT_UNIVERSITIES, seed_scoring_configs, seed_tags, seed_universities
from app.seed_demo import DEMO_DOMAIN, demo_students, remove_demo_students, seed_demo_students
from app.services import consents
from tests.api_fixtures import MakeApi
from tests.test_auth_tokens_api import Tokens, bearer
from tests.test_profile_api import give_core_consent, student  # noqa: F401 (fixture)

DEMO_CODE = "482913"
DEMO = demo_students()
RUMANA, TANVIR = DEMO[0].email, DEMO[1].email


@pytest.fixture
def demo_api(make_api: MakeApi, db_session: Session) -> TestClient:
    seed_universities(db_session, PILOT_UNIVERSITIES)
    seed_tags(db_session)
    seed_scoring_configs(db_session)
    seed_demo_students(db_session)
    return make_api(demo_mode=True, demo_code=SecretStr(DEMO_CODE), demo_email_domain=DEMO_DOMAIN)


def sign_in_demo(api: TestClient, email: str) -> Tokens:
    resp = api.post("/auth/verify", json={"email": email, "code": DEMO_CODE})
    assert resp.status_code == 200, resp.text
    tokens: Tokens = resp.json()
    return tokens


def user_named(session: Session, email: str) -> User:
    return session.scalars(select(User).where(User.email == email)).one()


def switch_off(session: Session, email: str, mode: Mode = Mode.FRIENDS) -> None:
    session.get_one(UserMode, (user_named(session, email).id, mode)).enabled = False
    session.flush()


def matches(api: TestClient, tokens: Tokens, mode: str = "friends") -> list[dict[str, Any]]:
    resp = api.get("/matches", params={"mode": mode}, headers=bearer(tokens))
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["mode"] == mode and body["mode_enabled"] is True
    found: list[dict[str, Any]] = body["matches"]
    return found


def test_a_demo_student_gets_ten_explained_matches(
    demo_api: TestClient, db_session: Session
) -> None:
    found = matches(demo_api, sign_in_demo(demo_api, RUMANA))
    assert len(found) == 10
    assert sum(1 for m in found if m["is_exploration"]) == 1
    best = [m["score"] for m in found if not m["is_exploration"]]
    assert best == sorted(best, reverse=True)
    for m in found:
        assert m["display_name"] != DEMO[0].display_name
        assert m["reasons"] and all(isinstance(r, str) for r in m["reasons"])
        assert 0 <= m["score"] <= 100
    # Stored with the parts that explain the score and the config that made it.
    rows = db_session.scalars(select(MatchSuggestion)).all()
    assert len(rows) == 10
    config = db_session.get_one(ScoringConfig, rows[0].config_id)
    assert config.version == "friends-v1" and config.active
    assert {"interests", "taste", "department", "shared"} <= rows[0].score_parts.keys()
    assert rows[0].score_parts["interests"].keys() == {"similarity", "weight", "contribution"}


def test_cards_never_show_emails_or_personality_scores(demo_api: TestClient) -> None:
    resp = demo_api.get("/matches", headers=bearer(sign_in_demo(demo_api, RUMANA)))
    text = resp.text
    assert "@" not in text and "demo." not in text
    assert "big5" not in text and "similarity" not in text


def test_matches_are_kept_for_the_day(demo_api: TestClient, db_session: Session) -> None:
    tokens = sign_in_demo(demo_api, RUMANA)
    first = matches(demo_api, tokens)
    again = matches(demo_api, tokens)
    assert [m["id"] for m in first] == [m["id"] for m in again]
    assert db_session.scalar(select(func.count()).select_from(MatchSuggestion)) == 10


def test_study_mode_uses_its_own_config(demo_api: TestClient, db_session: Session) -> None:
    tokens = sign_in_demo(demo_api, RUMANA)
    matches(demo_api, tokens, "study")
    row = db_session.scalars(select(MatchSuggestion)).first()
    assert row is not None and row.mode == Mode.STUDY
    assert db_session.get_one(ScoringConfig, row.config_id).version == "study-v1"


def test_dating_is_not_offered_here(demo_api: TestClient) -> None:
    tokens = sign_in_demo(demo_api, RUMANA)
    resp = demo_api.get("/matches", params={"mode": "dating"}, headers=bearer(tokens))
    assert resp.status_code == 422


def test_changing_your_tags_makes_new_matches(demo_api: TestClient, db_session: Session) -> None:
    tokens = sign_in_demo(demo_api, RUMANA)
    matches(demo_api, tokens)
    resp = demo_api.post("/profile/tags", json={"slug": "poetry"}, headers=bearer(tokens))
    assert resp.status_code in (200, 201)
    matches(demo_api, tokens)
    assert db_session.scalar(select(func.count()).select_from(MatchSuggestion)) == 20


def test_matches_need_consent_and_a_profile(demo_api: TestClient, db_session: Session) -> None:
    newcomer = sign_in_demo(demo_api, f"demo.newcomer@{DEMO_DOMAIN}")
    assert demo_api.get("/matches", headers=bearer(newcomer)).status_code == 403
    give_core_consent(demo_api, newcomer)
    resp = demo_api.get("/matches", headers=bearer(newcomer))
    assert resp.status_code == 404 and resp.json()["detail"] == "profile_not_found"
    assert demo_api.get("/matches").status_code == 401


def test_a_mode_switched_off_shows_no_matches(demo_api: TestClient, db_session: Session) -> None:
    tokens = sign_in_demo(demo_api, RUMANA)
    switch_off(db_session, RUMANA)
    resp = demo_api.get("/matches", headers=bearer(tokens))
    assert resp.json() == {"mode": "friends", "mode_enabled": False, "matches": []}


# --- the other user ----------------------------------------------------------------------


def test_each_student_sees_only_their_own_suggestions(
    demo_api: TestClient, db_session: Session
) -> None:
    rumana, tanvir = sign_in_demo(demo_api, RUMANA), sign_in_demo(demo_api, TANVIR)
    hers = {m["id"] for m in matches(demo_api, rumana)}
    his = {m["id"] for m in matches(demo_api, tanvir)}
    assert hers.isdisjoint(his)
    rumana_id = user_named(db_session, RUMANA).id
    for row in db_session.scalars(select(MatchSuggestion).where(MatchSuggestion.id.in_(hers))):
        assert row.user_id == rumana_id
        assert row.candidate_id != rumana_id


def test_only_eligible_students_are_suggested(demo_api: TestClient, db_session: Session) -> None:
    # Everyone but Rumana and these three is eligible; she sees everyone else at most once.
    withdrawn, suspended, switched_off = DEMO[5], DEMO[10], DEMO[15]
    consents.withdraw(db_session, user_named(db_session, withdrawn.email), ConsentPurpose.CORE)
    user_named(db_session, suspended.email).status = UserStatus.SUSPENDED
    switch_off(db_session, switched_off.email)
    tokens = sign_in_demo(demo_api, RUMANA)
    names = {m["display_name"] for m in matches(demo_api, tokens)}
    assert names.isdisjoint(
        {withdrawn.display_name, suspended.display_name, switched_off.display_name}
    )
    # Not enough to prove it with ten cards: check the stored candidates too.
    ids = {r.candidate_id for r in db_session.scalars(select(MatchSuggestion))}
    excluded = {user_named(db_session, s.email).id for s in (withdrawn, suspended, switched_off)}
    assert ids.isdisjoint(excluded)


def test_students_at_another_university_are_never_suggested(
    demo_api: TestClient,
    db_session: Session,
    student: Tokens,  # noqa: F811
) -> None:
    # "student" is Rafi at the example university, with consent and a profile.
    resp = demo_api.patch("/profile", json={"display_name": "Rafi"}, headers=bearer(student))
    assert resp.status_code == 200
    rafi = db_session.scalars(select(Profile).where(Profile.display_name == "Rafi")).one()
    matches(demo_api, sign_in_demo(demo_api, RUMANA))
    candidates = {r.candidate_id for r in db_session.scalars(select(MatchSuggestion))}
    assert rafi.user_id not in candidates
    # And Rafi, alone at his university, has nobody to match yet.
    assert matches(demo_api, student) == []


# --- seeding -----------------------------------------------------------------------------


def test_demo_seed_is_repeatable_and_removable(demo_api: TestClient, db_session: Session) -> None:
    domain = (
        select(func.count())
        .select_from(User)
        .join(University)
        .where(University.email_domain == DEMO_DOMAIN)
    )
    assert db_session.scalar(domain) == 30
    seed_demo_students(db_session)
    assert db_session.scalar(domain) == 30
    assert remove_demo_students(db_session) == 30
    assert db_session.scalar(domain) == 0


def test_scoring_config_seed_keeps_an_active_config(db_session: Session) -> None:
    assert seed_scoring_configs(db_session) == 2
    assert seed_scoring_configs(db_session) == 0
    rows = db_session.scalars(select(ScoringConfig).where(ScoringConfig.active)).all()
    assert sorted(r.version for r in rows) == ["friends-v1", "study-v1"]
