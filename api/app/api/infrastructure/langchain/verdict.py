"""
The assistant's own verdict on whether it answered.

Before this, answerability came from `RAGChain.determine_response_type`, which
lowercased the model's answer and substring-matched it against 25 hardcoded
phrases. That was fragile in three distinct ways: the model paraphrases and the
match is missed; the list only covers English and Lithuanian, so any third
registered language is undetectable *by construction*; and phrases like
`"contact support"` fire on answers that legitimately tell someone to contact
support.

Instead the model emits a marker line before its answer and a small prefix
buffer strips it before the first chunk reaches the browser.

**Why leading rather than trailing (D16).** Buffering a prefix is bounded and
trivial: hold until the first newline or until the marker can no longer be
forming, strip, release the rest. Buffering a tail means holding a sliding
window back on every chunk in case a marker is starting -- the same class of
problem `app/api/pii/stream.py` solves for placeholders, and strictly harder.
Leading also means the verdict is known before the stream finishes.

**Degradation.** If the marker is absent or malformed, the caller falls back to
the old substring list. It stops being the primary signal and becomes a
backstop, so a model that ignores the instruction degrades to the previous
behaviour rather than to "always answered".

Cost is zero extra LLM calls and a handful of tokens. A second classifier call
after streaming was rejected: it would double per-turn cost on a product that
meters `usage_reply_cost` against a trial limit.
"""

import re

ANSWERED_MARKER = "[[ANSWERED]]"
NOT_ANSWERED_MARKER = "[[NOT_ANSWERED]]"

# Tolerant on purpose. The model reliably emits the marker but not reliably the
# exact whitespace or casing around it, and a near-miss should be read rather
# than thrown away -- a rejected marker costs a wrong verdict, while a loosely
# matched one costs nothing.
_MARKER_RE = re.compile(r"^\s*\[\[\s*(ANSWERED|NOT_ANSWERED)\s*\]\]\s*", re.IGNORECASE)

# Longest prefix that could still be a marker in progress: the marker itself
# plus room for leading whitespace. Nothing longer can be a partial match, so
# once the buffer exceeds this without matching, the model did not emit one.
_MAX_MARKER_PREFIX = len(NOT_ANSWERED_MARKER) + 8

PROMPT_INSTRUCTION = (
    "Before anything else, output exactly one verdict line and nothing else on "
    "it: [[ANSWERED]] if the context below let you answer the question, or "
    "[[NOT_ANSWERED]] if it did not. Then write your answer on the following "
    "line. Never mention the verdict line in your answer."
)


class VerdictStream:
    """
    Strips the leading verdict marker out of a stream as it arrives.

    Holds back only the first few characters, and only until it can tell
    whether a marker is there. Everything after that passes through
    untouched, so streaming stays live.
    """

    def __init__(self) -> None:
        self._prefix = ""
        self._resolved = False
        # The marker's trailing newline often arrives in the *next* chunk, so
        # the regex cannot consume it. Without this the answer would start
        # with a stray blank line on every turn where the model happened to
        # break its stream right after "]]".
        self._trim_leading = False
        self.verdict: str | None = None

    def feed(self, chunk: str) -> str:
        if self._resolved:
            return self._trimmed(chunk)

        self._prefix += chunk
        match = _MARKER_RE.match(self._prefix)
        if match:
            self.verdict = match.group(1).upper()
            self._resolved = True
            remainder = self._prefix[match.end() :]
            self._prefix = ""
            self._trim_leading = True
            return self._trimmed(remainder)

        # Still short enough that the marker could be mid-arrival, and nothing
        # so far rules one out. Keep holding.
        if len(self._prefix) < _MAX_MARKER_PREFIX and _could_still_be_marker(
            self._prefix
        ):
            return ""

        # No marker. Release everything held and stop inspecting.
        self._resolved = True
        held, self._prefix = self._prefix, ""
        return held

    def flush(self) -> str:
        """Release anything still held. Call once the stream has ended."""
        if self._resolved:
            return ""
        # A marker and nothing else is still a marker: a model that emitted the
        # verdict and then produced no answer must not leak "[[NOT_ANSWERED]]"
        # to the client as its reply.
        match = _MARKER_RE.match(self._prefix)
        if match:
            self.verdict = match.group(1).upper()
            remainder = self._prefix[match.end() :]
        else:
            remainder = self._prefix
        self._resolved = True
        self._prefix = ""
        self._trim_leading = True
        return self._trimmed(remainder)

    def _trimmed(self, text: str) -> str:
        """Swallow whitespace between the marker and the first real word."""
        if not self._trim_leading:
            return text
        stripped = text.lstrip()
        if stripped:
            self._trim_leading = False
        return stripped


def _could_still_be_marker(prefix: str) -> bool:
    """True while `prefix` is a proper start of some valid marker."""
    stripped = prefix.lstrip()
    if not stripped:
        return True
    candidate = stripped.upper()
    return any(
        marker.startswith(candidate)
        for marker in (ANSWERED_MARKER, NOT_ANSWERED_MARKER)
    )


def strip_marker(text: str) -> tuple[str | None, str]:
    """
    Non-streaming counterpart: `(verdict, text_without_marker)`.

    Used on the accumulated response, which is what gets persisted and what
    citation matching runs against -- the marker must not survive into either.
    """
    match = _MARKER_RE.match(text)
    if not match:
        return None, text
    return match.group(1).upper(), text[match.end() :]
