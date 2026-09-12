import json
import logging
import re
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Annotated
from urllib.parse import quote, urlencode

from fastapi import Depends

from app.api.audit.service import AuditService
from app.api.conversation.chat_message_models import (
    AnswerType,
    AssistantResponseType,
    ChatHistoryResponse,
    ChatMessageResponse,
    MessageRole,
    SourceReference,
)
from app.api.conversation.chat_message_repository import ChatMessageRepository
from app.api.conversation.conversation_models import (
    ConversationMode,
    ConversationResponse,
    ConversationStatus,
)
from app.api.conversation.conversation_repository import ConversationRepository
from app.api.conversation.enterprise_events_manager import (
    manager as enterprise_events_manager,
)
from app.api.conversation.websocket_manager import manager
from app.api.enterprise_settings.models import EscalationMode
from app.api.enterprise_settings.service import OrgSettingsService
from app.api.infrastructure.cost_calculator import calculate_reply_cost
from app.api.infrastructure.langchain.config import LangChainConfig
from app.api.infrastructure.langchain.rag_chain import get_rag_chain
from app.api.infrastructure.langchain.title_generator import get_title_generator
from app.api.infrastructure.langchain.token_counter import get_token_counter
from app.api.infrastructure.langchain.verdict import VerdictStream, strip_marker
from app.api.infrastructure.language import (
    detect_explicit_language_request,
    detect_supported_language,
)
from app.api.infrastructure.languages import normalize_language, strings_for
from app.api.notifications.models import NotificationType
from app.api.notifications.service import NotificationService
from app.api.pii.masker import unmask
from app.api.pii.service import PiiService
from app.api.pii.stream import UnmaskingStream
from app.api.user.models import UserRole
from app.config import config

logger = logging.getLogger(__name__)


class ChatMessageService:
    def __init__(
        self,
        message_repository: Annotated[ChatMessageRepository, Depends()],
        conversation_repository: Annotated[ConversationRepository, Depends()],
        org_settings_service: Annotated[OrgSettingsService, Depends()],
        notification_service: Annotated[NotificationService, Depends()],
        pii: Annotated[PiiService, Depends()],
        audit: Annotated[AuditService, Depends()],
    ):
        self.message_repository = message_repository
        self.conversation_repository = conversation_repository
        self.org_settings_service = org_settings_service
        self.notification_service = notification_service
        self.pii = pii
        self.audit = audit

    async def get_chat_history(
        self,
        conversation_id: str,
        page: int = 1,
        page_size: int = 50,
        viewer_role: UserRole | None = None,
        viewer_enterprise_id: str | None = None,
        force_preview: bool = False,
    ) -> ChatHistoryResponse:
        skip = (page - 1) * page_size

        messages, total = await self.message_repository.get_by_conversation(
            conversation_id=conversation_id, skip=skip, limit=page_size
        )
        include_sources = True
        include_highlights = True
        if force_preview:
            include_sources = True
            include_highlights = True
        elif viewer_role and viewer_enterprise_id:
            include_sources = (
                await self.org_settings_service.can_role_view_reference_docs(
                    viewer_enterprise_id, viewer_role
                )
            )
            include_highlights = (
                await self.org_settings_service.can_role_view_reference_highlights(
                    viewer_enterprise_id, viewer_role
                )
            )

        responses = [
            self._to_response(
                m,
                include_sources=include_sources,
                include_highlights=include_highlights,
            )
            for m in messages
        ]

        # Stored content is masked; this puts the real values back for whoever
        # is reading. Every caller has already established that the reader is
        # either the data subject or staff of the owning enterprise, both of
        # whom are entitled to it -- masking protects the boundary to OpenAI,
        # not the boundary to the people handling the ticket. Once the vault's
        # 24h TTL has passed the placeholders stay, and the transcript is
        # permanently minimised.
        contents = await self.pii.unmask_all(
            [response.content for response in responses],
            conversation_id=conversation_id,
        )
        for response, content in zip(responses, contents, strict=True):
            response.content = content

        return ChatHistoryResponse(
            messages=responses,
            total=total,
            page=page,
            page_size=page_size,
            has_more=(skip + len(messages)) < total,
        )

    async def send_employee_message(
        self, conversation_id: str, enterprise_id: str, content: str
    ) -> ChatMessageResponse:
        # Masked for the same reason user messages are: employee replies are
        # replayed to the LLM as conversation history, so an address typed by
        # an agent would otherwise reach the provider on the next turn.
        masked_content, mapping = await self.pii.mask(
            content,
            conversation_id=conversation_id,
            enterprise_id=enterprise_id,
        )
        message_dict = await self._save_message(
            conversation_id=conversation_id,
            enterprise_id=enterprise_id,
            role=MessageRole.EMPLOYEE,
            content=masked_content,
        )
        message_response = self._to_response(message_dict)
        message_response.content = unmask(message_response.content, mapping)

        await manager.broadcast(
            {
                "type": "message",
                "id": message_response.id,
                "conversation_id": message_response.conversation_id,
                "enterprise_id": message_response.enterprise_id,
                "role": message_response.role.value,
                "content": message_response.content,
                "response_type": (
                    message_response.response_type.value
                    if message_response.response_type
                    else None
                ),
                "answer_type": (
                    message_response.answer_type.value
                    if message_response.answer_type
                    else None
                ),
                "total_tokens": message_response.total_tokens,
                "model_provider": message_response.model_provider,
                "model_name": message_response.model_name,
                "ai_generated": message_response.ai_generated,
                "created_at": message_response.created_at.isoformat(),
            },
            conversation_id,
        )

        conversation = await self.conversation_repository.get_by_id(conversation_id)
        if conversation:
            await self._broadcast_conversation_upsert_if_valid(
                conversation=conversation,
                enterprise_id=enterprise_id,
            )
        return message_response

    async def stream_assistant_response(
        self,
        conversation_id: str,
        enterprise_id: str,
        user_message: str,
        requester_role: UserRole,
        conversation_mode: ConversationMode = ConversationMode.CUSTOMER,
    ) -> AsyncIterator[str]:
        user_message_at = datetime.now(UTC)

        # Everything from here on works on the masked form: what is persisted,
        # what is embedded, what is sent to the LLM and what is written into a
        # notification preview. `user_message` itself is used only where the
        # data stays inside this process or goes to the conversation's own
        # participants. `mapping` covers the whole conversation, not just this
        # message, so the model can echo a token minted three turns ago.
        masked_message, mapping = await self.pii.mask(
            user_message,
            conversation_id=conversation_id,
            enterprise_id=enterprise_id,
        )

        try:
            await self._save_message(
                conversation_id=conversation_id,
                enterprise_id=enterprise_id,
                role=MessageRole.USER,
                content=masked_message,
            )
        except Exception:
            logger.exception("Failed to save user message")
            error_event = json.dumps(
                {
                    "error": "An unexpected error occurred. Please try again.",
                    "done": True,
                }
            )
            yield error_event
            return

        try:
            await self.conversation_repository.update_last_user_message_at(
                conversation_id, user_message_at
            )
        except Exception:
            logger.warning(
                "Failed to update last_user_message_at for conversation %s",
                conversation_id,
            )

        # Unmasked on purpose. This broadcast is transient, never stored, and
        # goes only to the participants of this conversation -- the customer
        # themselves and the employee handling their ticket, both of whom are
        # entitled to see it. Masking here would break live handoff without
        # protecting anything.
        await manager.broadcast(
            {
                "type": "message",
                "role": MessageRole.USER.value,
                "content": user_message,
            },
            conversation_id,
        )

        conversation = await self.conversation_repository.get_by_id(conversation_id)
        if conversation:
            await self._broadcast_conversation_upsert_if_valid(
                conversation=conversation,
                enterprise_id=enterprise_id,
            )
            if conversation.get(
                "status"
            ) == ConversationStatus.EMPLOYEE.value and conversation.get(
                "assigned_employee_id"
            ):
                await self.notification_service.notify_user(
                    user_id=conversation["assigned_employee_id"],
                    enterprise_id=enterprise_id,
                    notification_type=NotificationType.NEW_MESSAGE,
                    conversation_id=conversation_id,
                    preview_text=masked_message[:120],
                )

        message_count = await self.message_repository.count_by_conversation(
            conversation_id
        )
        should_generate_title = (
            message_count == 1
            if conversation_mode == ConversationMode.INTERNAL
            else message_count == 2
        )
        if should_generate_title:
            await self._generate_and_set_title(conversation_id, masked_message)

        conversation = await self.conversation_repository.get_by_id(conversation_id)
        response_language = await self._response_language_for(
            enterprise_id, masked_message, conversation=conversation
        )

        if conversation and conversation.get("status") in (
            ConversationStatus.OPEN.value,
            ConversationStatus.EMPLOYEE.value,
        ):
            final_event = json.dumps(
                {
                    "content": "",
                    "done": True,
                    "response_type": "neutral",
                    "answer_type": "answer",
                }
            )
            yield f"data: {final_event}\n\n"
            return

        if self._is_live_support_request(masked_message):
            # An explicit request for a person is a separate trigger from the
            # answerability verdict (D5), but it lands in the same place: in
            # AI-only mode there is no queue to join, so it gets the fallback.
            content, response_type, answer_type = await self._unanswered_outcome(
                enterprise_id, response_language
            )
            await self._save_message(
                conversation_id=conversation_id,
                enterprise_id=enterprise_id,
                role=MessageRole.ASSISTANT,
                content=content,
                response_type=response_type,
                answer_type=answer_type,
                total_tokens=None,
            )
            handoff_event = json.dumps(
                {
                    "content": content,
                    "done": True,
                    "response_type": response_type.value,
                    "answer_type": answer_type.value,
                    "total_tokens": None,
                }
            )
            yield f"data: {handoff_event}\n\n"
            return

        token_counter = get_token_counter()

        if not await self.org_settings_service.ensure_can_reply(enterprise_id):
            logger.warning("Reply limit reached for enterprise_id=%s", enterprise_id)
            content, response_type, answer_type = await self._unanswered_outcome(
                enterprise_id, response_language
            )
            await self._save_message(
                conversation_id=conversation_id,
                enterprise_id=enterprise_id,
                role=MessageRole.ASSISTANT,
                content=content,
                response_type=response_type,
                answer_type=answer_type,
                total_tokens=None,
            )
            handoff_event = json.dumps(
                {
                    "content": content,
                    "done": True,
                    "response_type": response_type.value,
                    "answer_type": answer_type.value,
                }
            )
            yield f"data: {handoff_event}\n\n"
            return

        history = await self.message_repository.get_recent_for_context(conversation_id)
        history_dicts = [{"role": m["role"], "content": m["content"]} for m in history]
        try:
            rag_chain = get_rag_chain(
                enterprise_id=enterprise_id,
                llm_provider=config["model_provider"],
                llm_model=config["model_name"],
            )
        except Exception as e:
            # Type only: provider errors on this path can carry the prompt,
            # which contains the user's message and retrieved document text.
            logger.error("Error initializing assistant chain: %s", type(e).__name__)
            content, response_type, answer_type = await self._unanswered_outcome(
                enterprise_id, response_language
            )
            handoff_event = json.dumps(
                {
                    "content": content,
                    "done": True,
                    "response_type": response_type.value,
                    "answer_type": answer_type.value,
                }
            )
            yield f"data: {handoff_event}\n\n"
            return

        full_response = ""
        sources: list[SourceReference] = []
        # The model streams placeholders back, and they split across chunks.
        # This holds a chunk boundary back until it can no longer be the start
        # of one, so `{Em` never reaches the browser.
        unmasking = UnmaskingStream(mapping)
        # The model leads with `[[ANSWERED]]` / `[[NOT_ANSWERED]]`. This holds
        # the first few characters back long enough to read and remove it, so
        # the marker never reaches the client. Sits before the unmasker
        # because it operates on the raw model text.
        verdict_stream = VerdictStream()

        try:
            async for chunk in rag_chain.astream(
                query=masked_message,
                enterprise_id=enterprise_id,
                chat_history=history_dicts,
                conversation_mode=conversation_mode,
                response_language=response_language,
            ):
                # `full_response` stays masked: it is what gets persisted and
                # what the citation matching runs against.
                full_response += chunk
                visible = unmasking.feed(verdict_stream.feed(chunk))
                if visible:
                    event_data = json.dumps({"content": visible, "done": False})
                    yield f"data: {event_data}\n\n"

            trailing = unmasking.feed(verdict_stream.flush()) + unmasking.flush()
            if trailing:
                event_data = json.dumps({"content": trailing, "done": False})
                yield f"data: {event_data}\n\n"

            # `full_response` accumulated the raw stream, marker included.
            # Strip it here so it never reaches persistence, citation matching
            # or the token count.
            marker_verdict, full_response = strip_marker(full_response)
            if marker_verdict is None:
                marker_verdict = verdict_stream.verdict

            sources = getattr(rag_chain, "sources", []) or []

            if not full_response:
                content, response_type, answer_type = await self._unanswered_outcome(
                    enterprise_id, response_language
                )
                final_event = json.dumps(
                    {
                        "content": content,
                        "done": True,
                        "response_type": response_type.value,
                        "answer_type": answer_type.value,
                        "sources": [],
                    }
                )
                await self._save_message(
                    conversation_id=conversation_id,
                    enterprise_id=enterprise_id,
                    role=MessageRole.ASSISTANT,
                    content=content,
                    response_type=response_type,
                    answer_type=answer_type,
                    total_tokens=None,
                    sources=[],
                )
                yield f"data: {final_event}\n\n"
                return

            # The marker is the primary signal. `determine_response_type` --
            # 25 hardcoded substrings, English and Lithuanian only -- is kept
            # as the backstop for a model that ignored the instruction, so
            # that degrades to the old behaviour rather than to "always
            # answered".
            if marker_verdict == "NOT_ANSWERED":
                raw_response_type = AssistantResponseType.NOT_ANSWERED.value
            elif marker_verdict == "ANSWERED":
                raw_response_type = AssistantResponseType.ANSWERED.value
            else:
                raw_response_type = rag_chain.determine_response_type(full_response)
            response_type = raw_response_type
            if (
                conversation_mode == ConversationMode.INTERNAL
                and raw_response_type == AssistantResponseType.NOT_ANSWERED.value
            ):
                response_type = AssistantResponseType.NEUTRAL.value
            fallback_content: str | None = None
            if response_type == AssistantResponseType.NOT_ANSWERED.value:
                (
                    outcome_content,
                    _outcome_response_type,
                    answer_type,
                ) = await self._unanswered_outcome(enterprise_id, response_language)
                if answer_type == AnswerType.FALLBACK_NOTICE:
                    # D6: appended after the reply, not substituted for it. The
                    # model's "I do not have that information" text is often
                    # partially useful and has already been paid for.
                    fallback_content = outcome_content
            else:
                answer_type = AnswerType.ANSWER
            system_prompt = (
                LangChainConfig.INTERNAL_SYSTEM_PROMPT
                if conversation_mode == ConversationMode.INTERNAL
                else LangChainConfig.SYSTEM_PROMPT
            )
            # Counted on the masked text because that is what was actually sent
            # to the provider and therefore what is actually billed.
            total_tokens = token_counter.calculate_total_tokens(
                prompt=masked_message,
                completion=full_response,
                system_prompt=system_prompt,
            )
            input_tokens = token_counter.count_tokens(
                " ".join(
                    [
                        system_prompt,
                        masked_message,
                        *[m["content"] for m in history_dicts],
                    ]
                )
            )
            output_tokens = token_counter.count_tokens(full_response)
            reply_cost = calculate_reply_cost(
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                provider=config["model_provider"],
                model=config["model_name"],
            )
            await self.org_settings_service.add_usage_cost(
                enterprise_id, reply_cost=reply_cost
            )

            if raw_response_type == AssistantResponseType.ANSWERED.value:
                attributed_response, attributed_sources = self._append_source_citations(
                    full_response,
                    sources,
                )
            else:
                attributed_response = full_response
                attributed_sources = []
            if conversation_mode == ConversationMode.INTERNAL:
                can_view_sources = True
                can_view_highlights = True
            else:
                can_view_sources = (
                    await self.org_settings_service.can_role_view_reference_docs(
                        enterprise_id, requester_role
                    )
                )
                can_view_highlights = (
                    await self.org_settings_service.can_role_view_reference_highlights(
                        enterprise_id, requester_role
                    )
                )
            response_content = (
                attributed_response
                if can_view_sources and can_view_highlights
                else self._strip_source_links(attributed_response)
            )
            response_sources = attributed_sources if can_view_sources else []

            await self._save_message(
                conversation_id=conversation_id,
                enterprise_id=enterprise_id,
                role=MessageRole.ASSISTANT,
                content=attributed_response,
                response_type=AssistantResponseType(response_type),
                answer_type=answer_type,
                total_tokens=total_tokens,
                sources=attributed_sources,
            )

            # Re-hydration is the last thing that happens before the yield, after
            # citation anchors and source links have been resolved against the
            # masked text. Doing it earlier would let a real email address end
            # up inside a `#source?highlight=` URL.
            final_event = json.dumps(
                {
                    "content": unmask(response_content, mapping),
                    "done": True,
                    "response_type": response_type,
                    "answer_type": answer_type.value,
                    "total_tokens": total_tokens,
                    "sources": [
                        source.model_dump(mode="json") for source in response_sources
                    ],
                }
            )
            yield f"data: {final_event}\n\n"

            if fallback_content:
                # A second assistant message. Conversation status stays `bot`,
                # so the visitor can keep chatting -- AI-only mode ends the
                # exchange gracefully rather than closing it.
                await self._save_message(
                    conversation_id=conversation_id,
                    enterprise_id=enterprise_id,
                    role=MessageRole.ASSISTANT,
                    content=fallback_content,
                    response_type=AssistantResponseType.NOT_ANSWERED,
                    answer_type=AnswerType.FALLBACK_NOTICE,
                    total_tokens=None,
                    sources=[],
                )
                fallback_event = json.dumps(
                    {
                        "content": fallback_content,
                        "done": True,
                        "response_type": AssistantResponseType.NOT_ANSWERED.value,
                        "answer_type": AnswerType.FALLBACK_NOTICE.value,
                        "sources": [],
                    }
                )
                yield f"data: {fallback_event}\n\n"

        except Exception as e:
            # Type only: this wraps the whole streaming path, so the exception
            # text can contain prompt, message or retrieved document content.
            logger.error("Error streaming assistant response: %s", type(e).__name__)
            content, response_type, answer_type = await self._unanswered_outcome(
                enterprise_id, response_language
            )
            await self._save_message(
                conversation_id=conversation_id,
                enterprise_id=enterprise_id,
                role=MessageRole.ASSISTANT,
                content=content,
                response_type=response_type,
                answer_type=answer_type,
                total_tokens=None,
                sources=[],
            )
            handoff_event = json.dumps(
                {
                    "content": content,
                    "done": True,
                    "response_type": response_type.value,
                    "answer_type": answer_type.value,
                    "sources": [],
                }
            )
            yield f"data: {handoff_event}\n\n"

    def _is_live_support_request(self, user_message: str) -> bool:
        normalized = user_message.lower()
        patterns = [
            r"\blive\s+(agent|support|person|human)\b",
            r"\bhuman\s+(agent|support|representative|person)\b",
            r"\b(real|actual)\s+(person|human)\b",
            r"\bspeak\s+to\s+(an?\s+)?(agent|human|person|representative)\b",
            r"\bconnect\s+me\s+to\s+(an?\s+)?(agent|human|person|support)\b",
            r"\btransfer\s+me\b",
            r"\bescalat(e|ion)\b",
            r"\bcustomer\s+support\b",
            # Lithuanian. The primary market, so an English-only escape route
            # meant the §6 human-handoff was unreachable for most users unless
            # they happened to type in English. Written to tolerate the case
            # endings the words actually appear in (`žmogumi`, `žmogaus`,
            # `operatoriumi`), which is why each stem is left open-ended.
            r"\bsu\s+žmogumi\b",
            r"\bgyv(as|u|o)\s+žmog\w*\b",
            r"\bžmog\w*\s+(pagalb\w*|aptarnavim\w*)\b",
            r"\b(operatori\w+|konsultant\w+|specialist\w+|darbuotoj\w+)\b",
            r"\b(kalbėti|pakalbėti|sujungti|sujunkite)\b.*\bžmog\w*\b",
            r"\bnoriu\s+žmog\w*\b",
            r"\bklientų\s+aptarnavim\w*\b",
        ]
        return any(re.search(pattern, normalized) for pattern in patterns)

    async def _response_language_for(
        self,
        enterprise_id: str,
        user_message: str,
        conversation: dict | None = None,
    ) -> str:
        """
        Resolve the reply language, most specific signal first.

        1. the conversation's own `language`, set by the visitor's picker
        2. an explicit in-message request ("answer in English") -- this turn only
        3. the organisation's default
        4. detection from the message text, reached only when settings fail to
           load

        The conversation field outranks in-message detection deliberately: a
        visitor who picked a language should not have it flipped back because
        they happened to paste an English error message.
        """
        if conversation and conversation.get("language"):
            return normalize_language(conversation["language"])
        requested_language = detect_explicit_language_request(user_message)
        if requested_language:
            return requested_language
        try:
            settings = await self.org_settings_service.get_by_enterprise_id(
                enterprise_id
            )
            return normalize_language(settings.default_language)
        except Exception:
            return detect_supported_language(user_message)

    def _handoff_message_for(self, language: str) -> str:
        return strings_for(language).handoff_proposal

    async def _unanswered_outcome(
        self, enterprise_id: str, language: str
    ) -> tuple[str, AssistantResponseType, AnswerType]:
        """
        What the assistant says when it cannot answer, for this organisation.

        `stream_assistant_response` reached this situation from five separate
        places -- the live-support phrase, the trial reply-cost limit, RAG
        chain initialisation failure, an empty model response, and the
        catch-all around the streaming loop -- and each hand-built its own
        handoff event. Consulting the escalation mode in one place is what
        makes the mode switch apply everywhere rather than only on the path
        someone remembered to update; without it an AI-only org would still
        queue a ticket the first time the provider errored.

        Paths 2, 3 and 5 are failure conditions rather than "the assistant does
        not know". In AI-only mode the fallback is still the right response:
        there is nobody to escalate to either way.

        Falls back to a handoff proposal if the settings cannot be read. That
        is the safer direction: offering a person who may not arrive beats
        silently swallowing the request.
        """
        try:
            settings = await self.org_settings_service.get_by_enterprise_id(
                enterprise_id
            )
        except Exception:
            logger.warning("Could not read escalation mode; proposing handoff")
            return (
                self._handoff_message_for(language),
                AssistantResponseType.NOT_ANSWERED,
                AnswerType.HANDOFF_PROPOSAL,
            )

        if settings.escalation_mode != EscalationMode.AI_ONLY:
            return (
                self._handoff_message_for(language),
                AssistantResponseType.NOT_ANSWERED,
                AnswerType.HANDOFF_PROPOSAL,
            )

        # Saving AI-only mode requires a non-empty message for every enabled
        # language (D3), so this lookup should always hit. The fallbacks below
        # cover the case where the language was enabled and the mode saved by
        # different writers, and they still never leave the visitor at a dead
        # end.
        message = (settings.fallback_messages.get(language) or "").strip()
        if not message:
            message = (
                settings.fallback_messages.get(settings.default_language) or ""
            ).strip()
        if not message:
            message = self._handoff_message_for(language)
            return (
                message,
                AssistantResponseType.NOT_ANSWERED,
                AnswerType.HANDOFF_PROPOSAL,
            )
        return (
            message,
            AssistantResponseType.NOT_ANSWERED,
            AnswerType.FALLBACK_NOTICE,
        )

    async def _save_message(
        self,
        conversation_id: str,
        enterprise_id: str,
        role: MessageRole,
        content: str,
        response_type: AssistantResponseType | None = None,
        answer_type: AnswerType | None = None,
        total_tokens: int | None = None,
        sources: list[SourceReference] | None = None,
    ) -> dict:
        now = datetime.now(UTC)
        message_dict = {
            "conversation_id": conversation_id,
            "enterprise_id": enterprise_id,
            "role": role.value,
            "content": content,
            "response_type": response_type.value if response_type else None,
            # Persisted rather than derived at read time: NOT_ANSWERED covers
            # both "shall I fetch a person?" and the AI-only fallback notice,
            # and only the latter must not pop the handoff modal. Deriving it
            # from response_type collapses the two on history reload.
            "answer_type": answer_type.value if answer_type else None,
            "total_tokens": total_tokens,
            "model_provider": (
                config["model_provider"] if role == MessageRole.ASSISTANT else None
            ),
            "model_name": (
                config["model_name"] if role == MessageRole.ASSISTANT else None
            ),
            # AI Act Art. 50(2). Stored on the message rather than derived from
            # the role at read time, so a transcript stays self-describing once
            # it leaves the system -- an exported or forwarded record carries its
            # own marking without needing our role taxonomy to interpret it.
            "ai_generated": role == MessageRole.ASSISTANT,
            "sources": [source.model_dump(mode="json") for source in sources or []],
            "created_at": now,
        }
        return await self.message_repository.create(message_dict)

    def _append_source_citations(
        self, content: str, sources: list[SourceReference]
    ) -> tuple[str, list[SourceReference]]:
        if not content.strip() or not sources:
            return content, []

        citations: list[tuple[int, int, SourceReference, str | None]] = []
        cited_highlights_by_id: dict[str, list[str]] = {}
        cited_sources_by_id: dict[str, SourceReference] = {}
        cited_source_claims: set[str] = set()

        for source in sources:
            spans = self._find_citation_spans(
                content,
                source,
                cited_claims=cited_source_claims,
            )
            if not spans:
                continue

            source_id = source.source_id or source.document_id
            source_highlights: list[str] = []

            for start, end in spans:
                if self._span_inside_existing_link(content, start, end):
                    continue
                if self._overlaps_existing_citation(citations, start, end):
                    continue

                anchor_text = content[start:end]
                source_highlight = self._source_highlight_for_claim(
                    source.snippet,
                    anchor_text,
                )
                citations.append((start, end, source, source_highlight))
                if (
                    source_highlight
                    and source_highlight not in source_highlights
                    and source_highlight
                    not in cited_highlights_by_id.get(source_id, [])
                ):
                    source_highlights.append(source_highlight)
                cited_source_claims.add(anchor_text)

            if source_highlights:
                cited_highlights_by_id.setdefault(source_id, []).extend(
                    source_highlights
                )
                cited_sources_by_id[source_id] = source.model_copy(
                    update={
                        "highlight_text": cited_highlights_by_id[source_id][0],
                        "highlight_texts": cited_highlights_by_id[source_id],
                    }
                )

        updated_content = content
        for start, end, source, source_highlight in sorted(
            citations, key=lambda citation: citation[0], reverse=True
        ):
            anchor_text = updated_content[start:end]
            href = self._build_source_href(source, highlight_text=source_highlight)
            updated_content = (
                f"{updated_content[:start]}"
                f"[{anchor_text}]({href})"
                f"{updated_content[end:]}"
            )

        return updated_content, list(cited_sources_by_id.values())

    def _build_source_href(
        self, source: SourceReference, highlight_text: str | None = None
    ) -> str:
        params: list[tuple[str, str]] = [
            ("documentId", source.document_id),
            ("sourceType", source.source_type.value),
            ("sourceId", source.source_id or source.document_id),
        ]
        if source.conversation_id:
            params.append(("conversationId", source.conversation_id))
        if highlight_text:
            params.append(("highlight", highlight_text))
        return f"#source?{urlencode(params, quote_via=quote)}"

    def _find_citation_spans(
        self,
        content: str,
        source: SourceReference,
        cited_claims: set[str] | None = None,
    ) -> list[tuple[int, int]]:
        spans: list[tuple[int, int]] = []
        candidates = self._build_snippet_candidates(source.snippet)
        for candidate in candidates:
            pattern = self._whitespace_tolerant_pattern(candidate)
            match = re.search(pattern, content, re.IGNORECASE)
            if match:
                if (
                    cited_claims
                    and content[match.start() : match.end()] in cited_claims
                ):
                    continue
                spans.append(match.span())
                break

        spans.extend(
            self._supported_claim_spans(
                content=content,
                snippet=source.snippet or "",
                cited_claims=cited_claims or set(),
            )
        )

        deduped: list[tuple[int, int]] = []
        for span in sorted(spans):
            if self._overlaps_span_list(deduped, *span):
                continue
            deduped.append(span)

        return deduped[:3]

    def _find_citation_span(
        self,
        content: str,
        source: SourceReference,
        cited_claims: set[str] | None = None,
    ) -> tuple[int, int] | None:
        spans = self._find_citation_spans(content, source, cited_claims)
        return spans[0] if spans else None

    def _supported_claim_spans(
        self, content: str, snippet: str, cited_claims: set[str]
    ) -> list[tuple[int, int]]:
        claims = self._answer_claim_spans(content)
        if not claims:
            return []

        snippet_tokens = self._meaningful_tokens(snippet)
        if not snippet_tokens:
            return []

        supported: list[tuple[int, int, int, float]] = []
        for claim, start, end in claims:
            if claim in cited_claims:
                continue
            claim_tokens = self._meaningful_tokens(claim)
            if not claim_tokens:
                continue
            score = len(claim_tokens & snippet_tokens)
            ratio = score / len(claim_tokens)
            if score >= 3 and ratio >= 0.45:
                supported.append((start, end, score, ratio))

        supported.sort(key=lambda item: (-item[2], -item[3], item[0]))
        return sorted((start, end) for start, end, _, _ in supported[:3])

    def _best_claim_match(
        self, content: str, snippet: str, cited_claims: set[str]
    ) -> str | None:
        spans = self._supported_claim_spans(
            content=content,
            snippet=snippet,
            cited_claims=cited_claims,
        )
        return content[spans[0][0] : spans[0][1]] if spans else None

    def _build_snippet_candidates(self, snippet: str | None) -> list[str]:
        if not snippet:
            return []

        normalized = re.sub(r"\s+", " ", snippet.strip())
        candidates: list[str] = []
        sentences = [
            part.strip()
            for part in re.split(r"(?<=[.!?])\s+", normalized)
            if part.strip()
        ]
        candidates.extend(sentences[:2])
        candidates.append(normalized[:220])
        words = normalized.split()
        if len(words) >= 6:
            candidates.append(" ".join(words[:12]))
        deduped: list[str] = []
        seen: set[str] = set()
        for candidate in sorted(
            [candidate for candidate in candidates if candidate], key=len, reverse=True
        ):
            lowered = candidate.lower()
            if lowered in seen:
                continue
            seen.add(lowered)
            deduped.append(candidate)
        return deduped

    def _answer_claims(self, content: str) -> list[str]:
        return [claim for claim, _, _ in self._answer_claim_spans(content)]

    def _answer_claim_spans(self, content: str) -> list[tuple[str, int, int]]:
        claim_spans: list[tuple[str, int, int]] = []
        offset = 0

        for raw_line in content.splitlines(keepends=True):
            line = raw_line.rstrip("\r\n")
            prefix = re.match(r"^\s*(?:[-*]|\d+[.)])\s*", line)
            prefix_end = prefix.end() if prefix else 0
            searchable = line[prefix_end:]
            base_offset = offset + prefix_end
            if not searchable.strip():
                offset += len(raw_line)
                continue

            for match in re.finditer(r"\S.*?(?:[.!?](?=\s|$)|$)", searchable):
                claim = match.group(0).strip()
                if len(self._meaningful_tokens(claim)) < 2:
                    continue

                leading = len(match.group(0)) - len(match.group(0).lstrip())
                trailing = len(match.group(0)) - len(match.group(0).rstrip())
                start = base_offset + match.start() + leading
                end = base_offset + match.end() - trailing
                claim_spans.append((claim, start, end))

            offset += len(raw_line)

        return claim_spans

    def _span_inside_existing_link(self, content: str, start: int, end: int) -> bool:
        for match in re.finditer(r"\[[^\]]+\]\([^)]+\)", content):
            if start >= match.start() and end <= match.end():
                return True
        return False

    def _overlaps_existing_citation(
        self,
        citations: list[tuple[int, int, SourceReference, str | None]],
        start: int,
        end: int,
    ) -> bool:
        return any(
            start < citation_end and end > citation_start
            for citation_start, citation_end, _, _ in citations
        )

    def _overlaps_span_list(
        self, spans: list[tuple[int, int]], start: int, end: int
    ) -> bool:
        return any(
            start < existing_end and end > existing_start
            for existing_start, existing_end in spans
        )

    def _meaningful_tokens(self, text: str) -> set[str]:
        return {
            token
            for token in re.findall(r"[a-z0-9']+", text.lower())
            if len(token) >= 3
        }

    def _whitespace_tolerant_pattern(self, text: str) -> str:
        return r"\s+".join(
            re.escape(part) for part in re.split(r"\s+", text.strip()) if part
        )

    def _source_highlight_for_claim(
        self, snippet: str | None, claim: str
    ) -> str | None:
        if not snippet:
            return None

        snippet_text = re.sub(r"\s+", " ", snippet).strip()
        if not snippet_text:
            return None

        pattern = self._whitespace_tolerant_pattern(claim)
        if pattern and re.search(pattern, snippet_text, re.IGNORECASE):
            return claim

        claim_tokens = self._meaningful_tokens(claim)
        if not claim_tokens:
            return self._fallback_highlight_text(snippet_text)

        best_unit: str | None = None
        best_score = 0
        best_ratio = 0.0
        for unit in self._source_highlight_units(snippet_text):
            unit_tokens = self._meaningful_tokens(unit)
            if not unit_tokens:
                continue
            score = len(claim_tokens & unit_tokens)
            ratio = score / len(unit_tokens)
            if score > best_score or (score == best_score and ratio > best_ratio):
                best_unit = unit
                best_score = score
                best_ratio = ratio

        if best_unit and (best_score >= 2 or best_ratio >= 0.35):
            return best_unit[:500]

        return self._fallback_highlight_text(snippet_text)

    def _source_highlight_units(self, text: str) -> list[str]:
        units: list[str] = []
        for line in text.splitlines() or [text]:
            normalized = line.strip()
            if not normalized:
                continue
            parts = [
                part.strip()
                for part in re.split(r"(?<=[.!?])\s+", normalized)
                if part.strip()
            ]
            units.extend(parts or [normalized])
        return units

    def _fallback_highlight_text(self, snippet: str | None) -> str | None:
        if not snippet:
            return None
        text = re.sub(r"\s+", " ", snippet).strip()
        if not text:
            return None
        parts = [
            part.strip() for part in re.split(r"(?<=[.!?])\s+", text) if part.strip()
        ]
        return (parts[0] if parts else text)[:240]

    async def _broadcast_conversation_upsert_if_valid(
        self,
        conversation: dict,
        enterprise_id: str,
    ) -> None:
        try:
            conversation_payload = self._conversation_to_response(
                conversation
            ).model_dump(mode="json")
        except (KeyError, ValueError, TypeError):
            logger.warning(
                "Skipping conversation_upsert broadcast due to invalid conversation payload",
                exc_info=True,
            )
            return

        await enterprise_events_manager.broadcast(
            {
                "type": "conversation_upsert",
                "conversation": conversation_payload,
            },
            enterprise_id,
        )

    def _conversation_to_response(self, data: dict) -> ConversationResponse:
        return ConversationResponse(
            id=data["id"],
            user_id=data["user_id"],
            enterprise_id=data["enterprise_id"],
            mode=ConversationMode(data.get("mode", ConversationMode.CUSTOMER.value)),
            # Broadcast on every customer message, and the agent inbox replaces
            # its stored conversation wholesale from this payload. Omitting the
            # language lets the model default ("en") overwrite the real one, so
            # the inbox language badge flips to English mid-conversation.
            language=normalize_language(data.get("language")),
            creator_email=data.get("creator_email"),
            title=data.get("title"),
            status=ConversationStatus(data["status"]),
            assigned_employee_id=data.get("assigned_employee_id"),
            assigned_employee_email=data.get("assigned_employee_email"),
            created_at=data["created_at"],
            updated_at=data["updated_at"],
            last_user_message_at=data.get("last_user_message_at"),
        )

    async def _generate_and_set_title(
        self, conversation_id: str, first_message: str
    ) -> None:
        try:
            title_generator = get_title_generator()
            title = await title_generator.generate_title(first_message)
            await self.conversation_repository.update_title(conversation_id, title)
        except Exception as e:
            # Type only, never the exception text: the title generator is called
            # with the user's first message, so a provider error body can echo it
            # straight into the logs.
            logger.warning(
                "Failed to generate conversation title: %s", type(e).__name__
            )

    def _to_response(
        self,
        data: dict,
        include_sources: bool = True,
        include_highlights: bool = True,
    ) -> ChatMessageResponse:
        response_type = None
        if data.get("response_type"):
            response_type = AssistantResponseType(data["response_type"])
        answer_type = None
        if data.get("answer_type"):
            answer_type = AnswerType(data["answer_type"])
        # Messages stored before answer_type was persisted have to be derived,
        # and NOT_ANSWERED is ambiguous there. Handoff proposal is the safe
        # reading: an org that never had AI-only mode on wrote none of these.
        elif response_type == AssistantResponseType.NOT_ANSWERED:
            answer_type = AnswerType.HANDOFF_PROPOSAL
        elif response_type in (
            AssistantResponseType.ANSWERED,
            AssistantResponseType.NEUTRAL,
        ):
            answer_type = AnswerType.ANSWER

        content = data["content"]
        sources = [
            SourceReference.model_validate(source) for source in data.get("sources", [])
        ]
        if not include_sources:
            content = self._strip_source_links(content)
            sources = []
        elif not include_highlights:
            content = self._strip_source_links(content)

        return ChatMessageResponse(
            id=data["id"],
            conversation_id=data["conversation_id"],
            enterprise_id=data["enterprise_id"],
            role=MessageRole(data["role"]),
            content=content,
            response_type=response_type,
            answer_type=answer_type,
            total_tokens=data.get("total_tokens"),
            model_provider=data.get("model_provider"),
            model_name=data.get("model_name"),
            # Falls back to the role for messages stored before Task F3, so
            # historical transcripts are marked correctly rather than reading as
            # human-authored.
            ai_generated=data.get(
                "ai_generated", data["role"] == MessageRole.ASSISTANT.value
            ),
            sources=sources,
            created_at=data["created_at"],
        )

    def _strip_source_links(self, content: str) -> str:
        if not content:
            return content
        pattern = r"\[([^\]]+?)\]\(#source\?[^)]+\)"
        return re.sub(pattern, lambda match: match.group(1).strip(), content)
