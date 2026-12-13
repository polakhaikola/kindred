"""Seed reference data: the pilot university and its student email domain.

Run from backend/:  uv run python -m app.seed

Safe to run more than once: it inserts the university, or updates its name and city if
the email domain is already there. It creates no users or other personal data.
"""

from dataclasses import dataclass

import structlog
from sqlalchemy import Engine
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.models import University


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
        return seed_universities(session, PILOT_UNIVERSITIES)


def main() -> None:
    from app.core.db import get_engine

    configure_logging(get_settings())
    count = run(get_engine())
    structlog.get_logger(__name__).info(
        "seed_done",
        universities=count,
        domains=[u.email_domain for u in PILOT_UNIVERSITIES],
    )


if __name__ == "__main__":
    main()
