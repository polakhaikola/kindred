"""Masking before anything goes to the LLM (day 19; CLAUDE.md rule 3).

The LLM only ever sees one student's answers, with their name, email and any identifiers
replaced by placeholders. Two passes:

1. Known values for this student (display name and each of its words, email, the email's
   local part, user id), matched case-insensitively wherever they appear.
2. Patterns for identifiers a student might type: emails, AIUB student ids (22-12345-1),
   UUIDs, phone numbers, long digit runs (national ID numbers) and links.

A test proves none of the masked values reach the request payload
(tests/test_llm.py).

Known limits: a name spelled differently from the profile (the Bangla spelling of a name
saved in English, a nickname) and names of *other* people cannot be found by pattern.
The onboarding prompts ask about tastes and habits, not people, and the consent screen
says answers are sent masked to the provider. Revisit before the pilot (decisions).
"""

import re
import uuid
from dataclasses import dataclass

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
STUDENT_ID = re.compile(r"\b\d{2}-\d{5}-\d\b")
UUID = re.compile(r"\b[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}\b")
# Bangladeshi mobile numbers with or without +88, with spaces or dashes.
PHONE = re.compile(r"(?:\+?880[\s-]?|\b0)1[3-9]\d{2}[\s-]?\d{6}\b")
LONG_NUMBER = re.compile(r"\b\d{9,17}\b")  # NID numbers are 10, 13 or 17 digits
LINK = re.compile(r"\bhttps?://\S+|\bwww\.\S+", re.IGNORECASE)

PATTERNS = (
    (EMAIL, "[EMAIL]"),
    (STUDENT_ID, "[ID]"),
    (UUID, "[ID]"),
    (PHONE, "[PHONE]"),
    (LONG_NUMBER, "[NUMBER]"),
    (LINK, "[LINK]"),
)

MIN_NAME_PART = 2  # single letters are left alone ("I", "a")


@dataclass(frozen=True)
class Identity:
    """What is known about the student whose answers are being sent."""

    display_name: str | None
    email: str
    user_id: uuid.UUID

    def known_values(self) -> list[tuple[str, str]]:
        values = [(self.email, "[EMAIL]"), (str(self.user_id), "[ID]")]
        local = self.email.split("@", 1)[0]
        values.append((local, "[EMAIL]"))
        values += [(part, "[NAME]") for part in re.split(r"[\s._-]+", local)]
        if self.display_name:
            values.append((self.display_name, "[NAME]"))
            values += [(part, "[NAME]") for part in self.display_name.split()]
        # Longest first, so "Nusrat Jahan" is replaced before "Nusrat".
        unique = {v.strip(): label for v, label in values if len(v.strip()) >= MIN_NAME_PART}
        return sorted(unique.items(), key=lambda item: -len(item[0]))


def mask(text: str, who: Identity) -> str:
    for value, label in who.known_values():
        # Word boundaries do not work for Bangla letters, so match the value itself,
        # unless it is plain ASCII, where "Ali" must not hit "quality".
        if value.isascii():
            pattern = re.compile(rf"(?<![\w]){re.escape(value)}(?![\w])", re.IGNORECASE)
        else:
            pattern = re.compile(re.escape(value), re.IGNORECASE)
        text = pattern.sub(label, text)
    for pattern, label in PATTERNS:
        text = pattern.sub(label, text)
    return text
