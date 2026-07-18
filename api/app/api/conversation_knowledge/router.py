from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.auth.dependencies import require_admin, require_employee
from app.api.conversation_knowledge.models import (
    ConversationKnowledgeCreate,
    ConversationKnowledgeListResponse,
    ConversationKnowledgeResponse,
)
from app.api.conversation_knowledge.service import ConversationKnowledgeService
from app.api.user.models import UserResponse

router = APIRouter(prefix="/knowledge", tags=["conversation-knowledge"])


@router.post("", response_model=ConversationKnowledgeResponse, status_code=201)
async def add_to_knowledge_base(
    body: ConversationKnowledgeCreate,
    current_user: Annotated[UserResponse, Depends(require_employee)],
    service: Annotated[ConversationKnowledgeService, Depends()],
) -> ConversationKnowledgeResponse:
    return await service.add_to_knowledge_base(
        conversation_id=body.conversation_id,
        enterprise_id=current_user.enterprise_id,
        created_by_id=current_user.id,
        created_by_email=current_user.email,
    )


@router.get("", response_model=ConversationKnowledgeListResponse)
async def list_knowledge(
    current_user: Annotated[UserResponse, Depends(require_employee)],
    service: Annotated[ConversationKnowledgeService, Depends()],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> ConversationKnowledgeListResponse:
    return await service.list(
        enterprise_id=current_user.enterprise_id,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/by-conversation/{conversation_id}", response_model=ConversationKnowledgeResponse
)
async def get_knowledge_by_conversation(
    conversation_id: str,
    current_user: Annotated[UserResponse, Depends(require_employee)],
    service: Annotated[ConversationKnowledgeService, Depends()],
) -> ConversationKnowledgeResponse:
    return await service.get_by_conversation(
        conversation_id=conversation_id,
        enterprise_id=current_user.enterprise_id,
    )


@router.delete("/{knowledge_id}", status_code=204)
async def delete_knowledge_entry(
    knowledge_id: str,
    current_user: Annotated[UserResponse, Depends(require_employee)],
    service: Annotated[ConversationKnowledgeService, Depends()],
) -> None:
    await service.delete(
        knowledge_id=knowledge_id,
        enterprise_id=current_user.enterprise_id,
    )


@router.delete("", status_code=204)
async def delete_all_knowledge(
    current_user: Annotated[UserResponse, Depends(require_admin)],
    service: Annotated[ConversationKnowledgeService, Depends()],
) -> None:
    await service.delete_all(enterprise_id=current_user.enterprise_id)
