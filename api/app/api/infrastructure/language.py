import re


def detect_explicit_language_request(text: str) -> str | None:
    normalized = text.lower()
    if any(marker in normalized for marker in ("english", "anglų", "anglu")):
        return "english"
    if any(
        marker in normalized
        for marker in ("lithuanian", "lietuvi", "lietuviškai", "lietuviskai")
    ):
        return "lithuanian"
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
        return "lithuanian"
    if any(marker in normalized for marker in lithuanian_markers):
        return "lithuanian"
    return "english"
