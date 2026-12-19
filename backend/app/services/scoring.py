"""Match scoring v1: plain, explainable code with no database and no LLM.

How two students are compared, per mode (friends, study):

- **interests**, **taste** (music and film), **study_style** (work style) and **goals**:
  TF-IDF cosine similarity over the tags each student picked. Rare tags weigh more than
  common ones, so two chess players are a stronger signal than two people who like pop.
- **personality**: Big Five similarity from the Mini-IPIP scores (4 to 20 per trait):
  1 - |a - b| / 16 per trait, averaged with per-mode trait weights. Only traits both
  students answered count; skipped means unknown, never zero (CLAUDE.md). With no shared
  trait, the part is left out and the other weights are scaled up.
- **department**: same department, and a bonus for the same or a nearby year.

The score is the weighted sum of the parts (0 to 1). The weights come from the active
scoring_configs row for the mode (versioned, so old suggestions keep their config), and
DEFAULT_CONFIGS below are the v1 values the seed writes. Every suggestion stores its part
scores (score_parts) and up to three "why you match" reasons built from the strongest
parts.

The tracker moves interests to embeddings in pgvector after day 30; TF-IDF needs no
model or API and is easy to explain, so it is the v1 baseline.
"""

import math
import random
import uuid
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.models import Mode, TagCategory

TRAITS = ("o", "c", "e", "a", "n")
TRAIT_RANGE = 16  # Mini-IPIP: each trait scores 4 to 20

# Which tag categories feed which part.
TAG_PARTS: dict[str, tuple[TagCategory, ...]] = {
    "interests": (TagCategory.INTEREST,),
    "taste": (TagCategory.MUSIC, TagCategory.FILM),
    "study_style": (TagCategory.WORK_STYLE,),
    "goals": (TagCategory.GOAL,),
}
PARTS = (*TAG_PARTS, "personality", "department")


@dataclass(frozen=True)
class ModeConfig:
    version: str
    parts: Mapping[str, float]  # weight per part; they need not add up to 1
    traits: Mapping[str, float]  # weight per Big Five trait inside "personality"
    exploration_rate: float

    def as_weights(self) -> dict[str, Any]:
        """The JSON stored in scoring_configs.weights."""
        return {"parts": dict(self.parts), "traits": dict(self.traits)}

    @classmethod
    def from_row(cls, version: str, weights: Mapping[str, Any], rate: float) -> "ModeConfig":
        return cls(version, dict(weights["parts"]), dict(weights["traits"]), rate)


# v1 weights, a starting point to retune from feedback_events (draft; docs/matching.ipynb).
# Friends: shared interests and taste lead; personality similarity counts, most of all
# openness, extraversion and agreeableness. Study: study style and conscientiousness lead,
# and the same department matters.
DEFAULT_CONFIGS: dict[Mode, ModeConfig] = {
    Mode.FRIENDS: ModeConfig(
        version="friends-v1",
        parts={
            "interests": 0.35,
            "taste": 0.20,
            "personality": 0.25,
            "study_style": 0.05,
            "goals": 0.05,
            "department": 0.10,
        },
        traits={"o": 1.0, "c": 0.5, "e": 1.0, "a": 1.0, "n": 0.5},
        exploration_rate=0.10,
    ),
    Mode.STUDY: ModeConfig(
        version="study-v1",
        parts={
            "interests": 0.10,
            "taste": 0.05,
            "personality": 0.25,
            "study_style": 0.25,
            "goals": 0.15,
            "department": 0.20,
        },
        traits={"o": 0.5, "c": 1.5, "e": 0.5, "a": 1.0, "n": 0.5},
        exploration_rate=0.10,
    ),
}


@dataclass(frozen=True)
class Student:
    """What scoring needs about one student. No email or other identifiers."""

    user_id: uuid.UUID
    department: str | None = None
    year_of_study: int | None = None
    big5: Mapping[str, int | None] = field(default_factory=dict)  # "o".."n", 4 to 20
    tags: Mapping[TagCategory, frozenset[str]] = field(default_factory=dict)

    def tags_in(self, categories: Iterable[TagCategory]) -> frozenset[str]:
        out: set[str] = set()
        for cat in categories:
            out |= self.tags.get(cat, frozenset())
        return frozenset(out)


@dataclass(frozen=True)
class Shared:
    """Tags both students have, for the card ("Interests: Chess, Photography")."""

    part: str
    slugs: tuple[str, ...]  # rarest first


@dataclass(frozen=True)
class Match:
    candidate: Student
    score: float  # 0 to 1
    parts: dict[str, dict[str, float]]  # part -> similarity, weight (scaled), contribution
    reasons: list[str]
    shared: list[Shared]
    is_exploration: bool = False

    def score_parts(self) -> dict[str, Any]:
        """The JSON stored in match_suggestions.score_parts."""
        return {name: dict(values) for name, values in self.parts.items()}


# --- TF-IDF --------------------------------------------------------------------------


def idf_table(pool: Sequence[Student], categories: Iterable[TagCategory]) -> dict[str, float]:
    """Smoothed inverse document frequency of each tag across the pool:
    ln((1 + N) / (1 + df)) + 1, as in scikit-learn, so a tag everyone has still counts a
    little and no weight is ever zero."""
    cats = tuple(categories)
    df: dict[str, int] = {}
    for s in pool:
        for slug in s.tags_in(cats):
            df[slug] = df.get(slug, 0) + 1
    n = len(pool)
    return {slug: math.log((1 + n) / (1 + d)) + 1 for slug, d in df.items()}


def tfidf_cosine(a: frozenset[str], b: frozenset[str], idf: Mapping[str, float]) -> float:
    """Cosine similarity of two binary tag sets weighted by IDF. 0 when either is empty."""
    if not a or not b:
        return 0.0
    dot = sum(idf.get(t, 1.0) ** 2 for t in a & b)
    norm_a = math.sqrt(sum(idf.get(t, 1.0) ** 2 for t in a))
    norm_b = math.sqrt(sum(idf.get(t, 1.0) ** 2 for t in b))
    return dot / (norm_a * norm_b)


# --- the other parts -----------------------------------------------------------------


def personality_similarity(
    a: Mapping[str, int | None], b: Mapping[str, int | None], weights: Mapping[str, float]
) -> float | None:
    """Weighted Big Five similarity over the traits both answered, or None if none."""
    total = weight_sum = 0.0
    for t in TRAITS:
        x, y, w = a.get(t), b.get(t), weights.get(t, 0.0)
        if x is None or y is None or w <= 0:
            continue
        total += w * (1 - abs(x - y) / TRAIT_RANGE)
        weight_sum += w
    return total / weight_sum if weight_sum else None


def department_similarity(a: Student, b: Student) -> float:
    if not a.department or not b.department:
        return 0.0
    if a.department.casefold() != b.department.casefold():
        return 0.0
    if a.year_of_study is None or b.year_of_study is None:
        return 0.7
    gap = abs(a.year_of_study - b.year_of_study)
    return 1.0 if gap == 0 else 0.85 if gap == 1 else 0.7


# --- reasons -------------------------------------------------------------------------

LABELS = {
    "lo-fi": "lo-fi",
    "k-drama": "K-drama",
    "hip-hop": "hip-hop",
    "rabindra-sangeet": "Rabindra Sangeet",
    "bangla-natok": "Bangla natok",
    "bangla-rock": "Bangla rock",
    "band-music": "band music",
    "marvel": "Marvel",
    "web-development": "web development",
    "make-friends": "new friends",
    "study-partner": "a study partner",
    "project-team": "a project team",
    "learn-a-skill": "a new skill",
    "night-owl": "late nights",
    "early-bird": "early mornings",
    "last-minute": "last-minute sprints",
    "planner": "planning ahead",
}


def label(slug: str) -> str:
    """A tag as words ("web-development" -> "web development"), until tags get display
    labels of their own (decisions, day 13)."""
    return LABELS.get(slug, slug.replace("-", " "))


def _join(words: Sequence[str]) -> str:
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}"


# Shown only when both students score high on the trait (16+ of 20). Never neuroticism,
# and never a low score: a reason must read as a compliment to both people.
TRAIT_REASONS = {
    "o": "You're both curious and up for new ideas",
    "c": "You both like to plan ahead and get things done",
    "e": "You both get energy from being around people",
    "a": "You're both easygoing and kind to work with",
}
HIGH_TRAIT = 16


def _reason(part: str, a: Student, b: Student, shared: Mapping[str, Shared]) -> str | None:
    if part in shared:
        words = [label(s) for s in shared[part].slugs[:3]]
        if part == "interests":
            return f"You both like {_join(words)}"
        if part == "taste":
            return f"Same taste in {_join(words)}"
        if part == "goals":
            return f"Both looking for {_join(words)}"
        return f"Same study habits: {_join(words)}"
    if part == "personality":
        for t in ("c", "o", "e", "a"):
            x, y = a.big5.get(t), b.big5.get(t)
            if x is not None and y is not None and min(x, y) >= HIGH_TRAIT:
                return TRAIT_REASONS[t]
        return None  # the generic line is added last, if there is room (score_pair)
    if part == "department" and b.department:
        same_year = a.year_of_study is not None and a.year_of_study == b.year_of_study
        return f"Both in {b.department}" + (f", year {b.year_of_study}" if same_year else "")
    return None


GENERIC_PERSONALITY_REASON = "Similar personalities, from the 20-question quiz"
GENERIC_PERSONALITY_MIN = 0.85
EXPLORATION_REASON = "Someone a little different, to widen your circle"


# --- scoring -------------------------------------------------------------------------


def score_pair(
    viewer: Student,
    candidate: Student,
    config: ModeConfig,
    idf: Mapping[str, Mapping[str, float]],
) -> Match:
    """Score one candidate for the viewer. idf: one table per tag part (idf_tables)."""
    sims: dict[str, float] = {}
    shared: dict[str, Shared] = {}
    for part, cats in TAG_PARTS.items():
        mine, theirs = viewer.tags_in(cats), candidate.tags_in(cats)
        sims[part] = tfidf_cosine(mine, theirs, idf[part])
        common = mine & theirs
        if common:
            table = idf[part]
            slugs = sorted(common, key=lambda t: (-table.get(t, 1.0), t))
            shared[part] = Shared(part, tuple(slugs))
    personality = personality_similarity(viewer.big5, candidate.big5, config.traits)
    if personality is not None:
        sims["personality"] = personality
    sims["department"] = department_similarity(viewer, candidate)

    # Leave out parts with no weight or no data, and scale the rest back up to 1.
    weights = {p: config.parts.get(p, 0.0) for p in sims if config.parts.get(p, 0.0) > 0}
    total = sum(weights.values())
    parts = {
        p: {
            "similarity": round(sims[p], 4),
            "weight": round(w / total, 4),
            "contribution": round(sims[p] * w / total, 4),
        }
        for p, w in weights.items()
    }
    score = sum(v["contribution"] for v in parts.values())

    reasons: list[str] = []
    for part in sorted(parts, key=lambda p: -parts[p]["contribution"]):
        if parts[part]["similarity"] < 0.5 and part not in shared:
            continue
        reason = _reason(part, viewer, candidate, shared)
        if reason and reason not in reasons:
            reasons.append(reason)
        if len(reasons) == 3:
            break
    # Concrete reasons first; "similar personalities" only fills a free slot.
    if (
        len(reasons) < 3
        and parts.get("personality", {}).get("similarity", 0) >= GENERIC_PERSONALITY_MIN
        and GENERIC_PERSONALITY_REASON not in reasons
    ):
        reasons.append(GENERIC_PERSONALITY_REASON)
    order = {p: i for i, p in enumerate(TAG_PARTS)}
    return Match(
        candidate=candidate,
        score=round(score, 4),
        parts=parts,
        reasons=reasons,
        shared=sorted(shared.values(), key=lambda s: order[s.part]),
    )


def idf_tables(pool: Sequence[Student]) -> dict[str, dict[str, float]]:
    return {part: idf_table(pool, cats) for part, cats in TAG_PARTS.items()}


def rank(
    viewer: Student,
    candidates: Sequence[Student],
    config: ModeConfig,
    limit: int = 10,
    seed: str | None = None,
) -> list[Match]:
    """The viewer's best matches, highest first, with a share of exploration picks.

    exploration_rate of the slots (rounded; none for a pool no bigger than the limit) go
    to someone from outside the top scores, chosen at random, so the feed is not only more
    of the same and feedback covers more kinds of pairs. seed makes the pick repeatable
    (the API uses the viewer and the day).
    """
    others = [c for c in candidates if c.user_id != viewer.user_id]
    tables = idf_tables([viewer, *others])
    scored = sorted(
        (score_pair(viewer, c, config, tables) for c in others),
        key=lambda m: (-m.score, str(m.candidate.user_id)),
    )
    explore = round(limit * config.exploration_rate) if len(scored) > limit else 0
    top = scored[: limit - explore]
    rest = scored[limit - explore :]
    picks = random.Random(seed).sample(rest, min(explore, len(rest)))  # noqa: S311 (not security)
    explored = [
        Match(
            candidate=m.candidate,
            score=m.score,
            parts=m.parts,
            reasons=[EXPLORATION_REASON, *m.reasons][:3],
            shared=m.shared,
            is_exploration=True,
        )
        for m in picks
    ]
    return top + explored
