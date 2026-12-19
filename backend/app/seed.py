"""Seed reference data: the pilot university, its student email domain, and the starter
tag vocabulary (day 13).

Run from backend/:  uv run python -m app.seed

Safe to run more than once: it inserts the university, or updates its name and city if
the email domain is already there, and adds missing tags. It creates no users or other
personal data.
"""

from dataclasses import dataclass

import structlog
from sqlalchemy import Engine
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.models import Tag, TagCategory, University


@dataclass(frozen=True)
class UniversitySeed:
    name: str
    email_domain: str
    city: str


PILOT_UNIVERSITIES = (
    UniversitySeed(
        name="American International University-Bangladesh (AIUB)",
        email_domain="student.aiub.edu",
        city="Dhaka",
    ),
)


# Students pick tags from this list; they cannot invent their own. Nothing about
# orientation, religion, health or politics (security plan). Slugs are lowercase ASCII;
# the app shows them as words ("web-development" -> "Web development").
STARTER_TAGS: dict[TagCategory, tuple[str, ...]] = {
    TagCategory.INTEREST: (
        "badminton", "chess", "coding", "cooking", "cricket", "debating", "drawing",
        "football", "gaming", "photography", "poetry", "reading", "robotics", "travel",
        "volunteering", "web-development",
    ),
    TagCategory.MUSIC: (
        "band-music", "bangla-rock", "classical", "hip-hop", "lo-fi", "pop", "rabindra-sangeet",
    ),
    TagCategory.FILM: ("anime", "bangla-natok", "documentaries", "k-drama", "marvel", "thrillers"),
    TagCategory.WORK_STYLE: (
        "early-bird", "night-owl", "quiet-study", "group-study", "planner", "last-minute",
    ),
    TagCategory.GOAL: (
        "make-friends", "study-partner", "exam-prep", "project-team", "learn-a-skill",
    ),
}  # fmt: skip


def seed_tags(session: Session, tags: dict[TagCategory, tuple[str, ...]] = STARTER_TAGS) -> int:
    """Insert tags that are missing; existing tags are left alone. Returns how many there
    are in the list."""
    rows = [{"slug": slug, "category": cat} for cat, slugs in tags.items() for slug in slugs]
    session.execute(insert(Tag).values(rows).on_conflict_do_nothing(index_elements=[Tag.slug]))
    session.commit()
    return len(rows)


def seed_universities(session: Session, universities: tuple[UniversitySeed, ...]) -> int:
    """Insert or update each university by email domain. Returns how many were written."""
    for uni in universities:
        stmt = insert(University).values(
            name=uni.name, email_domain=uni.email_domain.lower(), city=uni.city
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=[University.email_domain],
            set_={"name": stmt.excluded.name, "city": stmt.excluded.city},
        )
        session.execute(stmt)
    session.commit()
    return len(universities)


def run(engine: Engine) -> int:
    with Session(engine) as session:
        count = seed_universities(session, PILOT_UNIVERSITIES)
        seed_tags(session)
        return count


def main() -> None:
    from app.core.db import get_engine

    configure_logging(get_settings())
    count = run(get_engine())
    structlog.get_logger(__name__).info(
        "seed_done",
        universities=count,
        domains=[u.email_domain for u in PILOT_UNIVERSITIES],
        tags=sum(len(slugs) for slugs in STARTER_TAGS.values()),
    )


if __name__ == "__main__":
    main()
