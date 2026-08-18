from datetime import UTC, datetime

from app.api.infrastructure.security import get_encryption_service
from app.api.pii.models import PiiEntityType


async def seed_conversation(
    test_db,
    *,
    user_id: str,
    enterprise_id: str,
    messages: list[tuple[str, str]],
    title: str = "Test conversation",
) -> str:
    """
    A conversation plus its messages, written straight to Mongo.

    `messages` is (role, content) and the content is stored exactly as given --
    callers that want to exercise re-hydration pass the *masked* form here, the
    way the chat path would have persisted it.
    """
    now = datetime.now(UTC)
    result = await test_db["conversations"].insert_one(
        {
            "user_id": user_id,
            "enterprise_id": enterprise_id,
            "title": title,
            "status": "bot",
            "mode": "customer",
            "created_at": now,
            "updated_at": now,
        }
    )
    conversation_id = str(result.inserted_id)

    for role, content in messages:
        await test_db["chat_messages"].insert_one(
            {
                "conversation_id": conversation_id,
                "enterprise_id": enterprise_id,
                "role": role,
                "content": content,
                "created_at": now,
            }
        )
    return conversation_id


async def seed_vault_entry(
    test_db,
    *,
    conversation_id: str,
    enterprise_id: str,
    token: str,
    value: str,
    entity_type: PiiEntityType = PiiEntityType.EMAIL,
) -> None:
    """One token -> value mapping, encrypted the way PiiService writes it."""
    encryption = get_encryption_service()
    await test_db["pii_token_map"].insert_one(
        {
            "conversation_id": conversation_id,
            "enterprise_id": enterprise_id,
            "token": token,
            "entity_type": str(entity_type),
            "value_ciphertext": encryption.encrypt_at_rest(value),
            "value_hash": encryption.hash_secret(value),
            "created_at": datetime.now(UTC),
        }
    )


async def obtain_erasure_token(client) -> str:
    response = await client.post("/users/me/data/erasure-token")
    assert response.status_code == 200, response.text
    return response.json()["confirmation_token"]
