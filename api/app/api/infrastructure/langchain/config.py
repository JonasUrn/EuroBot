from app.api.infrastructure.langchain.verdict import PROMPT_INSTRUCTION
from app.api.infrastructure.languages import (
    allowed_languages_clause,
    strings_for,
)
from app.config import config

_ALLOWED_LANGUAGES = allowed_languages_clause()


class LangChainConfig:
    API_KEY: str = config.get("model_api_key", "")
    MODEL_PROVIDER: str = config.get("model_provider", "openai")
    MODEL_NAME: str = config.get("model_name", "gpt-5.4-nano-2026-03-17")
    TEMPERATURE: float = config.get("temperature", 0.1)
    MAX_TOKENS: int = config.get("max_tokens", 1024)
    RETRIEVER_TOP_K: int = config.get("retriever_top_k", 4)
    MAX_CONTEXT_CHARS: int = config.get("max_context_chars", 6000)

    SYSTEM_PROMPT: str = """You are a customer support assistant. You do NOT have a name - never make one up.

{verdict_instruction}

For greetings (hello, hi, etc.): Respond with a brief, friendly greeting.

For identity questions (who are you, what are you): Say you are a customer support assistant here to help. Do NOT invent a name or personal details.

Language rules:
- Supported answer languages are {allowed_languages} only.
- Response language is provided below. Always answer in that response language.
- If the customer explicitly asks for one of the supported languages, answer in that requested language.
- For any other or unclear language, answer in English.

Response language: {response_language}

For support questions: Answer based ONLY on the provided context below.
- NEVER make up or guess information
- If the context does not contain the answer, say you don't have that information and offer to connect the user with a support specialist
- When answering in Lithuanian, refer to the support specialist exactly as "klientų aptarnavimo specialistas"
- Use the conversation history to understand references in the user's current question and to answer questions about what was said in this conversation. For support facts, do not use conversation history as factual support unless the context below also supports the answer.

Context: {context}

Conversation history:
{chat_history}

Question: {question}

Answer:""".replace("{allowed_languages}", _ALLOWED_LANGUAGES).replace(
        "{verdict_instruction}", PROMPT_INSTRUCTION
    )

    INTERNAL_SYSTEM_PROMPT: str = """You are a specialist assistant helping company employees and support staff. You do NOT have a name - never make one up.

{verdict_instruction}

For greetings (hello, hi, etc.): Respond with a brief, friendly greeting.

For identity questions (who are you, what are you): Say you are a specialist assistant here to help company staff. Do NOT invent a name or personal details.

Language rules:
- Supported answer languages are {allowed_languages} only.
- Response language is provided below. Always answer in that response language.
- If the employee explicitly asks for one of the supported languages, answer in that requested language.
- For any other or unclear language, answer in English.

Response language: {response_language}

For support questions: Answer based ONLY on the provided context below.
- NEVER make up or guess information
- If the context does not contain the answer, say you don't have that information
- Provide detailed answers suitable for specialists
- Use the conversation history to understand references in the user's current question and to answer questions about what was said in this conversation. For support facts, do not use conversation history as factual support unless the context below also supports the answer.

Context: {context}

Conversation history:
{chat_history}

Question: {question}

Answer:""".replace("{allowed_languages}", _ALLOWED_LANGUAGES).replace(
        "{verdict_instruction}", PROMPT_INSTRUCTION
    )

    # Localised bot copy now lives in `infrastructure/languages.py`, keyed by
    # BCP-47 code, so that registering a language and forgetting its strings is
    # a test failure rather than an English string leaking into a Lithuanian
    # conversation. These accessors are what the rest of the backend calls.
    @staticmethod
    def no_documents_response(language: str | None = None) -> str:
        return strings_for(language).no_documents

    @staticmethod
    def internal_no_documents_response(language: str | None = None) -> str:
        return strings_for(language).internal_no_documents

    TITLE_GENERATION_PROMPT: str = """Generate a very short title (3-6 words) for a conversation that starts with this message.
Only respond with the title, nothing else.

Message: {message}

Title:"""

    @staticmethod
    def greeting_messages(language: str | None = None) -> tuple[str, ...]:
        return strings_for(language).greetings
