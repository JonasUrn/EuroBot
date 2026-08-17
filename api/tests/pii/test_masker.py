from hamcrest import assert_that, contains_string, equal_to, is_, is_not

from app.api.pii.masker import TOKEN_PATTERN, TokenMapping, mask, redact, unmask
from app.api.pii.models import PiiEntityType
from tests.pii.steps import VALID_CARDS, VALID_EMAILS, VALID_IBANS

MESSAGE = (
    f"Hi, I am {VALID_EMAILS[0]}, my IBAN is {VALID_IBANS[0]} "
    f"and the card ending is {VALID_CARDS[0]}."
)


class TestRoundTrip:
    def test_given_message_with_pii_when_masked_and_unmasked_then_identical(self):
        mapping = TokenMapping()

        masked = mask(MESSAGE, mapping)

        assert_that(unmask(masked, mapping), equal_to(MESSAGE))

    def test_given_masked_message_then_no_original_value_survives(self):
        masked = mask(MESSAGE, TokenMapping())

        for value in (VALID_EMAILS[0], VALID_IBANS[0], VALID_CARDS[0]):
            assert_that(masked, is_not(contains_string(value)))

    def test_given_text_without_pii_when_masked_then_unchanged(self):
        text = "Order 100200 shipped yesterday, thanks for your patience."

        assert_that(mask(text, TokenMapping()), equal_to(text))

    def test_given_empty_text_when_masked_then_unchanged(self):
        assert_that(mask("", TokenMapping()), equal_to(""))


class TestTokenStability:
    def test_given_repeated_value_when_masked_then_same_token(self):
        mapping = TokenMapping()

        masked = mask(f"{VALID_EMAILS[0]} and again {VALID_EMAILS[0]}", mapping)

        tokens = TOKEN_PATTERN.findall(masked)
        assert_that(masked.count("{Email_1}"), equal_to(2))
        assert_that(len(tokens), equal_to(2))

    def test_given_two_values_when_masked_then_numbered_in_reading_order(self):
        mapping = TokenMapping()

        masked = mask(f"{VALID_EMAILS[0]} then {VALID_EMAILS[1]}", mapping)

        assert_that(masked, equal_to("{Email_1} then {Email_2}"))

    def test_given_existing_mapping_when_masking_again_then_counter_continues(self):
        mapping = TokenMapping()
        mask(VALID_EMAILS[0], mapping)

        second = mask(VALID_EMAILS[1], mapping)

        assert_that(second, equal_to("{Email_2}"))

    def test_given_mapping_reloaded_from_storage_then_counter_continues(self):
        # This is the real path: each message starts from a mapping rebuilt out
        # of the vault, and must not reissue a token an earlier message used.
        stored = TokenMapping()
        mask(f"{VALID_EMAILS[0]} and {VALID_EMAILS[1]}", stored)

        reloaded = TokenMapping(stored.new_entries)

        assert_that(mask("new: a@b.com", reloaded), equal_to("new: {Email_3}"))

    def test_given_new_tokens_when_masking_then_reported_for_persistence(self):
        mapping = TokenMapping()

        mask(MESSAGE, mapping)

        entity_types = {entity_type for _, entity_type, _ in mapping.new_entries}
        assert_that(
            entity_types,
            equal_to(
                {
                    PiiEntityType.EMAIL,
                    PiiEntityType.IBAN,
                    PiiEntityType.CARD,
                }
            ),
        )


class TestUnmask:
    def test_given_unknown_token_when_unmasking_then_left_in_place(self):
        # An expired vault entry, or a placeholder the model invented. Leaving
        # it visible is a degraded read; substituting something would be a lie.
        assert_that(
            unmask("your address is {Email_9}", TokenMapping()),
            equal_to("your address is {Email_9}"),
        )

    def test_given_brace_text_that_is_not_a_token_when_unmasking_then_untouched(self):
        text = 'the payload was {"status": "ok"} at the time'

        assert_that(unmask(text, TokenMapping()), equal_to(text))


class TestRedact:
    def test_given_document_text_when_redacted_then_labels_replace_values(self):
        redacted = redact(f"Contact {VALID_EMAILS[0]} or pay {VALID_IBANS[0]}")

        assert_that(redacted, equal_to("Contact [EMAIL] or pay [IBAN]"))

    def test_given_redacted_text_then_no_token_is_recoverable(self):
        # The point of the irreversible path: nothing links a label back to a
        # value, so there is no vault to keep and nothing to leak from it.
        redacted = redact(MESSAGE)

        assert_that(TOKEN_PATTERN.search(redacted), is_(None))
        assert_that(redacted, is_not(contains_string(VALID_EMAILS[0])))
