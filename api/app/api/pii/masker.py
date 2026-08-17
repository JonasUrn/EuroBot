"""
Masking and unmasking. Pure functions plus one in-memory mapping object -- no
database, no encryption, no config. Everything stateful lives in `PiiService`,
which keeps this layer exhaustively testable on plain strings.
"""

import re
from collections.abc import Iterable

from app.api.pii.models import (
    REDACTION_LABELS,
    TOKEN_LABELS,
    PiiEntityType,
    Span,
)
from app.api.pii.recognizers import Recognizer, default_recognizers

_LABEL_ALTERNATION = "|".join(re.escape(label) for label in TOKEN_LABELS.values())

# A complete placeholder, e.g. `{Email_1}`.
TOKEN_PATTERN = re.compile(r"\{(?:" + _LABEL_ALTERNATION + r")_(\d+)\}")

# The longest prefix of a placeholder that a stream could have emitted so far,
# anchored at the end of the buffer. Used by `pii.stream` to decide what is safe
# to release; kept here so it can never drift from TOKEN_PATTERN.
PARTIAL_TOKEN_PATTERN = re.compile(r"\{[A-Za-z]*(?:_\d*)?$")


class TokenMapping:
    """
    The token <-> value table for one conversation.

    Counters continue from whatever was loaded, so a second message in the same
    conversation mints `{Email_2}` rather than colliding with `{Email_1}`, and
    the same value always resolves back to the token it already has.
    """

    def __init__(self, entries: Iterable[tuple[str, PiiEntityType, str]] = ()) -> None:
        self._token_by_value: dict[str, str] = {}
        self._value_by_token: dict[str, str] = {}
        self._highest_index: dict[str, int] = {}
        # Tokens minted since construction, for the caller to persist.
        self.new_entries: list[tuple[str, PiiEntityType, str]] = []
        for token, entity_type, value in entries:
            self._register(token, PiiEntityType(entity_type), value)

    def _register(self, token: str, entity_type: PiiEntityType, value: str) -> None:
        self._token_by_value[value] = token
        self._value_by_token[token] = value
        match = TOKEN_PATTERN.fullmatch(token)
        if match:
            label = TOKEN_LABELS[entity_type]
            self._highest_index[label] = max(
                self._highest_index.get(label, 0), int(match.group(1))
            )

    def token_for(self, entity_type: PiiEntityType, value: str) -> str:
        existing = self._token_by_value.get(value)
        if existing is not None:
            return existing

        label = TOKEN_LABELS[entity_type]
        index = self._highest_index.get(label, 0) + 1
        token = f"{{{label}_{index}}}"
        self._register(token, entity_type, value)
        self.new_entries.append((token, entity_type, value))
        return token

    def value_for(self, token: str) -> str | None:
        return self._value_by_token.get(token)

    def __len__(self) -> int:
        return len(self._value_by_token)


def detect(text: str, recognizers: list[Recognizer] | None = None) -> list[Span]:
    """
    Every entity in `text`, as non-overlapping spans in reading order.

    Overlaps are real and common -- a phone number lives inside a card-length
    digit run, an IBAN contains something shaped like a personal code -- so the
    longest match wins, and recognizer order breaks ties between equally long
    ones.
    """
    candidates = default_recognizers() if recognizers is None else recognizers

    found: list[tuple[int, int, Span]] = []
    for priority, recognizer in enumerate(candidates):
        for span in recognizer.find(text):
            found.append((-(span.end - span.start), priority, span))
    found.sort(key=lambda item: (item[0], item[1], item[2].start))

    accepted: list[Span] = []
    for _, _, span in found:
        if any(span.start < taken.end and span.end > taken.start for taken in accepted):
            continue
        accepted.append(span)
    return sorted(accepted, key=lambda span: span.start)


def mask(
    text: str, mapping: TokenMapping, recognizers: list[Recognizer] | None = None
) -> str:
    """Replace every detected entity with its session-stable placeholder."""
    if not text:
        return text

    spans = detect(text, recognizers)
    # Minted in reading order, so the first email in the message is `{Email_1}`.
    tokens = [mapping.token_for(span.entity_type, span.value) for span in spans]

    masked = text
    # Substituted right to left, so replacing one span never invalidates the
    # offsets of the spans still to come.
    for span, token in zip(reversed(spans), reversed(tokens), strict=True):
        masked = f"{masked[: span.start]}{token}{masked[span.end :]}"
    return masked


def unmask(text: str, mapping: TokenMapping) -> str:
    """
    Inverse of `mask`. Placeholders with no entry -- because the vault entry has
    expired, or because the model invented one -- are left untouched rather than
    dropped, so the failure is visible instead of silently corrupting the text.
    """
    if not text:
        return text

    def replace(match: re.Match[str]) -> str:
        value = mapping.value_for(match.group(0))
        return value if value is not None else match.group(0)

    return TOKEN_PATTERN.sub(replace, text)


def redact(text: str, recognizers: list[Recognizer] | None = None) -> str:
    """
    Irreversible replacement, used at document ingestion. No counter, no vault:
    there is nothing to hydrate back and therefore nothing to store.
    """
    if not text:
        return text

    redacted = text
    for span in reversed(detect(text, recognizers)):
        label = REDACTION_LABELS[span.entity_type]
        redacted = f"{redacted[: span.start]}{label}{redacted[span.end :]}"
    return redacted
