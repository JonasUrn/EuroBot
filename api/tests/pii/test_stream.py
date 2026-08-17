import pytest
from hamcrest import assert_that, equal_to, is_, is_not

from app.api.pii.masker import TokenMapping, mask
from app.api.pii.stream import UnmaskingStream
from tests.pii.steps import VALID_EMAILS, VALID_IBANS

ORIGINAL = f"Send it to {VALID_EMAILS[0]} and pay {VALID_IBANS[0]} today."


def _masked_with_mapping() -> tuple[str, TokenMapping]:
    mapping = TokenMapping()
    return mask(ORIGINAL, mapping), mapping


def _drain(chunks: list[str], mapping: TokenMapping) -> tuple[str, list[str]]:
    stream = UnmaskingStream(mapping)
    emitted = [stream.feed(chunk) for chunk in chunks]
    emitted.append(stream.flush())
    return "".join(emitted), emitted


class TestUnmaskingStream:
    def test_given_whole_response_in_one_chunk_when_streamed_then_hydrated(self):
        masked, mapping = _masked_with_mapping()

        joined, _ = _drain([masked], mapping)

        assert_that(joined, equal_to(ORIGINAL))

    @pytest.mark.parametrize("split_at", range(1, len(ORIGINAL)))
    def test_given_any_two_way_split_when_streamed_then_hydrated_without_leak(
        self, split_at: int
    ):
        # The model chooses its own chunk boundaries, so every one of them has
        # to be safe -- including the ones that land inside a placeholder.
        masked, mapping = _masked_with_mapping()
        split_at = min(split_at, len(masked) - 1)

        joined, emitted = _drain([masked[:split_at], masked[split_at:]], mapping)

        assert_that(joined, equal_to(ORIGINAL))
        for piece in emitted:
            assert_that("{" in piece, is_(False))

    def test_given_one_character_at_a_time_when_streamed_then_hydrated(self):
        masked, mapping = _masked_with_mapping()

        joined, emitted = _drain(list(masked), mapping)

        assert_that(joined, equal_to(ORIGINAL))
        assert_that("".join(emitted), is_not(equal_to(masked)))

    def test_given_token_prefix_still_open_when_fed_then_nothing_released(self):
        masked, mapping = _masked_with_mapping()
        stream = UnmaskingStream(mapping)

        released = stream.feed("Send it to {Em")

        assert_that(released, equal_to("Send it to "))

    def test_given_plain_brace_text_when_streamed_then_released_immediately(self):
        # Only genuinely token-shaped tails are held back, so JSON or code in a
        # reply does not stall the stream.
        stream = UnmaskingStream(TokenMapping())

        assert_that(stream.feed('{"status": "ok"} '), equal_to('{"status": "ok"} '))

    def test_given_no_mapping_when_streamed_then_text_passes_through(self):
        stream = UnmaskingStream(TokenMapping())

        released = stream.feed("nothing to hydrate here") + stream.flush()

        assert_that(released, equal_to("nothing to hydrate here"))
