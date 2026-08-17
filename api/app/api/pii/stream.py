from app.api.pii.masker import PARTIAL_TOKEN_PATTERN, TokenMapping, unmask


class UnmaskingStream:
    """
    Re-hydrates a token stream without ever letting half a placeholder escape.

    The LLM emits chunks on token boundaries of its own, so `{Email_1}` routinely
    arrives as `{Em` + `ail_1}`. Unmasking each chunk in isolation would put
    `{Em` on the customer's screen. Instead the tail of the buffer is held back
    for exactly as long as it could still be the start of a placeholder -- at
    most the length of the longest label plus its index -- and everything before
    it is unmasked and released immediately, so streaming stays live.
    """

    def __init__(self, mapping: TokenMapping) -> None:
        self._mapping = mapping
        self._buffer = ""

    def feed(self, chunk: str) -> str:
        self._buffer += chunk
        pending = PARTIAL_TOKEN_PATTERN.search(self._buffer)
        cut = pending.start() if pending else len(self._buffer)
        ready, self._buffer = self._buffer[:cut], self._buffer[cut:]
        return unmask(ready, self._mapping)

    def flush(self) -> str:
        """Release whatever is still held. Call once the stream has ended."""
        ready, self._buffer = self._buffer, ""
        return unmask(ready, self._mapping)
