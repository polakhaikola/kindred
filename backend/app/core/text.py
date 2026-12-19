"""Cleaning free text from students (day 13). Bangla and English both pass untouched,
apart from Unicode normalisation."""

import unicodedata


def clean_line(value: str) -> str:
    """One line: NFC (Bangla typed on different keyboards then compares equal), no control
    characters, whitespace collapsed."""
    text = unicodedata.normalize("NFC", value)
    if any(unicodedata.category(ch) in ("Cc", "Cf") and ch not in "‌‍" for ch in text):
        # Zero-width (non-)joiners are kept: Bangla spelling uses them.
        raise ValueError("control or invisible formatting characters are not allowed")
    return " ".join(text.split())


def clean_paragraph(value: str) -> str:
    """Several lines allowed; each line cleaned like clean_line; at most 2 blank lines."""
    lines = [clean_line(line) for line in unicodedata.normalize("NFC", value).split("\n")]
    text = "\n".join(lines).strip()
    while "\n\n\n" in text:
        text = text.replace("\n\n\n", "\n\n")
    return text
