"""Match scoring v1 (app/services/scoring.py) and the demo students: plain code, no
database."""

import uuid
from statistics import mean

import pytest

from app.models import Mode, TagCategory
from app.seed import STARTER_TAGS
from app.seed_demo import DEMO_DOMAIN, demo_students
from app.services.scoring import (
    DEFAULT_CONFIGS,
    EXPLORATION_REASON,
    TRAITS,
    Student,
    idf_table,
    idf_tables,
    personality_similarity,
    rank,
    score_pair,
    tfidf_cosine,
)

FRIENDS = DEFAULT_CONFIGS[Mode.FRIENDS]
STUDY = DEFAULT_CONFIGS[Mode.STUDY]
INTEREST = TagCategory.INTEREST


def student(interests: set[str] | None = None, **values: object) -> Student:
    tags = {INTEREST: frozenset(interests or set())}
    return Student(user_id=uuid.uuid4(), tags=tags, **values)  # type: ignore[arg-type]


# --- TF-IDF ------------------------------------------------------------------------------


def test_same_tags_score_one_and_no_tags_score_zero() -> None:
    idf = {"chess": 2.0, "pop": 1.0}
    assert tfidf_cosine(frozenset({"chess", "pop"}), frozenset({"chess", "pop"}), idf) == (
        pytest.approx(1.0)
    )
    assert tfidf_cosine(frozenset(), frozenset({"chess"}), idf) == 0.0
    assert tfidf_cosine(frozenset({"chess"}), frozenset({"pop"}), idf) == 0.0


def test_a_rare_shared_tag_counts_more_than_a_common_one() -> None:
    pool = [student({"pop"}) for _ in range(8)] + [student({"chess", "pop"}) for _ in range(2)]
    idf = idf_table(pool, [INTEREST])
    assert idf["chess"] > idf["pop"] > 0
    rare = tfidf_cosine(frozenset({"chess", "cricket"}), frozenset({"chess", "drawing"}), idf)
    common = tfidf_cosine(frozenset({"pop", "cricket"}), frozenset({"pop", "drawing"}), idf)
    assert rare > common


# --- personality -------------------------------------------------------------------------


def test_skipped_traits_are_left_out_never_counted_as_zero() -> None:
    weights = dict.fromkeys(TRAITS, 1.0)
    a = {"o": 18, "c": None, "e": 10, "a": None, "n": None}
    b = {"o": 18, "c": 4, "e": 10, "a": 20, "n": 4}
    assert personality_similarity(a, b, weights) == 1.0  # only o and e compared
    assert personality_similarity({}, b, weights) is None


def test_opposite_scores_are_least_similar() -> None:
    weights = dict.fromkeys(TRAITS, 1.0)
    low, high = dict.fromkeys(TRAITS, 4), dict.fromkeys(TRAITS, 20)
    assert personality_similarity(low, high, weights) == 0.0


def test_without_personality_the_other_weights_scale_up() -> None:
    a, b = student({"chess"}), student({"chess"})
    match = score_pair(a, b, FRIENDS, idf_tables([a, b]))
    assert "personality" not in match.parts
    assert sum(p["weight"] for p in match.parts.values()) == pytest.approx(1.0, abs=1e-3)
    assert 0 <= match.score <= 1


# --- reasons -----------------------------------------------------------------------------


def test_reasons_name_the_rarest_shared_tags_first() -> None:
    pool = [student({"pop"}) for _ in range(6)]
    a, b = student({"chess", "pop"}), student({"chess", "pop"})
    match = score_pair(a, b, FRIENDS, idf_tables([a, b, *pool]))
    assert match.reasons[0] == "You both like chess and pop"
    assert match.shared[0].slugs == ("chess", "pop")


def test_personality_reasons_never_mention_low_scores_or_neuroticism() -> None:
    worried = {"o": 6, "c": 6, "e": 6, "a": 6, "n": 20}
    a = student(big5=worried)
    b = student(big5=dict(worried))
    reasons = score_pair(a, b, FRIENDS, idf_tables([a, b])).reasons
    joined = " ".join(reasons).lower()
    for word in ("anxious", "worr", "neurotic", "low", "shy"):
        assert word not in joined
    assert reasons == ["Similar personalities, from the 20-question quiz"]


def test_both_high_on_a_trait_gives_a_friendly_reason() -> None:
    planner = {"o": 10, "c": 19, "e": 10, "a": 10, "n": 10}
    a, b = student(big5=planner), student(big5=dict(planner, c=18))
    reasons = score_pair(a, b, STUDY, idf_tables([a, b])).reasons
    assert "You both like to plan ahead and get things done" in reasons


# --- ranking -----------------------------------------------------------------------------


def test_rank_never_suggests_the_viewer_and_sorts_by_score() -> None:
    students = [s.as_student() for s in demo_students()]
    viewer = students[0]
    matches = rank(viewer, students, FRIENDS, limit=10, seed="t")
    assert viewer.user_id not in {m.candidate.user_id for m in matches}
    best = [m.score for m in matches if not m.is_exploration]
    assert best == sorted(best, reverse=True)
    assert len(matches) == 10


def test_one_in_ten_slots_explores_and_the_pick_is_repeatable() -> None:
    students = [s.as_student() for s in demo_students()]
    first = rank(students[0], students, FRIENDS, limit=10, seed="same")
    again = rank(students[0], students, FRIENDS, limit=10, seed="same")
    explored = [m for m in first if m.is_exploration]
    assert len(explored) == 1
    assert explored[0].reasons[0] == EXPLORATION_REASON
    assert [m.candidate.user_id for m in first] == [m.candidate.user_id for m in again]


def test_no_exploration_when_everyone_fits() -> None:
    students = [s.as_student() for s in demo_students()[:6]]
    assert not any(m.is_exploration for m in rank(students[0], students, FRIENDS, limit=10))


def test_same_archetype_ranks_higher_on_average() -> None:
    # The demo data has a story: students of one archetype should find each other.
    demo = demo_students()
    by_id = {s.user_id: s for s in demo}
    for mode in (Mode.FRIENDS, Mode.STUDY):
        same: list[float] = []
        other: list[float] = []
        for viewer in demo:
            for m in rank(
                viewer.as_student(), [s.as_student() for s in demo], DEFAULT_CONFIGS[mode], limit=29
            ):
                (
                    same if by_id[m.candidate.user_id].archetype == viewer.archetype else other
                ).append(m.score)
        assert mean(same) > mean(other) + 0.15, mode


# --- demo students -----------------------------------------------------------------------


def test_demo_students_are_fake_valid_and_the_same_every_time() -> None:
    first, again = demo_students(), demo_students()
    assert first == again
    assert len(first) == 30
    vocabulary = {slug for slugs in STARTER_TAGS.values() for slug in slugs}
    for s in first:
        # "demo." can never be a real AIUB address (those are 22-12345-1@...).
        assert s.email.startswith("demo.") and s.email.endswith(f"@{DEMO_DOMAIN}")
        assert all(4 <= s.big5[t] <= 20 for t in TRAITS)
        assert all(slugs <= vocabulary for slugs in s.tags.values())
        assert not {"early-bird", "night-owl"} <= s.tags[TagCategory.WORK_STYLE]
    assert len({s.email for s in first}) == 30
