"""
Detection layer.

Every recognizer here is deterministic and, where the identifier carries one,
checksum-validated. That is a deliberate choice over an NER model: spaCy ships
no Lithuanian, Latvian or Estonian model, so NER would add several hundred MB to
the image while catching almost nothing in the primary market -- and, worse,
would be untestable in the way a mod-11 check is testable.

`Recognizer` is a protocol rather than a base class so a Presidio-backed
recognizer can be added later without any call site changing: build it, append
it in `default_recognizers`, and the masker, the vault and the wiring are all
unaffected. `config["pii_ner_enabled"]` is the flag reserved for that.
"""

import re
from typing import Protocol

from app.api.pii.models import PiiEntityType, Span

# Identifiers must not be matched inside a longer alphanumeric run: the digits
# of `LT121000011101001000` are an IBAN, not a personal code followed by junk.
_LEFT_BOUNDARY = r"(?<![A-Za-z0-9])"
_RIGHT_BOUNDARY = r"(?![A-Za-z0-9])"


class Recognizer(Protocol):
    entity_type: PiiEntityType

    def find(self, text: str) -> list[Span]: ...


def _digits(value: str) -> str:
    return "".join(character for character in value if character.isdigit())


class _RegexRecognizer:
    """
    Shared plumbing: run a pattern, optionally validate each hit, emit spans.

    Subclasses supply `pattern` and, when the identifier has a check digit,
    override `is_valid`. Validation is what keeps this layer from mangling
    ordinary numbers -- an order reference is not an IBAN just because it is
    long.
    """

    entity_type: PiiEntityType
    pattern: re.Pattern[str]

    def find(self, text: str) -> list[Span]:
        spans: list[Span] = []
        for match in self.pattern.finditer(text):
            trimmed = self._trim_to_valid(match.group(0))
            if trimmed is None:
                continue
            value, offset = trimmed
            start = match.start() + offset
            spans.append(
                Span(
                    start=start,
                    end=start + len(value),
                    entity_type=self.entity_type,
                    value=value,
                )
            )
        return spans

    def _trim_to_valid(self, value: str) -> tuple[str, int] | None:
        """
        Shrink an over-eager match until it validates, or give up.

        Identifiers are conventionally written in space-separated groups, so a
        greedy pattern happily swallows the word after an IBAN or the digits
        before a card number. Without this, `finditer` would consume the real
        identifier inside a candidate that fails its checksum and then resume
        past it -- a false positive turning into a missed one. Recognizers with
        no checksum never enter the loop.
        """
        if self.is_valid(value):
            return value, 0

        parts = value.split(" ")
        for length in range(len(parts) - 1, 0, -1):
            for first in range(0, len(parts) - length + 1):
                candidate = " ".join(parts[first : first + length])
                if self.is_valid(candidate):
                    offset = len(" ".join(parts[:first]))
                    return candidate, offset + 1 if first else offset
        return None

    def is_valid(self, value: str) -> bool:
        return True


class EmailRecognizer(_RegexRecognizer):
    entity_type = PiiEntityType.EMAIL
    pattern = re.compile(
        r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9](?:[A-Za-z0-9\-]*[A-Za-z0-9])?"
        r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9\-]*[A-Za-z0-9])?)*\.[A-Za-z]{2,}"
    )


class PhoneRecognizer(_RegexRecognizer):
    """
    International (E.164-ish) numbers plus the Lithuanian national `8` form.

    Separators are allowed only between digits, never as runs, so the pattern
    cannot bridge two unrelated numbers across the words between them.
    Latvian and Estonian numbers written without a country code are eight bare
    digits, which is indistinguishable from an order reference; those are left
    to the `+371` / `+372` forms rather than guessed at.
    """

    entity_type = PiiEntityType.PHONE
    pattern = re.compile(
        r"(?<![A-Za-z0-9])(?:"
        r"\+\d(?:[\s.\-]?\d){7,14}"
        r"|8(?:[\s.\-]?\d){8}"
        r")(?![\d\-])"
    )


class IbanRecognizer(_RegexRecognizer):
    entity_type = PiiEntityType.IBAN
    # Case-insensitive on purpose: people type their IBAN in lower case, and a
    # missed IBAN is a leak, whereas a false positive still has to survive the
    # mod-97 check below.
    pattern = re.compile(
        _LEFT_BOUNDARY + r"[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{1,4}){2,8}" + _RIGHT_BOUNDARY,
        re.IGNORECASE,
    )

    def is_valid(self, value: str) -> bool:
        compact = value.replace(" ", "").upper()
        if not 15 <= len(compact) <= 34:
            return False
        rotated = compact[4:] + compact[:4]
        # ISO 13616: letters become their 0-indexed position plus 10, and the
        # resulting integer must be congruent to 1 mod 97.
        numeric = "".join(
            str(int(character, 36)) if character.isalpha() else character
            for character in rotated
        )
        return int(numeric) % 97 == 1


class PaymentCardRecognizer(_RegexRecognizer):
    entity_type = PiiEntityType.CARD
    pattern = re.compile(
        _LEFT_BOUNDARY + r"\d(?:[ \-]?\d){12,18}" + _RIGHT_BOUNDARY,
    )

    def is_valid(self, value: str) -> bool:
        digits = _digits(value)
        if not 13 <= len(digits) <= 19:
            return False
        return _luhn_ok(digits)


class BalticPersonalCodeRecognizer(_RegexRecognizer):
    """
    Lithuanian `asmens kodas`, Estonian `isikukood` and Latvian
    `personas kods`.

    LT and EE share one algorithm (weighted mod-11 with a second-pass weight
    set), Latvia uses a different one, and Latvian codes issued since 2017 start
    `32` and carry no birth date. All three are eleven digits, so one recognizer
    covers them and accepts a hit if any of the three rules holds.
    """

    entity_type = PiiEntityType.PERSONAL_CODE
    pattern = re.compile(_LEFT_BOUNDARY + r"\d{6}-?\d{5}" + _RIGHT_BOUNDARY)

    def is_valid(self, value: str) -> bool:
        digits = _digits(value)
        if len(digits) != 11:
            return False
        if digits.startswith("32"):
            # Latvian post-2017 codes are randomly assigned. Eleven bare digits
            # beginning `32` are far more likely to be one of those than a
            # coincidence, so they are masked without a checksum.
            return True
        return _lt_ee_personal_code_ok(digits) or _lv_personal_code_ok(digits)


def _luhn_ok(digits: str) -> bool:
    total = 0
    for index, character in enumerate(reversed(digits)):
        digit = int(character)
        if index % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


def _weighted_mod_11(digits: str, weights: list[int]) -> int:
    return (
        sum(int(digit) * weight for digit, weight in zip(digits, weights, strict=False))
        % 11
    )


def _lt_ee_personal_code_ok(digits: str) -> bool:
    body, check = digits[:10], int(digits[10])
    remainder = _weighted_mod_11(body, [1, 2, 3, 4, 5, 6, 7, 8, 9, 1])
    if remainder == 10:
        remainder = _weighted_mod_11(body, [3, 4, 5, 6, 7, 8, 9, 1, 2, 3])
        if remainder == 10:
            remainder = 0
    return remainder == check


def _lv_personal_code_ok(digits: str) -> bool:
    body, check = digits[:10], int(digits[10])
    weighted = sum(
        int(digit) * weight
        for digit, weight in zip(body, [1, 6, 3, 7, 9, 10, 5, 8, 4, 2], strict=True)
    )
    return ((1101 - weighted) % 11) % 10 == check


def default_recognizers() -> list[Recognizer]:
    """
    Recognizers in priority order.

    The order only breaks ties between equally long overlapping matches -- the
    masker prefers the longest span first -- so the most specific, most
    strongly validated identifiers come first.
    """
    return [
        IbanRecognizer(),
        PaymentCardRecognizer(),
        BalticPersonalCodeRecognizer(),
        EmailRecognizer(),
        PhoneRecognizer(),
    ]
