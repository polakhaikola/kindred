"""About 30 made-up AIUB students for demos and for explaining matching.

Run from backend/:  uv run python -m app.seed_demo            (add or refresh them)
                    uv run python -m app.seed_demo --remove   (delete them)

Staging's start script runs it on every start; it does nothing unless DEMO_MODE is on,
and it refuses to run in production. Everything here is fake (CLAUDE.md rule 8): the
addresses start with "demo." so they can never be a real AIUB address (those look like
22-12345-1@student.aiub.edu), and the names, scores and tags are generated.

The students come from five archetypes (coder, artsy, sporty, planner, chill), each with
typical tags and Big Five means plus random noise, so matches have a story to tell: two
night-owl coders match for study, two artsy students for friends. Generation is seeded,
so every run makes the same people.
"""

import random
import sys
import uuid
from dataclasses import dataclass

import structlog
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.models import (
    ConsentPurpose,
    Mode,
    Profile,
    ProfileTag,
    Tag,
    TagCategory,
    TagSource,
    University,
    User,
    UserMode,
)
from app.services import consents
from app.services.scoring import TRAITS, Student

DEMO_DOMAIN = "student.aiub.edu"
DEMO_PREFIX = "demo."
SEED = 20261219
# Fixed namespace, so each demo student has the same id in the notebook on every run.
_NAMESPACE = uuid.UUID("6f1c8a52-3c7e-4f0b-9a57-6b9a1e0d2c41")


@dataclass(frozen=True)
class Archetype:
    key: str
    summary: str
    departments: tuple[str, ...]
    interests: tuple[str, ...]
    music: tuple[str, ...]
    film: tuple[str, ...]
    work_style: tuple[str, ...]
    goals: tuple[str, ...]
    big5: dict[str, int]  # means, 4 to 20


ARCHETYPES = (
    Archetype(
        key="coder",
        summary="Builds side projects late at night and likes debugging with a friend.",
        departments=("CSE", "CSE", "EEE"),
        interests=("coding", "web-development", "robotics", "gaming", "chess"),
        music=("lo-fi", "hip-hop", "band-music"),
        film=("anime", "marvel", "thrillers"),
        work_style=("night-owl", "group-study"),
        goals=("project-team", "study-partner", "learn-a-skill"),
        big5={"o": 15, "c": 11, "e": 9, "a": 13, "n": 11},
    ),
    Archetype(
        key="artsy",
        summary="Sketchbook in the bag, always looking for a quiet corner and good light.",
        departments=("Architecture", "English", "Architecture"),
        interests=("drawing", "photography", "poetry", "reading", "travel"),
        music=("rabindra-sangeet", "classical", "band-music"),
        film=("documentaries", "bangla-natok", "k-drama"),
        work_style=("quiet-study", "early-bird"),
        goals=("make-friends", "learn-a-skill"),
        big5={"o": 18, "c": 12, "e": 10, "a": 15, "n": 12},
    ),
    Archetype(
        key="sporty",
        summary="Plays cricket after class and knows everyone in the canteen.",
        departments=("BBA", "Economics", "BBA"),
        interests=("cricket", "football", "badminton", "travel", "volunteering"),
        music=("pop", "bangla-rock", "hip-hop"),
        film=("marvel", "thrillers"),
        work_style=("group-study", "last-minute"),
        goals=("make-friends", "project-team"),
        big5={"o": 12, "c": 10, "e": 17, "a": 14, "n": 9},
    ),
    Archetype(
        key="planner",
        summary="Colour-coded notes, exam plan made in week one, happy to share it.",
        departments=("EEE", "CSE", "BBA"),
        interests=("debating", "reading", "chess", "volunteering", "coding"),
        music=("classical", "lo-fi", "pop"),
        film=("documentaries", "thrillers", "k-drama"),
        work_style=("planner", "early-bird", "quiet-study"),
        goals=("exam-prep", "study-partner"),
        big5={"o": 13, "c": 18, "e": 12, "a": 13, "n": 10},
    ),
    Archetype(
        key="chill",
        summary="Cooks for friends, binges K-dramas, studies best the night before.",
        departments=("English", "Pharmacy", "CSE"),
        interests=("cooking", "gaming", "photography", "travel"),
        music=("pop", "lo-fi", "band-music"),
        film=("k-drama", "anime", "bangla-natok"),
        work_style=("night-owl", "last-minute", "group-study"),
        goals=("make-friends", "learn-a-skill"),
        big5={"o": 14, "c": 9, "e": 13, "a": 16, "n": 13},
    ),
)

# (address handle, display name). Some names are in Bangla on purpose (day 14).
NAMES = (
    ("rumana", "রুমানা"), ("tanvir", "Tanvir"), ("farhana", "Farhana"), ("arif", "Arif"),
    ("nusrat", "নুসরাত"), ("sabbir", "Sabbir"), ("mithila", "Mithila"), ("rafsan", "Rafsan"),
    ("tasnim", "Tasnim"), ("imran", "ইমরান"), ("jarin", "Jarin"), ("fahim", "Fahim"),
    ("sumaiya", "Sumaiya"), ("rakib", "Rakib"), ("anika", "অনিকা"), ("shuvo", "Shuvo"),
    ("lamia", "Lamia"), ("tahmid", "Tahmid"), ("orpita", "Orpita"), ("nafis", "Nafis"),
    ("sadia", "সাদিয়া"), ("mahir", "Mahir"), ("priya", "Priya"), ("zahin", "Zahin"),
    ("ishrat", "Ishrat"), ("asif", "আসিফ"), ("maliha", "Maliha"), ("siam", "Siam"),
    ("tanjila", "Tanjila"), ("ayon", "Ayon"),
)  # fmt: skip

EXTRA_INTERESTS = ("badminton", "cooking", "photography", "reading", "travel", "gaming")


@dataclass(frozen=True)
class DemoStudent:
    handle: str
    display_name: str
    archetype: str
    department: str
    year_of_study: int
    summary: str
    big5: dict[str, int]
    tags: dict[TagCategory, frozenset[str]]

    @property
    def email(self) -> str:
        return f"{DEMO_PREFIX}{self.handle}@{DEMO_DOMAIN}"

    @property
    def user_id(self) -> uuid.UUID:
        """A stable id for notebooks and tests; the database assigns its own."""
        return uuid.uuid5(_NAMESPACE, self.handle)

    def as_student(self) -> Student:
        return Student(
            user_id=self.user_id,
            department=self.department,
            year_of_study=self.year_of_study,
            big5=dict(self.big5),
            tags=dict(self.tags),
        )


def _clip(value: float) -> int:
    return max(4, min(20, round(value)))


def demo_students() -> list[DemoStudent]:
    """The same 30 students on every call: six per archetype."""
    rng = random.Random(SEED)  # noqa: S311 (fake data, not security)
    out = []
    for i, (handle, name) in enumerate(NAMES):
        arch = ARCHETYPES[i % len(ARCHETYPES)]
        interests = set(rng.sample(arch.interests, 3))
        if rng.random() < 0.6:
            interests.add(rng.choice(EXTRA_INTERESTS))
        work = set(rng.sample(arch.work_style, 2))
        tags = {
            TagCategory.INTEREST: frozenset(interests),
            TagCategory.MUSIC: frozenset(rng.sample(arch.music, 2)),
            TagCategory.FILM: frozenset(rng.sample(arch.film, 2)),
            TagCategory.WORK_STYLE: frozenset(work),
            TagCategory.GOAL: frozenset(rng.sample(arch.goals, min(2, len(arch.goals)))),
        }
        big5 = {t: _clip(rng.gauss(arch.big5[t], 2.0)) for t in TRAITS}
        out.append(
            DemoStudent(
                handle=handle,
                display_name=name,
                archetype=arch.key,
                department=rng.choice(arch.departments),
                year_of_study=rng.randint(1, 4),
                summary=arch.summary,
                big5=big5,
                tags=tags,
            )
        )
    return out


def seed_demo_students(session: Session) -> int:
    """Add or refresh every demo student: account, profile, tags, core consent (18+) and
    the friends and study modes. Returns how many. Edits made to them are reset."""
    university = session.scalars(
        select(University).where(University.email_domain == DEMO_DOMAIN)
    ).one()
    tag_ids = {slug: tag_id for slug, tag_id in session.execute(select(Tag.slug, Tag.id))}
    students = demo_students()
    for s in students:
        session.execute(
            insert(User)
            .values(university_id=university.id, email=s.email)
            .on_conflict_do_nothing(index_elements=[User.email])
        )
        user = session.scalars(select(User).where(User.email == s.email)).one()
        profile = session.get(Profile, user.id) or Profile(user_id=user.id)
        profile.display_name = s.display_name
        profile.department = s.department
        profile.year_of_study = s.year_of_study
        profile.summary = s.summary
        for t in TRAITS:
            setattr(profile, f"big5_{t}", s.big5[t])
        session.add(profile)
        session.flush()

        session.execute(delete(ProfileTag).where(ProfileTag.user_id == user.id))
        rows = [
            {"user_id": user.id, "tag_id": tag_ids[slug], "source": TagSource.USER}
            for slugs in s.tags.values()
            for slug in slugs
        ]
        session.execute(insert(ProfileTag).values(rows))
        consents.grant(
            session,
            user,
            ConsentPurpose.CORE,
            consents.CURRENT_POLICY_VERSION,
            confirmed_18_plus=True,
        )
        for mode in (Mode.FRIENDS, Mode.STUDY):
            stmt = insert(UserMode).values(user_id=user.id, mode=mode, enabled=True)
            session.execute(
                stmt.on_conflict_do_update(
                    index_elements=[UserMode.user_id, UserMode.mode], set_={"enabled": True}
                )
            )
    session.commit()
    return len(students)


def remove_demo_students(session: Session) -> int:
    emails = [s.email for s in demo_students()]
    result = session.execute(delete(User).where(User.email.in_(emails)))
    session.commit()
    return int(getattr(result, "rowcount", 0))


def main(argv: list[str]) -> int:
    from app.core.db import get_engine

    settings = get_settings()
    configure_logging(settings)
    log = structlog.get_logger(__name__)
    if settings.app_env == "production":
        # Exit 0 so the production start script carries on; nothing is written.
        log.warning("demo_seed_refused", reason="production")
        return 0
    with Session(get_engine()) as session:
        if "--remove" in argv:
            log.info("demo_students_removed", count=remove_demo_students(session))
            return 0
        if not settings.demo_mode:
            log.info("demo_seed_skipped", reason="DEMO_MODE is off")
            return 0
        log.info("demo_students_seeded", count=seed_demo_students(session))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
