from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.infrastructure.security import EncryptionService, get_encryption_service

router = APIRouter(prefix="/security", tags=["security"])


@router.get("/public-key")
async def get_public_key(
    encryption: Annotated[EncryptionService, Depends(get_encryption_service)],
) -> dict[str, str]:
    return {"public_key": encryption.get_public_key_pem()}
