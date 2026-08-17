import pytest
from hamcrest import assert_that, contains_string, empty, equal_to, is_, is_not

from app.api.pii.masker import detect
from app.api.pii.models import PiiEntityType
from tests.pii.steps import (
    INVALID_IDENTIFIERS,
    LV_POST_2017_PERSONAL_CODE,
    VALID_CARDS,
    VALID_EE_PERSONAL_CODE,
    VALID_EMAILS,
    VALID_IBANS,
    VALID_LT_PERSONAL_CODES,
    VALID_LV_PERSONAL_CODES,
    VALID_PHONES,
)

KNOWN_PII_CORPUS = [
    *[(value, PiiEntityType.EMAIL) for value in VALID_EMAILS],
    *[(value, PiiEntityType.IBAN) for value in VALID_IBANS],
    *[(value, PiiEntityType.CARD) for value in VALID_CARDS],
    *[(value, PiiEntityType.PERSONAL_CODE) for value in VALID_LT_PERSONAL_CODES],
    (VALID_EE_PERSONAL_CODE, PiiEntityType.PERSONAL_CODE),
    *[(value, PiiEntityType.PERSONAL_CODE) for value in VALID_LV_PERSONAL_CODES],
    (LV_POST_2017_PERSONAL_CODE, PiiEntityType.PERSONAL_CODE),
    *[(value, PiiEntityType.PHONE) for value in VALID_PHONES],
]


class TestKnownPiiCorpus:
    @pytest.mark.parametrize(("value", "entity_type"), KNOWN_PII_CORPUS)
    def test_given_known_identifier_when_detecting_then_caught_with_right_type(
        self, value: str, entity_type: PiiEntityType
    ):
        spans = detect(f"here it is: {value} -- please confirm")

        assert_that([span.value for span in spans], equal_to([value]))
        assert_that(spans[0].entity_type, equal_to(entity_type))

    def test_given_all_identifiers_in_one_message_when_detecting_then_all_caught(self):
        text = " and ".join(value for value, _ in KNOWN_PII_CORPUS)

        found = {span.value for span in detect(text)}

        missing = {value for value, _ in KNOWN_PII_CORPUS} - found
        assert_that(missing, is_(empty()))


class TestFalsePositives:
    @pytest.mark.parametrize("value", INVALID_IDENTIFIERS)
    def test_given_checksum_failing_identifier_when_detecting_then_ignored(
        self, value: str
    ):
        # A masker that fires on any long digit run would mangle order numbers
        # and ticket references, which is why every scheme with a check digit is
        # validated rather than pattern-matched.
        assert_that(detect(f"reference {value} for your order"), is_(empty()))

    def test_given_ordinary_support_message_when_detecting_then_nothing_caught(self):
        text = (
            "Order 100200 shipped on 2026-04-11, tracking LP123456789LT, "
            "total 249.99 EUR, 3 items, warehouse 12."
        )

        assert_that(detect(text), is_(empty()))


class TestBoundaries:
    def test_given_iban_when_detecting_then_not_split_into_a_personal_code(self):
        # The digits inside an IBAN are eleven-digit runs too. Anchoring on
        # alphanumeric boundaries plus longest-match is what keeps the IBAN
        # whole.
        spans = detect(f"my iban is {VALID_IBANS[0]}")

        assert_that(spans, equal_to(spans[:1]))
        assert_that(spans[0].entity_type, equal_to(PiiEntityType.IBAN))

    def test_given_lowercase_iban_when_detecting_then_still_caught(self):
        spans = detect(f"iban {VALID_IBANS[0].lower()}")

        assert_that(spans[0].entity_type, equal_to(PiiEntityType.IBAN))

    def test_given_dashed_latvian_code_when_detecting_then_caught_whole(self):
        dashed = f"{VALID_LV_PERSONAL_CODES[0][:6]}-{VALID_LV_PERSONAL_CODES[0][6:]}"

        spans = detect(f"code {dashed}")

        assert_that(spans[0].value, equal_to(dashed))

    def test_given_email_containing_a_plus_number_when_detecting_then_one_span(self):
        # `local+37060012345@example.com` contains something phone-shaped. The
        # longer span has to win or the address is cut in half.
        spans = detect("write to local+37060012345@example.com today")

        assert_that(spans, equal_to(spans[:1]))
        assert_that(spans[0].entity_type, equal_to(PiiEntityType.EMAIL))
        assert_that(spans[0].value, contains_string("@"))

    def test_given_iban_followed_by_a_word_when_detecting_then_word_not_swallowed(
        self,
    ):
        # The pattern matches IBAN-shaped groups separated by spaces, so it
        # happily eats the next word. If the over-long candidate were simply
        # dropped for failing mod-97, the IBAN inside it would be missed.
        spans = detect(f"{VALID_IBANS[2]} and thanks")

        assert_that([span.value for span in spans], equal_to([VALID_IBANS[2]]))

    def test_given_iban_written_in_groups_of_four_when_detecting_then_caught(self):
        compact = VALID_IBANS[0]
        spaced = " ".join(compact[i : i + 4] for i in range(0, len(compact), 4))

        spans = detect(f"pay to {spaced} please")

        assert_that([span.value for span in spans], equal_to([spaced]))

    def test_given_digits_before_a_card_when_detecting_then_card_still_found(self):
        spans = detect(f"order 4321 card {VALID_CARDS[0]}")

        assert_that([span.value for span in spans], equal_to([VALID_CARDS[0]]))

    def test_given_card_number_when_detecting_then_not_read_as_a_phone(self):
        spans = detect(f"card {VALID_CARDS[0]}")

        assert_that(spans[0].entity_type, equal_to(PiiEntityType.CARD))
        assert_that(spans[0].value, is_not(equal_to("")))
