from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, WebSocket
from fastapi.responses import StreamingResponse
from starlette.websockets import WebSocketDisconnect

from app.api.audit.models import (
    AuditAction,
    AuditResourceType,
    actor_type_for_role,
)
from app.api.audit.service import AuditService
from app.api.auth.dependencies import (
    require_admin,
    require_authenticated,
    require_employee,
    require_user_or_anonymous,
)
from app.api.auth.service import AuthService
from app.api.conversation.chat_message_models import (
    ChatHistoryResponse,
    ChatMessageCreate,
    ChatMessageResponse,
)
from app.api.conversation.chat_message_service import ChatMessageService
from app.api.conversation.conversation_models import (
    AssignToRequest,
    ConversationCreate,
    ConversationLanguageRequest,
    ConversationListResponse,
    ConversationMode,
    ConversationResponse,
    ConversationScope,
    ConversationStatus,
    ConversationUpdate,
)
from app.api.conversation.conversation_service import ConversationService
from app.api.conversation.enterprise_events_manager import (
    manager as enterprise_events_manager,
)
from app.api.conversation.user_events_manager import (
    manager as user_events_manager,
)
from app.api.conversation.websocket_manager import manager
from app.api.enterprise.service import EnterpriseService
from app.api.infrastructure.rate_limit import anonymous_message_rate_limiter
from app.api.user.models import UserResponse, UserRole
from app.api.user.service import UserService

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.post("", response_model=ConversationResponse, status_code=201)
async def create_conversation(
    data: ConversationCreate,
    service: Annotated[ConversationService, Depends()],
    enterprise_service: Annotated[EnterpriseService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_authenticated)],
) -> ConversationResponse:
    if data.mode == ConversationMode.INTERNAL:
        if current_user.role not in (UserRole.EMPLOYEE, UserRole.ADMIN, UserRole.OWNER):
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        if not current_user.enterprise_id:
            raise HTTPException(
                status_code=422, detail="enterprise_id is required for internal chats"
            )
        if data.enterprise_id and data.enterprise_id != current_user.enterprise_id:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        enterprise_id = current_user.enterprise_id
    else:
        if current_user.role == UserRole.ANONYMOUS:
            enterprise_id = current_user.enterprise_id
        elif current_user.role == UserRole.USER:
            if not data.enterprise_id:
                raise HTTPException(status_code=422, detail="enterprise_id is required")
            enterprise_id = data.enterprise_id
        else:
            raise HTTPException(status_code=403, detail="Insufficient permissions")

    enterprise = await enterprise_service.get_by_id(enterprise_id)
    if not enterprise:
        raise HTTPException(status_code=404, detail="Enterprise not found")
    return await service.create(
        user_id=current_user.id,
        enterprise_id=enterprise_id,
        mode=data.mode,
    )


@router.get("", response_model=ConversationListResponse)
async def list_conversations(
    service: Annotated[ConversationService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_user_or_anonymous)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status: ConversationStatus | None = None,
    mode: ConversationMode | None = None,
) -> ConversationListResponse:
    return await service.list_conversations(
        user_id=current_user.id,
        page=page,
        page_size=page_size,
        status=status,
        mode=mode,
    )


@router.get("/organization", response_model=ConversationListResponse)
async def list_org_conversations(
    current_user: Annotated[UserResponse, Depends(require_employee)],
    service: Annotated[ConversationService, Depends()],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status: ConversationStatus | None = None,
    mode: ConversationMode | None = ConversationMode.CUSTOMER,
    scope: ConversationScope | None = None,
) -> ConversationListResponse:
    # Only admins and owners may look at conversations assigned to other
    # agents; everyone else is limited to their own queue.
    if scope == ConversationScope.ALL and current_user.role not in (
        UserRole.ADMIN,
        UserRole.OWNER,
    ):
        raise HTTPException(
            status_code=403,
            detail="Only admins can view every conversation in the organization",
        )

    return await service.list_org_conversations(
        enterprise_id=current_user.enterprise_id,
        page=page,
        page_size=page_size,
        status=status,
        mode=mode,
        scope=scope,
        employee_id=current_user.id,
    )


@router.get("/states", response_model=list[ConversationStatus])
async def list_conversation_states(
    current_user: Annotated[UserResponse, Depends(require_authenticated)],
) -> list[ConversationStatus]:
    _ = current_user
    return list(ConversationStatus)


@router.get("/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    conversation_id: str,
    service: Annotated[ConversationService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_authenticated)],
) -> ConversationResponse:
    conversation = await service.get_by_id(conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if current_user.role in (UserRole.USER, UserRole.ANONYMOUS):
        if conversation.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
    elif conversation.enterprise_id != current_user.enterprise_id:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    return conversation


@router.patch("/{conversation_id}", response_model=ConversationResponse)
async def update_conversation(
    conversation_id: str,
    data: ConversationUpdate,
    service: Annotated[ConversationService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_user_or_anonymous)],
) -> ConversationResponse:
    existing = await service.get_by_id(conversation_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if existing.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    result = await service.update(conversation_id, data)
    if not result:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return result


@router.delete("/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: str,
    service: Annotated[ConversationService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_authenticated)],
) -> None:
    existing = await service.get_by_id(conversation_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if existing.mode == ConversationMode.INTERNAL:
        if current_user.role not in (UserRole.EMPLOYEE, UserRole.ADMIN, UserRole.OWNER):
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        if (
            existing.user_id != current_user.id
            or existing.enterprise_id != current_user.enterprise_id
        ):
            raise HTTPException(status_code=403, detail="Insufficient permissions")
    elif existing.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    await service.delete(conversation_id, actor_id=current_user.id)


@router.get("/{conversation_id}/messages", response_model=ChatHistoryResponse)
async def get_chat_history(
    conversation_id: str,
    service: Annotated[ChatMessageService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_authenticated)],
    conversation_service: Annotated[ConversationService, Depends()],
    audit: Annotated[AuditService, Depends()],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> ChatHistoryResponse:
    conversation = await conversation_service.get_by_id(conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    if current_user.role in (UserRole.USER, UserRole.ANONYMOUS):
        if conversation.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
    elif conversation.enterprise_id != current_user.enterprise_id:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    # A bulk read of message content. `record_safe` so an audit outage cannot
    # break the chat UI.
    await audit.record_safe(
        action=AuditAction.CONVERSATION_READ_HISTORY,
        resource_type=AuditResourceType.CONVERSATION,
        actor_id=current_user.id,
        actor_type=actor_type_for_role(current_user.role),
        resource_id=conversation_id,
        enterprise_id=conversation.enterprise_id,
    )

    # The transcript is stored masked and hydrated back for the reader. When the
    # reader is not the data subject, that hydration is the moment a customer's
    # personal data becomes visible to someone else, so it gets its own record.
    if conversation.user_id != current_user.id:
        await audit.record_safe(
            action=AuditAction.PII_REHYDRATE,
            resource_type=AuditResourceType.CONVERSATION,
            actor_id=current_user.id,
            actor_type=actor_type_for_role(current_user.role),
            resource_id=conversation_id,
            enterprise_id=conversation.enterprise_id,
        )

    return await service.get_chat_history(
        conversation_id=conversation_id,
        page=page,
        page_size=page_size,
        viewer_role=current_user.role,
        viewer_enterprise_id=conversation.enterprise_id,
        force_preview=conversation.mode == ConversationMode.INTERNAL,
    )


@router.post("/{conversation_id}/messages")
async def send_message(
    conversation_id: str,
    data: ChatMessageCreate,
    service: Annotated[ChatMessageService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_authenticated)],
    conversation_service: Annotated[ConversationService, Depends()],
    request: Request,
) -> StreamingResponse:
    if current_user.role == UserRole.ANONYMOUS:
        anonymous_message_rate_limiter(request)

    conversation = await conversation_service.get_by_id(conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if conversation.mode == ConversationMode.INTERNAL:
        if current_user.role not in (UserRole.EMPLOYEE, UserRole.ADMIN, UserRole.OWNER):
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        if conversation.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
    else:
        if current_user.role not in (UserRole.USER, UserRole.ANONYMOUS):
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        if conversation.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
    if conversation.status == ConversationStatus.CLOSED:
        raise HTTPException(status_code=403, detail="Conversation is closed")

    return StreamingResponse(
        service.stream_assistant_response(
            conversation_id=conversation_id,
            enterprise_id=conversation.enterprise_id,
            user_message=data.content,
            requester_role=current_user.role,
            conversation_mode=conversation.mode,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post(
    "/{conversation_id}/messages/employee",
    response_model=ChatMessageResponse,
    status_code=201,
)
async def send_employee_message(
    conversation_id: str,
    data: ChatMessageCreate,
    service: Annotated[ChatMessageService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
    conversation_service: Annotated[ConversationService, Depends()],
) -> ChatMessageResponse:
    conversation = await conversation_service.get_by_id(conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    # An admin could not reply to any chat at all unless it happened to be
    # assigned to them personally, which contradicts the intended rule that
    # admins can reply anywhere. Assignment is deliberately left untouched
    # (D15): an admin stepping in does not claim the ticket and does not steal
    # it from the assigned employee. The reply posts as `role=employee` under
    # the admin's own identity.
    is_admin = current_user.role in (UserRole.ADMIN, UserRole.OWNER)
    if is_admin:
        if conversation.enterprise_id != current_user.enterprise_id:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
    elif conversation.assigned_employee_id != current_user.id:
        raise HTTPException(
            status_code=403, detail="Only the assigned employee can send messages"
        )
    if conversation.status == ConversationStatus.CLOSED:
        raise HTTPException(status_code=403, detail="Conversation is closed")

    return await service.send_employee_message(
        conversation_id=conversation_id,
        enterprise_id=conversation.enterprise_id,
        content=data.content,
    )


@router.post("/{conversation_id}/open", response_model=ConversationResponse)
async def open_conversation(
    conversation_id: str,
    service: Annotated[ConversationService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_user_or_anonymous)],
) -> ConversationResponse:
    return await service.open(conversation_id, user_id=current_user.id)


@router.patch("/{conversation_id}/language", response_model=ConversationResponse)
async def set_conversation_language(
    conversation_id: str,
    request: ConversationLanguageRequest,
    service: Annotated[ConversationService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_user_or_anonymous)],
) -> ConversationResponse:
    """
    Set the assistant's reply language for this conversation.

    `require_user_or_anonymous` matches `/open`: an anonymous widget visitor
    owns their conversation just as much as a logged-in customer does, and the
    service enforces that they own this one.
    """
    return await service.set_language(
        conversation_id,
        user_id=current_user.id,
        language=request.language,
    )


@router.post("/{conversation_id}/assign", response_model=ConversationResponse)
async def assign_conversation(
    conversation_id: str,
    service: Annotated[ConversationService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
) -> ConversationResponse:
    return await service.assign(
        conversation_id=conversation_id,
        employee_id=current_user.id,
        employee_email=current_user.email,
        employee_enterprise_id=current_user.enterprise_id,
        actor_id=current_user.id,
        actor_role=current_user.role,
    )


@router.post("/{conversation_id}/assign-to", response_model=ConversationResponse)
async def assign_conversation_to_employee(
    conversation_id: str,
    request: AssignToRequest,
    service: Annotated[ConversationService, Depends()],
    user_service: Annotated[UserService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_admin)],
) -> ConversationResponse:
    employee = await user_service.get_by_id(request.employee_id)
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    if employee.enterprise_id != current_user.enterprise_id:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    if employee.role not in (UserRole.EMPLOYEE, UserRole.ADMIN, UserRole.OWNER):
        raise HTTPException(
            status_code=400, detail="Target user cannot be assigned tickets"
        )
    return await service.assign(
        conversation_id=conversation_id,
        employee_id=employee.id,
        employee_email=employee.email,
        employee_enterprise_id=employee.enterprise_id,
        actor_id=current_user.id,
        actor_role=current_user.role,
    )


@router.post("/{conversation_id}/reassign", response_model=ConversationResponse)
async def reassign_conversation(
    conversation_id: str,
    request: AssignToRequest,
    service: Annotated[ConversationService, Depends()],
    user_service: Annotated[UserService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_admin)],
) -> ConversationResponse:
    """
    Move an already-assigned ticket to another agent.

    Distinct from `assign-to`, which only works on an unassigned open ticket.
    Without this there is no way to move a ticket whose assignee has gone home.
    """
    employee = await user_service.get_by_id(request.employee_id)
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    if employee.enterprise_id != current_user.enterprise_id:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    if employee.role not in (UserRole.EMPLOYEE, UserRole.ADMIN, UserRole.OWNER):
        raise HTTPException(
            status_code=400, detail="Target user cannot be assigned tickets"
        )
    return await service.reassign(
        conversation_id=conversation_id,
        employee_id=employee.id,
        employee_email=employee.email,
        actor_id=current_user.id,
        actor_enterprise_id=current_user.enterprise_id,
    )


@router.post("/{conversation_id}/unassign", response_model=ConversationResponse)
async def unassign_conversation(
    conversation_id: str,
    service: Annotated[ConversationService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
) -> ConversationResponse:
    """
    Release a ticket back to the queue.

    An employee may release only their own. An admin may release any ticket in
    their enterprise, which is the other half of making a stuck ticket
    recoverable.
    """
    return await service.unassign(
        conversation_id,
        employee_id=current_user.id,
        actor_role=current_user.role,
        actor_enterprise_id=current_user.enterprise_id,
    )


@router.post("/{conversation_id}/close", response_model=ConversationResponse)
async def close_conversation(
    conversation_id: str,
    service: Annotated[ConversationService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
) -> ConversationResponse:
    return await service.close(conversation_id, employee_id=current_user.id)


@router.websocket("/{conversation_id}/ws")
async def websocket_endpoint(
    conversation_id: str,
    websocket: WebSocket,
    auth_service: Annotated[AuthService, Depends()],
    user_service: Annotated[UserService, Depends()],
    conversation_service: Annotated[ConversationService, Depends()],
) -> None:
    await websocket.accept()

    payload = None
    try:
        auth_data = await websocket.receive_json()
        token = auth_data.get("token")
        if not token:
            await websocket.close(code=4008, reason="Authentication token required")
            return
        payload = auth_service.decode_token(token)
    except HTTPException as exc:
        detail = getattr(exc, "detail", "")
        if isinstance(detail, str) and "expired" in detail.lower():
            reason = "Token has expired"
        else:
            reason = "Invalid authentication token"
        await websocket.close(code=4008, reason=reason)
        return
    except WebSocketDisconnect:
        return
    except Exception:
        await websocket.close(code=4000, reason="Internal error")
        return

    try:
        user = await user_service.get_by_id(payload.sub)
    except Exception:
        await websocket.close(code=4000, reason="Internal error")
        return
    if not user:
        await websocket.close(code=4008, reason="User not found")
        return

    try:
        conversation = await conversation_service.get_by_id(conversation_id)
    except Exception:
        await websocket.close(code=4000, reason="Internal error")
        return
    if not conversation:
        await websocket.close(code=4004, reason="Conversation not found")
        return

    if user.role in (UserRole.USER, UserRole.ANONYMOUS):
        if conversation.user_id != user.id:
            await websocket.close(code=4003, reason="Insufficient permissions")
            return
    elif conversation.enterprise_id != user.enterprise_id:
        await websocket.close(code=4003, reason="Insufficient permissions")
        return

    manager.connect(websocket, conversation_id)
    await websocket.send_json({"type": "connected"})

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket, conversation_id)
        return
    except Exception:
        manager.disconnect(websocket, conversation_id)


@router.websocket("/events/organization/ws")
async def organization_websocket_endpoint(
    websocket: WebSocket,
    auth_service: Annotated[AuthService, Depends()],
    user_service: Annotated[UserService, Depends()],
) -> None:
    await websocket.accept()

    try:
        auth_data = await websocket.receive_json()
        token = auth_data.get("token")
        if not token:
            await websocket.close(code=4008, reason="Authentication token required")
            return
        payload = auth_service.decode_token(token)
    except HTTPException as exc:
        detail = getattr(exc, "detail", "")
        if isinstance(detail, str) and "expired" in detail.lower():
            reason = "Token has expired"
        else:
            reason = "Invalid authentication token"
        await websocket.close(code=4008, reason=reason)
        return
    except WebSocketDisconnect:
        return
    except Exception:
        await websocket.close(code=4000, reason="Internal error")
        return

    try:
        user = await user_service.get_by_id(payload.sub)
    except Exception:
        await websocket.close(code=4000, reason="Internal error")
        return

    if not user:
        await websocket.close(code=4008, reason="User not found")
        return
    if user.role not in (UserRole.EMPLOYEE, UserRole.ADMIN, UserRole.OWNER):
        await websocket.close(code=4003, reason="Insufficient permissions")
        return
    if not user.enterprise_id:
        await websocket.close(code=4003, reason="Enterprise not found")
        return

    enterprise_events_manager.connect(websocket, user.enterprise_id)
    # Same socket, second channel. Enterprise-wide events (conversation
    # upserts, assignment changes) go to the first; anything addressed to one
    # person goes to the second, so it is never delivered to their colleagues.
    user_events_manager.connect(websocket, user.id)
    await websocket.send_json({"type": "connected"})

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        enterprise_events_manager.disconnect(websocket, user.enterprise_id)
        user_events_manager.disconnect(websocket, user.id)
        return
    except Exception:
        enterprise_events_manager.disconnect(websocket, user.enterprise_id)
        user_events_manager.disconnect(websocket, user.id)
        return
