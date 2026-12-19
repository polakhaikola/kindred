from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import University, User
from app.seed import PILOT_UNIVERSITIES, UniversitySeed, seed_universities


def test_pilot_university_is_aiub() -> None:
    assert [u.email_domain for u in PILOT_UNIVERSITIES] == ["student.aiub.edu"]


def test_seed_is_idempotent_and_updates_in_place(db_session: Session) -> None:
    seed = (
        UniversitySeed(name="Example University", email_domain="student.example.edu", city="Dhaka"),
    )
    seed_universities(db_session, seed)
    seed_universities(db_session, seed)
    renamed = (
        UniversitySeed(name="Example U", email_domain="STUDENT.example.edu", city="Chattogram"),
    )
    seed_universities(db_session, renamed)

    rows = db_session.scalars(
        select(University).where(University.email_domain == "student.example.edu")
    ).all()
    assert [(u.name, u.city) for u in rows] == [("Example U", "Chattogram")]


def test_seed_creates_no_users(db_session: Session) -> None:
    seed_universities(db_session, PILOT_UNIVERSITIES)
    assert db_session.scalar(select(func.count()).select_from(User)) == 0


def test_tag_seed_is_idempotent_and_lowercase(db_session: Session) -> None:
    from sqlalchemy import func, select

    from app.models import Tag
    from app.seed import STARTER_TAGS, seed_tags

    expected = seed_tags(db_session)
    seed_tags(db_session)
    assert db_session.scalar(select(func.count()).select_from(Tag)) == expected
    slugs = [s for group in STARTER_TAGS.values() for s in group]
    assert len(slugs) == len(set(slugs)), "no duplicate slugs"
    assert all(s == s.lower() and s.isascii() and " " not in s for s in slugs)
