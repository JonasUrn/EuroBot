from hamcrest import assert_that, equal_to, is_

from app.api.infrastructure.langchain.verdict import (
    PROMPT_INSTRUCTION,
    VerdictStream,
    strip_marker,
)


def _drain(stream: VerdictStream, chunks: list[str]) -> str:
    out = "".join(stream.feed(chunk) for chunk in chunks)
    return out + stream.flush()


class TestVerdictStream:
    def test_given_marker_then_verdict_read_and_stripped(self):
        stream = VerdictStream()

        visible = _drain(stream, ["[[NOT_ANSWERED]]\n", "I do not know that."])

        assert_that(stream.verdict, equal_to("NOT_ANSWERED"))
        assert_that(visible, equal_to("I do not know that."))

    def test_given_answered_marker_then_verdict_read(self):
        stream = VerdictStream()

        visible = _drain(stream, ["[[ANSWERED]]\nOpen 9 to 5."])

        assert_that(stream.verdict, equal_to("ANSWERED"))
        assert_that(visible, equal_to("Open 9 to 5."))

    def test_given_marker_split_across_chunks_then_never_leaks(self):
        """The realistic case: the model streams on its own token boundaries,
        so `[[NOT_` and `ANSWERED]]` arrive separately."""
        stream = VerdictStream()
        chunks = ["[[", "NOT_", "ANSW", "ERED]]", "\nSorry, ", "no idea."]

        emitted = []
        for chunk in chunks:
            emitted.append(stream.feed(chunk))
        emitted.append(stream.flush())

        assert_that(stream.verdict, equal_to("NOT_ANSWERED"))
        assert_that("".join(emitted), equal_to("Sorry, no idea."))
        for piece in emitted:
            assert "[[" not in piece
            assert "ANSWERED" not in piece

    def test_given_no_marker_then_text_passes_through_unchanged(self):
        """Degradation path. A model that ignores the instruction must not
        have its first words swallowed."""
        stream = VerdictStream()

        visible = _drain(stream, ["We are open ", "from 9 to 5."])

        assert_that(stream.verdict, is_(None))
        assert_that(visible, equal_to("We are open from 9 to 5."))

    def test_given_short_answer_with_no_marker_then_still_released(self):
        """Shorter than the marker, so it is held until flush -- and flush must
        release it rather than dropping it."""
        stream = VerdictStream()

        visible = _drain(stream, ["Yes."])

        assert_that(visible, equal_to("Yes."))

    def test_given_text_that_starts_like_a_marker_then_released_once_ruled_out(
        self,
    ):
        stream = VerdictStream()

        visible = _drain(stream, ["[[NOTE]] see the manual."])

        assert_that(stream.verdict, is_(None))
        assert_that(visible, equal_to("[[NOTE]] see the manual."))

    def test_given_marker_and_nothing_else_then_marker_is_not_the_reply(self):
        """A model that emitted a verdict and then produced no answer must not
        leave `[[NOT_ANSWERED]]` on the customer's screen as its reply."""
        stream = VerdictStream()

        visible = _drain(stream, ["[[NOT_ANSWERED]]"])

        assert_that(stream.verdict, equal_to("NOT_ANSWERED"))
        assert_that(visible.strip(), equal_to(""))

    def test_given_lowercase_or_spaced_marker_then_still_parsed(self):
        """Tolerant matching: a near-miss should be read rather than thrown
        away, since rejecting it costs a wrong verdict."""
        stream = VerdictStream()

        visible = _drain(stream, ["  [[ not_answered ]] ", "no idea"])

        assert_that(stream.verdict, equal_to("NOT_ANSWERED"))
        assert_that(visible, equal_to("no idea"))

    def test_given_long_stream_then_only_the_prefix_is_buffered(self):
        """Streaming must stay live: once the marker is resolved, chunks pass
        straight through."""
        stream = VerdictStream()
        stream.feed("[[ANSWERED]]\n")

        assert_that(stream.feed("chunk one "), equal_to("chunk one "))
        assert_that(stream.feed("chunk two"), equal_to("chunk two"))


class TestStripMarker:
    def test_given_marker_then_returns_verdict_and_clean_text(self):
        verdict, text = strip_marker("[[ANSWERED]]\nWe open at nine.")

        assert_that(verdict, equal_to("ANSWERED"))
        assert_that(text, equal_to("We open at nine."))

    def test_given_no_marker_then_text_unchanged(self):
        verdict, text = strip_marker("We open at nine.")

        assert_that(verdict, is_(None))
        assert_that(text, equal_to("We open at nine."))

    def test_given_marker_mid_text_then_not_stripped(self):
        """Only a leading marker counts. A model quoting the token in the body
        of an answer must not be read as a verdict."""
        verdict, text = strip_marker("The code is [[ANSWERED]] in our docs.")

        assert_that(verdict, is_(None))
        assert_that(text, equal_to("The code is [[ANSWERED]] in our docs."))


class TestPromptInstruction:
    def test_given_instruction_then_names_both_markers(self):
        assert "[[ANSWERED]]" in PROMPT_INSTRUCTION
        assert "[[NOT_ANSWERED]]" in PROMPT_INSTRUCTION

    def test_given_prompts_then_both_carry_the_instruction(self):
        from app.api.infrastructure.langchain.config import LangChainConfig

        assert PROMPT_INSTRUCTION in LangChainConfig.SYSTEM_PROMPT
        assert PROMPT_INSTRUCTION in LangChainConfig.INTERNAL_SYSTEM_PROMPT

    def test_given_prompts_then_no_unsubstituted_template_variables_remain(self):
        """`ChatPromptTemplate` treats every `{name}` as a required input, so a
        leftover placeholder is a runtime failure on every message."""
        import re

        from app.api.infrastructure.langchain.config import LangChainConfig

        for prompt in (
            LangChainConfig.SYSTEM_PROMPT,
            LangChainConfig.INTERNAL_SYSTEM_PROMPT,
        ):
            variables = set(re.findall(r"{(\w+)}", prompt))
            assert_that(
                variables,
                equal_to({"context", "chat_history", "question", "response_language"}),
            )
