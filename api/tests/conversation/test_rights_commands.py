import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.api.audit.models import AuditAction
from app.api.conversation.chat_message_models import AnswerType
from app.api.conversation.chat_message_service import ChatMessageService
from app.api.enterprise_settings.models import (
    DefaultLanguage,
    OrgSettingsResponse,
)
from app.api.user.models import UserRole
from tests.audit.steps import mock_audit_service
from tests.pii.steps import VALID_EMAILS, mock_pii_service


def _make_service(language: DefaultLanguage = DefaultLanguage.ENGLISH):
    message_repo = MagicMock()
    message_repo.create = AsyncMock(side_effect=lambda message: message)
    message_repo.count_by_conversation = AsyncMock(return_value=1)
    message_repo.get_recent_for_context = AsyncMock(return_value=[])

    conversation_repo = MagicMock()
    conversation_repo.get_by_id = AsyncMock(
        return_value={"id": "conv_1", "status": "bot", "assigned_employee_id": None}
    )
    conversation_repo.update_last_user_message_at = AsyncMock()

    org_settings_service = MagicMock()
    org_settings_service.ensure_can_reply = AsyncMock(return_value=True)
    org_settings_service.get_by_enterprise_id = AsyncMock(
        return_value=OrgSettingsResponse(
            id="settings_1",
            enterprise_id="ent_1",
            title="Test Org",
            default_language=language,
        )
    )

    notification_service = MagicMock()
    notification_service.notify_user = AsyncMock()

    pii = mock_pii_service()
    audit = mock_audit_service()

    service = ChatMessageService(
        message_repo,
        conversation_repo,
        org_settings_service,
        notification_service,
        pii,
        audit,
    )
    return service, {"message_repo": message_repo, "pii": pii, "audit": audit}


async def _stream(service, message: str, user_id: str = "user_1") -> list[dict]:
    with (
        patch(
            "app.api.conversation.chat_message_service.manager.broadcast",
            new=AsyncMock(),
        ),
        patch(
            "app.api.conversation.chat_message_service.enterprise_events_manager.broadcast",
            new=AsyncMock(),
        ),
    ):
        raw = [
            event
            async for event in service.stream_assistant_response(
                "conv_1",
                "ent_1",
                message,
                requester_role=UserRole.ANONYMOUS,
                user_id=user_id,
            )
        ]
    return [json.loads(event.removeprefix("data: ").strip()) for event in raw]


class TestCommandRecognition:
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("message", "expected"),
        [
            ("/human", AnswerType.HANDOFF_PROPOSAL),
            ("/mydata", AnswerType.DATA_EXPORT_OFFER),
            ("/deletemydata", AnswerType.DATA_ERASURE_OFFER),
            ("  /MyData  ", AnswerType.DATA_EXPORT_OFFER),
        ],
    )
    async def test_given_command_when_streaming_then_emits_directive(
        self, message, expected
    ):
        service, _ = _make_service()

        events = await _stream(service, message)

        assert len(events) == 1
        assert events[0]["answer_type"] == expected.value
        assert events[0]["done"] is True

    @pytest.mark.asyncio
    @pytest.mark.parametrize("command", ["/mydata", "/deletemydata"])
    async def test_given_data_command_then_not_marked_as_unanswered(self, command):
        """
        The client reads `response_type == "not_answered"` as a handoff
        proposal regardless of answer_type, so reusing it here would pop the
        "talk to a person?" modal on /mydata.
        """
        service, _ = _make_service()

        events = await _stream(service, command)

        assert events[0]["response_type"] == "neutral"

    @pytest.mark.asyncio
    async def test_given_command_inside_a_sentence_then_treated_as_ordinary_text(self):
        """
        Whole-message match only. "how do I use /deletemydata?" must reach the
        assistant, not open a deletion offer.
        """
        service, mocks = _make_service()

        with patch(
            "app.api.conversation.chat_message_service.get_rag_chain",
            side_effect=RuntimeError("stop here"),
        ):
            events = await _stream(service, "how do I use /deletemydata?")

        # Falls through to the normal path, which masks and persists first.
        assert mocks["pii"].mask.await_count == 1
        assert events[0]["answer_type"] != AnswerType.DATA_ERASURE_OFFER.value


class TestCommandsBypassTheChatPipeline:
    @pytest.mark.asyncio
    async def test_given_command_when_streaming_then_never_masked(self):
        """
        Commands are intercepted before masking. Masking one would mint vault
        entries for a control message that contains no personal data.
        """
        service, mocks = _make_service()

        await _stream(service, "/mydata")

        mocks["pii"].mask.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_given_command_when_streaming_then_not_persisted_as_a_message(self):
        """
        The reason the ordering matters: a persisted "/deletemydata" would end
        up inside the transcript the user is about to export.
        """
        service, mocks = _make_service()

        await _stream(service, "/deletemydata")

        mocks["message_repo"].create.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_given_human_command_then_persists_only_the_assistant_reply(self):
        service, mocks = _make_service()

        await _stream(service, "/human")

        assert mocks["message_repo"].create.await_count == 1
        saved = mocks["message_repo"].create.await_args.args[0]
        assert saved["role"] == "assistant"

    @pytest.mark.asyncio
    async def test_given_command_when_streaming_then_no_llm_call(self):
        service, _ = _make_service()

        with patch(
            "app.api.conversation.chat_message_service.get_rag_chain"
        ) as get_chain:
            await _stream(service, "/human")

        get_chain.assert_not_called()


class TestCommandAuditing:
    @pytest.mark.asyncio
    async def test_given_command_when_invoked_then_writes_audit_record(self):
        service, mocks = _make_service()

        await _stream(service, "/deletemydata")

        mocks["audit"].record_safe.assert_awaited_once()
        kwargs = mocks["audit"].record_safe.await_args.kwargs
        assert kwargs["action"] == AuditAction.RIGHTS_COMMAND
        assert kwargs["actor_id"] == "user_1"


class TestLocalisedCommandCopy:
    @pytest.mark.asyncio
    async def test_given_lithuanian_org_when_command_used_then_copy_is_lithuanian(self):
        service, _ = _make_service(DefaultLanguage.LITHUANIAN)

        events = await _stream(service, "/deletemydata")

        assert "ištrins" in events[0]["content"]


class TestLithuanianHandoffPhrases:
    @pytest.mark.parametrize(
        "message",
        [
            "noriu kalbėti su žmogumi",
            "sujunkite mane su žmogumi",
            "ar galiu gauti operatoriaus pagalbą",
            "noriu konsultanto",
            "klientų aptarnavimas prašau",
            "reikia gyvo žmogaus",
        ],
    )
    def test_given_lithuanian_request_then_detected_as_handoff(self, message):
        """
        Lithuania is the primary market. Before this, the §6 human-escape route
        was only reachable by users who happened to type in English.
        """
        service, _ = _make_service()
        assert service._is_live_support_request(message) is True

    @pytest.mark.parametrize(
        "message",
        [
            "kokia jūsų darbo laiko trukmė",
            "kiek kainuoja prenumerata",
            f"mano el. paštas yra {VALID_EMAILS[0]}",
        ],
    )
    def test_given_ordinary_lithuanian_question_then_not_a_handoff(self, message):
        service, _ = _make_service()
        assert service._is_live_support_request(message) is False
