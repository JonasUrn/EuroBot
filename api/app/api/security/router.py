from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.auth.dependencies import require_owner
from app.api.security.models import (
    IncidentScope,
    SecurityIncidentPage,
    SecurityIncidentResponse,
)
from app.api.security.service import SecurityIncidentService
from app.api.user.models import UserResponse

router = APIRouter(prefix="/security-incidents", tags=["security"])


@router.get("", response_model=SecurityIncidentPage)
async def list_security_incidents(
    service: Annotated[SecurityIncidentService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_owner)],
    limit: int = Query(default=50, ge=1, le=200),
    before_id: str | None = Query(default=None),
) -> SecurityIncidentPage:
    # Scoped to the caller's own tenant from the token, never from the request --
    # same rule as the audit-log router. Platform-level incidents (failed admin
    # logins, which belong to no tenant) are deliberately not visible here; they
    # reach the on-call human through the alert channel instead.
    incidents = await service.list_incidents(
        enterprise_id=current_user.enterprise_id,
        limit=limit,
        before_id=before_id,
    )
    items = [SecurityIncidentResponse(**incident) for incident in incidents]
    return SecurityIncidentPage(
        items=items,
        next_cursor=items[-1].id if len(items) == limit else None,
    )


@router.get("/{incident_id}/scope", response_model=IncidentScope)
async def get_incident_scope(
    incident_id: str,
    service: Annotated[SecurityIncidentService, Depends()],
    current_user: Annotated[UserResponse, Depends(require_owner)],
) -> IncidentScope:
    """
    Art. 33(3)(a) numbers for one incident: how many records and how many tenants
    the actor touched inside the incident's event window.
    """
    incident = await service.get_incident(incident_id)
    # 404 for both "does not exist" and "belongs to another tenant", so incident
    # ids cannot be enumerated from outside the tenant that owns them.
    if not incident or incident["enterprise_id"] != current_user.enterprise_id:
        raise HTTPException(status_code=404, detail="Incident not found")

    scope = await service.scope_for(incident_id)
    if scope is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    return scope
