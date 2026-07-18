from __future__ import annotations

import asyncio
import inspect
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException
from langchain_core.documents import Document as LangChainDocument
from langchain_core.messages import HumanMessage, SystemMessage

from app.api.conversation.chat_message_repository import ChatMessageRepository
from app.api.conversation.conversation_repository import ConversationRepository
from app.api.conversation_knowledge.models import (
    ConversationKnowledgeListResponse,
    ConversationKnowledgeResponse,
)
from app.api.conversation_knowledge.repository import ConversationKnowledgeRepository
from app.api.infrastructure.langchain.llm import get_llm
from app.api.infrastructure.langchain.vector_store import (
    VectorStoreAdapter,
    get_vector_store,
)

_SYSTEM_PROMPT = """You are a knowledge base specialist. Analyze a customer support conversation and produce a reusable knowledge entry.

Steps:
1. REMOVE all personal and case-specific information. This includes, but is not limited to:
   - Names (first, last, full) → [CUSTOMER] or [EMPLOYEE]
   - Email addresses → [EMAIL]
   - Phone numbers → [PHONE]
   - Personal identification codes, passport numbers, SSNs → [ID]
   - Physical addresses, postal codes → [ADDRESS]
   - Order numbers, invoice numbers, ticket IDs, transaction IDs → [REFERENCE]
   - Account numbers, customer IDs, subscription IDs → [REFERENCE]
   - Dates of birth or any date tied to a specific person → [DATE]
   - Any other detail that could identify a specific person or their specific case

   Replace every instance before writing the output. The goal is that the resulting text contains zero information that could link back to any individual customer or specific support case.

2. Output ONLY the following markdown structure (no preamble):

## Question
[Generic restatement of the customer's problem, applicable to any similar customer]

## Answer
[Detailed resolution — steps taken, policies cited, information given. Enough for an AI to help future customers.]

## Knowledge Summary
[3–7 bullet points of key reusable facts, policies, or procedures]"""


class ConversationKnowledgeService:
    def __init__(
        self,
        repository: Annotated[ConversationKnowledgeRepository, Depends()],
        conversation_repo: Annotated[ConversationRepository, Depends()],
        message_repo: Annotated[ChatMessageRepository, Depends()],
        vector_store: Annotated[VectorStoreAdapter, Depends(get_vector_store)],
    ):
        self.repository = repository
        self.conversation_repo = conversation_repo
        self.message_repo = message_repo
        self.vector_store = vector_store

    async def add_to_knowledge_base(
        self,
        conversation_id: str,
        enterprise_id: str,
        created_by_id: str,
        created_by_email: str,
    ) -> ConversationKnowledgeResponse:
        conversation = await self.conversation_repo.get_by_id(conversation_id)
        if not conversation or conversation.get("enterprise_id") != enterprise_id:
            raise HTTPException(status_code=404, detail="Conversation not found")

        if conversation.get("status") != "closed":
            raise HTTPException(
                status_code=400,
                detail="Only closed conversations can be added to the knowledge base",
            )

        existing = await self.repository.get_by_conversation_id(
            conversation_id, enterprise_id
        )
        if existing:
            raise HTTPException(
                status_code=409,
                detail="This conversation has already been added to the knowledge base",
            )

        # get_by_conversation returns (list[dict], int); fetch up to 500 messages
        messages, _ = await self.message_repo.get_by_conversation(
            conversation_id, skip=0, limit=500
        )
        transcript = self._format_transcript(messages)
        summary_markdown = await self._generate_summary(transcript)

        knowledge_data = {
            "enterprise_id": enterprise_id,
            "conversation_id": conversation_id,
            "summary_markdown": summary_markdown,
            "created_by_id": created_by_id,
            "created_by_email": created_by_email,
            "created_at": datetime.now(UTC),
        }
        created = await self.repository.create(knowledge_data)
        knowledge_id = created["id"]

        await self._index_in_vector_store(
            knowledge_id, enterprise_id, conversation_id, summary_markdown
        )

        return ConversationKnowledgeResponse(**created)

    async def list(
        self, enterprise_id: str, page: int = 1, page_size: int = 20
    ) -> ConversationKnowledgeListResponse:
        skip = (page - 1) * page_size
        items, total = await self.repository.get_by_enterprise(
            enterprise_id, skip=skip, limit=page_size
        )
        return ConversationKnowledgeListResponse(
            items=[ConversationKnowledgeResponse(**item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    async def get_by_conversation(
        self, conversation_id: str, enterprise_id: str
    ) -> ConversationKnowledgeResponse:
        entry = await self.repository.get_by_conversation_id(
            conversation_id, enterprise_id
        )
        if not entry:
            raise HTTPException(
                status_code=404,
                detail="No knowledge entry for this conversation",
            )
        return ConversationKnowledgeResponse(**entry)

    async def delete(self, knowledge_id: str, enterprise_id: str) -> None:
        entry = await self.repository.get_by_id(knowledge_id)
        if not entry or entry.get("enterprise_id") != enterprise_id:
            raise HTTPException(status_code=404, detail="Knowledge entry not found")

        await self._delete_from_vector_store(knowledge_id)
        await self.repository.delete(knowledge_id)

    async def delete_all(self, enterprise_id: str) -> int:
        items, _ = await self.repository.get_by_enterprise(
            enterprise_id, skip=0, limit=10000
        )
        for item in items:
            await self._delete_from_vector_store(item["id"])
        deleted = await self.repository.delete_by_enterprise(enterprise_id)
        return deleted

    def _format_transcript(self, messages: list[dict]) -> str:
        role_labels = {"user": "CUSTOMER", "assistant": "BOT", "employee": "EMPLOYEE"}
        lines = []
        for msg in messages:
            role = role_labels.get(msg.get("role", ""), "UNKNOWN")
            content = msg.get("content", "").strip()
            if content:
                lines.append(f"[{role}]: {content}")
        return "\n".join(lines)

    async def _generate_summary(self, transcript: str) -> str:
        llm = get_llm(streaming=False)
        response = await llm.ainvoke(
            [
                SystemMessage(content=_SYSTEM_PROMPT),
                HumanMessage(content=f"Conversation transcript:\n\n{transcript}"),
            ]
        )
        return response.content

    async def _index_in_vector_store(
        self,
        knowledge_id: str,
        enterprise_id: str,
        conversation_id: str,
        summary_markdown: str,
    ) -> None:
        doc = LangChainDocument(
            page_content=summary_markdown,
            metadata={
                "document_id": knowledge_id,
                "source_id": knowledge_id,
                "enterprise_id": enterprise_id,
                "org_id": enterprise_id,
                "type": "conversation_knowledge",
                "conversation_id": conversation_id,
                "filename": f"knowledge-{conversation_id}.md",
                "display_name": f"Knowledge base entry ({conversation_id})",
                "content_type": "text/markdown",
            },
        )
        max_attempts = 3
        for attempt in range(1, max_attempts + 1):
            try:
                await self.vector_store.aadd_documents([doc], ids=[knowledge_id])
                return
            except Exception as e:
                message = str(e).lower()
                is_rate_limit = (
                    "rate limit" in message
                    or "too many requests" in message
                    or "429" in message
                )
                if not is_rate_limit or attempt == max_attempts:
                    if is_rate_limit:
                        raise HTTPException(
                            status_code=429,
                            detail="Embedding service rate limit reached. Please retry shortly.",
                        ) from e
                    raise
                await asyncio.sleep(2**attempt)

    async def _delete_from_vector_store(self, knowledge_id: str) -> None:
        try:
            collection = getattr(self.vector_store, "_collection", None)
            if collection is not None and hasattr(collection, "delete_many"):
                delete_filter = {
                    "$or": [
                        {"document_id": knowledge_id},
                        {"metadata.document_id": knowledge_id},
                    ]
                }
                delete_many = collection.delete_many
                if inspect.iscoroutinefunction(delete_many):
                    await delete_many(delete_filter)
                else:
                    await asyncio.to_thread(delete_many, delete_filter)
                return

            delete_document = getattr(self.vector_store, "delete_document", None)
            if callable(delete_document):
                result = delete_document(knowledge_id)
                if inspect.isawaitable(result):
                    await result
                return

            raise RuntimeError("Vector store deletion capability is not configured")
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail="Failed to delete knowledge vectors. Please retry.",
            ) from e
