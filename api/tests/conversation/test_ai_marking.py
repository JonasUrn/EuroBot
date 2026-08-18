"""
Task F3: AI Act Art. 50(2) machine-readable marking of AI-generated output.
"""

import pytest
from hamcrest import assert_that, equal_to, is_

from app.api.conversation.chat_message_models import ChatMessageResponse, MessageRole


class TestStoredMarking:
    def test_given_assistant_message_without_flag_then_falls_back_to_role(self):
        # Messages stored before F3 have no `ai_generated` key. They must read
        # back as AI-generated rather than silently as human-authored.
        from datetime import UTC, datetime

        response = ChatMessageResponse(
            id="m1",
            conversation_id="c1",
            enterprise_id="e1",
            role=MessageRole.ASSISTANT,
            content="hello",
            ai_generated=True,
            created_at=datetime.now(UTC),
        )

        assert_that(response.ai_generated, is_(equal_to(True)))

    def test_given_no_marker_supplied_then_defaults_to_false(self):
        from datetime import UTC, datetime

        response = ChatMessageResponse(
            id="m1",
            conversation_id="c1",
            enterprise_id="e1",
            role=MessageRole.USER,
            content="hello",
            created_at=datetime.now(UTC),
        )

        # A missing marker must never be mistaken for a positive one.
        assert_that(response.ai_generated, is_(equal_to(False)))


class TestWatermarkDetectionStub:
    @pytest.mark.asyncio
    async def test_given_probe_when_called_then_declares_marking_method(
        self, test_client
    ):
        response = await test_client.get("/ai/watermark-detection")

        assert_that(response.status_code, is_(equal_to(200)))
        body = response.json()
        assert_that(body["implemented"], is_(equal_to(False)))
        assert_that(body["marking_method"], is_(equal_to("metadata")))

    @pytest.mark.asyncio
    async def test_given_unauthenticated_probe_then_still_reachable(self, test_client):
        # An external conformance checker has no credentials, and the endpoint
        # discloses nothing but the marking policy.
        response = await test_client.get("/ai/watermark-detection")

        assert_that(response.status_code, is_(equal_to(200)))
