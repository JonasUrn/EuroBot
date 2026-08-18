from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile

from app.api.audit.models import (
    AuditAction,
    AuditResourceType,
    actor_type_for_role,
)
from app.api.audit.service import AuditService

# temporary using employee role, change to admin later
from app.api.auth.dependencies import (
    require_authenticated,
    require_employee,
    verify_enterprise_access,
)
from app.api.conversation.conversation_service import ConversationService
from app.api.documents.models import (
    DocumentExcerptResponse,
    DocumentListResponse,
    DocumentUploadResponse,
    DocumentViewResponse,
)
from app.api.documents.service import DocumentService
from app.api.enterprise_settings.service import OrgSettingsService
from app.api.user.models import UserResponse, UserRole

router = APIRouter(prefix="/documents", tags=["documents"])


async def _ensure_reference_docs_allowed(
    org_settings_service: OrgSettingsService,
    enterprise_id: str,
    current_user: UserResponse,
) -> None:
    if current_user.role in (UserRole.EMPLOYEE, UserRole.ADMIN, UserRole.OWNER):
        return

    can_view = await org_settings_service.can_role_view_reference_docs(
        enterprise_id, current_user.role
    )
    if not can_view:
        raise HTTPException(
            status_code=403, detail="Reference documents are disabled for this user"
        )


async def _audit_document_read(
    audit: AuditService,
    document_id: str,
    enterprise_id: str | None,
    current_user: UserResponse,
) -> None:
    """
    Records a read of document content. `record_safe` so an audit outage cannot
    take the widget's source-preview down; failures are loud in the logs.
    """
    await audit.record_safe(
        action=AuditAction.DOCUMENT_READ,
        resource_type=AuditResourceType.DOCUMENT,
        actor_id=current_user.id,
        actor_type=actor_type_for_role(current_user.role),
        resource_id=document_id,
        enterprise_id=enterprise_id,
    )


async def _authorize_document_access(
    document_id: str,
    service: DocumentService,
    conversation_service: ConversationService,
    org_settings_service: OrgSettingsService,
    current_user: UserResponse,
    audit: AuditService,
    conversation_id: str | None = None,
) -> DocumentViewResponse:
    document = await service.get_by_id(document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    if document.internal_use_only and current_user.role in (
        UserRole.USER,
        UserRole.ANONYMOUS,
    ):
        raise HTTPException(status_code=404, detail="Document not found")

    if document.enterprise_id == current_user.enterprise_id:
        await _ensure_reference_docs_allowed(
            org_settings_service, document.enterprise_id, current_user
        )
        await _audit_document_read(
            audit, document_id, document.enterprise_id, current_user
        )
        return document

    if conversation_id:
        conversation = await conversation_service.get_by_id(conversation_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")

        if current_user.role in (UserRole.USER, UserRole.ANONYMOUS):
            if conversation.user_id != current_user.id:
                raise HTTPException(status_code=403, detail="Insufficient permissions")
        elif conversation.enterprise_id != current_user.enterprise_id:
            raise HTTPException(status_code=403, detail="Insufficient permissions")

        if conversation.enterprise_id != document.enterprise_id:
            raise HTTPException(status_code=403, detail="Insufficient permissions")

        await _ensure_reference_docs_allowed(
            org_settings_service, document.enterprise_id, current_user
        )
        await _audit_document_read(
            audit, document_id, document.enterprise_id, current_user
        )
        return document

    # Everything above has been exhausted, so the document belongs to another
    # tenant and no conversation justifies reaching it. Routed through the shared
    # helper rather than a bare 403 so the attempt is audited like every other
    # cross-tenant refusal.
    await verify_enterprise_access(
        resource_enterprise_id=document.enterprise_id,
        current_user=current_user,
        audit=audit,
        resource_type=AuditResourceType.DOCUMENT,
        resource_id=document_id,
    )
    raise HTTPException(status_code=403, detail="Insufficient permissions")


@router.post("", response_model=DocumentUploadResponse, status_code=201)
async def upload_document(
    file: Annotated[UploadFile, File()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
    service: Annotated[DocumentService, Depends()],
    enterprise_level: bool = True,
    internal_use_only: bool = False,
    project: str = "test project",
) -> DocumentUploadResponse:
    return await service.upload(
        file=file,
        enterprise_id=current_user.enterprise_id,
        user_id=current_user.id,
        enterprise_level=enterprise_level,
        internal_use_only=internal_use_only,
        project=project,
    )


@router.get("", response_model=DocumentListResponse)
async def list_documents(
    service: Annotated[DocumentService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
    audit: Annotated[AuditService, Depends()],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    project: str | None = None,
    internal_use_only: bool | None = None,
) -> DocumentListResponse:
    # The listing returns text_content, so it is a bulk read of document content
    # and not merely metadata.
    await audit.record_safe(
        action=AuditAction.DOCUMENT_LIST,
        resource_type=AuditResourceType.DOCUMENT,
        actor_id=current_user.id,
        actor_type=actor_type_for_role(current_user.role),
        enterprise_id=current_user.enterprise_id,
    )
    return await service.list_documents(
        enterprise_id=current_user.enterprise_id,
        page=page,
        page_size=page_size,
        project=project,
        internal_use_only=internal_use_only,
    )


@router.get("/{document_id}", response_model=DocumentViewResponse)
async def get_document(
    document_id: str,
    service: Annotated[DocumentService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
    audit: Annotated[AuditService, Depends()],
) -> DocumentViewResponse:
    document = await service.get_by_id(document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    await verify_enterprise_access(
        resource_enterprise_id=document.enterprise_id,
        current_user=current_user,
        audit=audit,
        resource_type=AuditResourceType.DOCUMENT,
        resource_id=document_id,
    )
    await _audit_document_read(audit, document_id, document.enterprise_id, current_user)
    return document


@router.get("/{document_id}/preview", response_model=DocumentViewResponse)
async def preview_document(
    document_id: str,
    service: Annotated[DocumentService, Depends()],
    conversation_service: Annotated[ConversationService, Depends()],
    org_settings_service: Annotated[OrgSettingsService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_authenticated)],
    audit: Annotated[AuditService, Depends()],
    conversation_id: str | None = Query(default=None),
) -> DocumentViewResponse:
    return await _authorize_document_access(
        document_id=document_id,
        service=service,
        conversation_service=conversation_service,
        org_settings_service=org_settings_service,
        current_user=current_user,
        audit=audit,
        conversation_id=conversation_id,
    )


@router.get("/{document_id}/excerpt", response_model=DocumentExcerptResponse)
async def excerpt_document(
    document_id: str,
    service: Annotated[DocumentService, Depends()],
    conversation_service: Annotated[ConversationService, Depends()],
    org_settings_service: Annotated[OrgSettingsService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_authenticated)],
    audit: Annotated[AuditService, Depends()],
    conversation_id: str | None = Query(default=None),
) -> DocumentExcerptResponse:
    document = await _authorize_document_access(
        document_id=document_id,
        service=service,
        conversation_service=conversation_service,
        org_settings_service=org_settings_service,
        current_user=current_user,
        audit=audit,
        conversation_id=conversation_id,
    )
    return DocumentExcerptResponse(
        id=document.id,
        enterprise_id=document.enterprise_id,
        enterprise_level=document.enterprise_level,
        project=document.project,
        user_id=document.user_id,
        filename=document.filename,
        content_type=document.content_type,
        file_size=document.file_size,
        text_content=document.text_content,
        uploaded_at=document.uploaded_at,
    )


@router.delete("/{document_id}", status_code=204)
async def delete_document(
    document_id: str,
    service: Annotated[DocumentService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
    audit: Annotated[AuditService, Depends()],
) -> None:
    document = await service.get_by_id(document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    await verify_enterprise_access(
        resource_enterprise_id=document.enterprise_id,
        current_user=current_user,
        audit=audit,
        resource_type=AuditResourceType.DOCUMENT,
        resource_id=document_id,
    )
    deleted = await service.delete(document_id, actor_id=current_user.id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found")


@router.put("/{document_id}", response_model=DocumentUploadResponse)
async def update_document(
    document_id: str,
    file: Annotated[UploadFile, File()],
    current_user: Annotated[UserResponse, Depends(require_employee)],
    service: Annotated[DocumentService, Depends()],
    audit: Annotated[AuditService, Depends()],
    enterprise_level: bool = True,
    project: str = "test project",
) -> DocumentUploadResponse:
    existing = await service.get_by_id(document_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Document not found")
    await verify_enterprise_access(
        resource_enterprise_id=existing.enterprise_id,
        current_user=current_user,
        audit=audit,
        resource_type=AuditResourceType.DOCUMENT,
        resource_id=document_id,
    )
    updated = await service.update(
        document_id=document_id,
        file=file,
        enterprise_id=current_user.enterprise_id,
        user_id=current_user.id,
        enterprise_level=enterprise_level,
        project=project,
    )
    return updated
