"""
Heuristic language detection from message text.

Both functions return BCP-47 codes from `languages.LANGUAGE_REGISTRY`. They
used to return the long names `"english"` / `"lithuanian"`, which were also the
enum members, the stored values and the catalog keys; `languages.py` now owns
that vocabulary and this module only produces it.

These are the *last* resort in `_response_language_for`. The conversation's own
`language` field, an explicit in-message request and the org default all come
first, so a wrong guess here only affects a conversation whose settings could
not be loaded.
"""

import re

from app.api.infrastructure.languages import DEFAULT_LANGUAGE_CODE


def detect_explicit_language_request(text: str) -> str | None:
    """
    "answer in English" / "atsakyk lietuviškai" -> a language code.

    Deliberately not registry-driven: matching on `LanguageInfo.english_name`
    would make "Lithuanian" inside an ordinary question flip the reply
    language. Adding a language here is a judgement call about which words
    signal a request in that language, so it stays an explicit list.
    """
    normalized = text.lower()
    if any(marker in normalized for marker in ("english", "anglų", "anglu")):
        return "en"
    if any(
        marker in normalized
        for marker in ("lithuanian", "lietuvi", "lietuviškai", "lietuviskai")
    ):
        return "lt"
    return None


def detect_supported_language(text: str) -> str:
    normalized = text.lower()
    lithuanian_markers = [
        "lietuvi",
        "lithuanian",
        "lietuviskai",
        "lietuviškai",
        "labas",
        "sveiki",
        "aciu",
        "ačiū",
        "prasau",
        "prašau",
        "klausimas",
    ]
    if re.search(r"[ąčęėįšųūž]", normalized):
        return "lt"
    if any(marker in normalized for marker in lithuanian_markers):
        return "lt"
    return DEFAULT_LANGUAGE_CODE
