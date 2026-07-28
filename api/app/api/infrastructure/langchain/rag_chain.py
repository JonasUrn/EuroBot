import asyncio
import logging
import re
from collections.abc import AsyncIterator

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from app.api.conversation.chat_message_models import SourceReference, SourceType
from app.api.conversation.conversation_models import ConversationMode
from app.api.infrastructure.langchain.config import LangChainConfig
from app.api.infrastructure.langchain.embeddings import EmbeddingsService
from app.api.infrastructure.langchain.llm import get_llm
from app.api.infrastructure.langchain.vector_store import (
    get_vector_store,
    require_enterprise_id,
)
from app.api.infrastructure.language import detect_supported_language

logger = logging.getLogger(__name__)

SOURCE_SNIPPET_MAX_CHARS = 2000
CHAT_HISTORY_MAX_CHARS = 3000


class RAGChain:
    def __init__(
        self,
        enterprise_id: str,
        llm_provider: str | None = None,
        llm_model: str | None = None,
        llm_api_key: str | None = None,
        embedding_api_key: str | None = None,
    ):
        # Validate the tenant before spending anything on provider clients.
        self._enterprise_id = require_enterprise_id(enterprise_id)
        self.llm = get_llm(
            streaming=True,
            provider=llm_provider,
            model=llm_model,
            api_key=llm_api_key,
        )
        # Create vector store directly (not using FastAPI DI). The retriever is
        # built per request because its tenant filter depends on the mode.
        embeddings_service = EmbeddingsService(api_key=embedding_api_key)
        self._vector_store = get_vector_store(embeddings_service)
        self.sources: list[SourceReference] = []
        self._setup_chain()

    def _setup_chain(self):
        self.prompt = ChatPromptTemplate.from_template(LangChainConfig.SYSTEM_PROMPT)
        self.chain = self.prompt | self.llm | StrOutputParser()

    def _format_docs(self, docs) -> str:
        if not docs:
            return "No relevant documents found."

        chunks: list[str] = []
        total_chars = 0
        max_context_chars = max(int(LangChainConfig.MAX_CONTEXT_CHARS), 1000)

        for doc in docs:
            content = doc.page_content.strip()
            if not content:
                continue
            remaining = max_context_chars - total_chars
            if remaining <= 0:
                break
            chunk = content[:remaining]
            chunks.append(chunk)
            total_chars += len(chunk)

        return "\n\n".join(chunks) if chunks else "No relevant documents found."

    def _build_sources(self, docs) -> list[SourceReference]:
        sources: list[SourceReference] = []
        seen_source_ids: set[str] = set()

        for doc in docs or []:
            metadata = getattr(doc, "metadata", {}) or {}
            document_id = metadata.get("document_id")
            if not document_id:
                continue

            raw_type = str(metadata.get("type", "")).lower()
            source_type = (
                SourceType.KNOWLEDGE
                if raw_type == "conversation_knowledge"
                else SourceType.DOCUMENT
            )
            source_id = str(metadata.get("source_id") or document_id)
            if source_id in seen_source_ids:
                continue
            seen_source_ids.add(source_id)

            conversation_id = metadata.get("conversation_id")
            if source_type == SourceType.KNOWLEDGE:
                filename = metadata.get("filename") or (
                    f"knowledge-{conversation_id or source_id}.md"
                )
                display_name = metadata.get("display_name") or (
                    f"Knowledge base entry ({conversation_id})"
                    if conversation_id
                    else "Knowledge base entry"
                )
            else:
                filename = metadata.get("filename") or document_id
                display_name = metadata.get("display_name") or filename

            if not filename:
                continue

            snippet = re.sub(r"\s+", " ", getattr(doc, "page_content", "").strip())
            sources.append(
                SourceReference(
                    document_id=document_id,
                    source_id=source_id,
                    source_type=source_type,
                    filename=filename,
                    display_name=display_name,
                    content_type=metadata.get("content_type"),
                    conversation_id=conversation_id,
                    snippet=snippet[:SOURCE_SNIPPET_MAX_CHARS] if snippet else None,
                )
            )

        return sources

    def _format_chat_history(self, chat_history: list[dict] | None) -> str:
        if not chat_history:
            return "No previous messages in this conversation."

        role_labels = {
            "user": "Customer",
            "assistant": "Assistant",
            "employee": "Support specialist",
        }
        lines: list[str] = []
        total_chars = 0

        for message in reversed(chat_history):
            content = str(message.get("content") or "").strip()
            if not content:
                continue

            role = str(message.get("role") or "").lower()
            label = role_labels.get(role, "Message")
            normalized_content = re.sub(r"\s+", " ", content)
            line = f"{label}: {normalized_content}"
            remaining = CHAT_HISTORY_MAX_CHARS - total_chars
            if remaining <= 0:
                break
            if len(line) > remaining:
                line = line[:remaining].rstrip()
            lines.append(line)
            total_chars += len(line)

        if not lines:
            return "No previous messages in this conversation."

        return "\n".join(reversed(lines))

    def _assert_no_cross_tenant_docs(self, docs, enterprise_id: str) -> list:
        """Defence in depth: one foreign chunk invalidates the whole result set."""
        leaked = [
            doc
            for doc in docs
            if enterprise_id
            not in (
                (getattr(doc, "metadata", {}) or {}).get("enterprise_id"),
                (getattr(doc, "metadata", {}) or {}).get("org_id"),
            )
        ]
        if not leaked:
            return list(docs)

        logger.error(
            "ALERT cross-tenant vector leak: dropping all %s results for "
            "enterprise_id=%s; offending enterprise_ids=%s",
            len(docs),
            enterprise_id,
            sorted(
                {
                    str((getattr(doc, "metadata", {}) or {}).get("enterprise_id"))
                    for doc in leaked
                }
            ),
        )
        return []

    async def astream(
        self,
        query: str,
        enterprise_id: str,
        chat_history: list[dict] = None,
        conversation_mode: ConversationMode | str = ConversationMode.CUSTOMER,
        response_language: str | None = None,
    ) -> AsyncIterator[str]:
        tenant = require_enterprise_id(enterprise_id)
        if tenant != self._enterprise_id:
            raise ValueError(
                "enterprise_id does not match the one this RAGChain was built for; "
                "refusing to retrieve"
            )

        mode = (
            ConversationMode.INTERNAL
            if conversation_mode == ConversationMode.INTERNAL
            or conversation_mode == "internal"
            else ConversationMode.CUSTOMER
        )
        language = response_language or detect_supported_language(query)

        if not self._vector_store:
            docs = []
        else:
            top_k = max(int(LangChainConfig.RETRIEVER_TOP_K), 1)
            # The tenant (and internal_use_only) filter is applied server-side by
            # Chroma before similarity scoring, so top_k is spent on this
            # tenant's own chunks.
            retriever = self._vector_store.as_retriever(
                tenant,
                include_internal=mode == ConversationMode.INTERNAL,
                k=top_k,
            )

            docs = await asyncio.to_thread(
                retriever.invoke,
                query,
            )

            docs = self._assert_no_cross_tenant_docs(docs, tenant)

            if mode != ConversationMode.INTERNAL:
                # Second belt behind the server-side internal_use_only filter.
                docs = [
                    doc
                    for doc in docs
                    if not (getattr(doc, "metadata", {}) or {}).get(
                        "internal_use_only", False
                    )
                ]

            docs = docs[:top_k]
        self.sources = self._build_sources(docs)

        context = self._format_docs(docs)

        # Use the appropriate system prompt based on conversation mode
        system_prompt = (
            LangChainConfig.INTERNAL_SYSTEM_PROMPT
            if mode == ConversationMode.INTERNAL
            else LangChainConfig.SYSTEM_PROMPT
        )
        prompt = ChatPromptTemplate.from_template(system_prompt)
        chain = prompt | self.llm | StrOutputParser()

        formatted_history = self._format_chat_history(chat_history)
        async for chunk in chain.astream(
            {
                "context": context,
                "chat_history": formatted_history,
                "question": query,
                "response_language": language,
            }
        ):
            yield chunk

    def determine_response_type(self, response: str) -> str:
        no_data_indicators = [
            "don't have the relevant",
            "don't have any relevant",
            "don't have enough information",
            "do not have enough information",
            "do not have information",
            "i do not have information",
            "i do not have access to",
            "i don't have access to",
            "cannot find that information",
            "can't find that information",
            "no relevant documentation",
            "contact our support team",
            "contact support",
            "support specialist",
            "unable to find",
            "no information available",
            "i'm not sure",
            "i cannot answer",
            "i can't answer",
            "neturiu aktualios",
            "neturiu informacijos",
            "negaliu atsakyti",
            "pagalbos specialist",
            "klientų aptarnavimo specialist",
        ]

        response_lower = response.lower()

        for indicator in no_data_indicators:
            if indicator in response_lower:
                return "not_answered"

        return "answered"


def get_rag_chain(
    enterprise_id: str,
    llm_provider: str | None = None,
    llm_model: str | None = None,
    llm_api_key: str | None = None,
    embedding_api_key: str | None = None,
) -> RAGChain:
    return RAGChain(
        enterprise_id=enterprise_id,
        llm_provider=llm_provider,
        llm_model=llm_model,
        llm_api_key=llm_api_key,
        embedding_api_key=embedding_api_key,
    )
