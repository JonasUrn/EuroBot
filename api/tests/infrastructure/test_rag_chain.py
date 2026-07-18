from hamcrest import assert_that, contains_string, equal_to, is_

from app.api.infrastructure.langchain.config import LangChainConfig
from app.api.infrastructure.langchain.rag_chain import RAGChain
from app.api.infrastructure.language import detect_supported_language


class TestRAGChain:
    def test_given_system_prompts_then_include_supported_language_rules(self):
        assert_that(LangChainConfig.SYSTEM_PROMPT, contains_string("Lithuanian"))
        assert_that(LangChainConfig.SYSTEM_PROMPT, contains_string("English"))
        assert_that(
            LangChainConfig.INTERNAL_SYSTEM_PROMPT, contains_string("Lithuanian")
        )

    def test_given_lithuanian_text_when_detecting_language_then_returns_lithuanian(
        self,
    ):
        result = detect_supported_language("Sveiki, ar galite padėti?")

        assert_that(result, equal_to("lithuanian"))

    def test_given_lithuanian_no_data_response_when_determining_type_then_not_answered(
        self,
    ):
        chain = RAGChain.__new__(RAGChain)

        result = chain.determine_response_type(
            "Vidinėje dokumentacijoje neturiu informacijos apie tai."
        )

        assert_that(result, equal_to("not_answered"))

    def test_given_lithuanian_no_documents_response_then_uses_customer_service_specialist_role(
        self,
    ):
        result = LangChainConfig.NO_DOCUMENTS_RESPONSE_BY_LANGUAGE["lithuanian"]

        assert_that(result, contains_string("klientų aptarnavimo specialistu"))
        assert_that("pagalbos" in result, is_(False))

    def test_given_no_history_when_formatting_then_uses_empty_history_message(self):
        chain = RAGChain.__new__(RAGChain)

        result = chain._format_chat_history([])

        assert_that(result, equal_to("No previous messages in this conversation."))

    def test_given_history_when_formatting_then_preserves_roles_and_latest_messages(
        self,
    ):
        chain = RAGChain.__new__(RAGChain)

        result = chain._format_chat_history(
            [
                {"role": "user", "content": "My latest issue is a swollen battery."},
                {
                    "role": "assistant",
                    "content": "Stop using the laptop and request a repair.",
                },
                {"role": "user", "content": "As per latest message, what now?"},
            ]
        )

        assert_that(result, contains_string("Customer: My latest issue"))
        assert_that(result, contains_string("Assistant: Stop using the laptop"))
        assert_that(result, contains_string("Customer: As per latest message"))
        assert_that("\n" in result, is_(True))

    def test_given_long_history_when_formatting_then_keeps_recent_conversation_context(
        self,
    ):
        chain = RAGChain.__new__(RAGChain)

        result = chain._format_chat_history(
            [
                {"role": "user", "content": "old message " * 500},
                {"role": "assistant", "content": "previous answer"},
                {"role": "user", "content": "latest message"},
            ]
        )

        assert_that(result, contains_string("Assistant: previous answer"))
        assert_that(result, contains_string("Customer: latest message"))
        assert_that(len(result) <= 3010, is_(True))
