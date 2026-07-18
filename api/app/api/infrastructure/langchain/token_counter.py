import tiktoken


class TokenCounter:
    def __init__(self, model: str = "gpt-4"):
        try:
            self.encoding = tiktoken.encoding_for_model(model)
        except KeyError:
            self.encoding = tiktoken.get_encoding("cl100k_base")

    def count_tokens(self, text: str) -> int:
        return len(self.encoding.encode(text))

    def calculate_total_tokens(
        self, prompt: str, completion: str, system_prompt: str = None
    ) -> int:
        total = self.count_tokens(prompt) + self.count_tokens(completion)
        if system_prompt:
            total += self.count_tokens(system_prompt)
        return total


def get_token_counter() -> TokenCounter:
    return TokenCounter()
