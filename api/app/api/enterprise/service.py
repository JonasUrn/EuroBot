from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException

from app.api.enterprise.models import EnterpriseCreate, EnterpriseResponse
from app.api.enterprise.repository import EnterpriseRepository
from app.api.enterprise_settings.service import OrgSettingsService
from app.api.user.service import UserService
from app.config import config


class EnterpriseService:
    def __init__(
        self,
        repository: Annotated[EnterpriseRepository, Depends()],
        user_service: Annotated[UserService, Depends()],
        org_settings_service: Annotated[OrgSettingsService, Depends()],
    ):
        self.repository = repository
        self.user_service = user_service
        self.org_settings_service = org_settings_service

    async def create(
        self,
        enterprise_data: EnterpriseCreate,
        bypass_company_cap: bool = False,
    ) -> EnterpriseResponse:
        if not enterprise_data.privacy_accepted:
            raise HTTPException(
                status_code=400, detail="Privacy policy must be accepted"
            )

        existing_name = await self.repository.get_by_name(enterprise_data.name)
        if existing_name:
            raise HTTPException(
                status_code=409, detail="Enterprise name already exists"
            )

        if not bypass_company_cap and "testdemo" not in enterprise_data.name.lower():
            active_count = await self.repository.count_active_companies()
            if active_count >= config["max_active_companies"]:
                raise HTTPException(
                    status_code=403,
                    detail=(
                        "Demo capacity has been reached. "
                        f"Contact {config['contact_email']} if you are interested "
                        "in using Flowabot."
                    ),
                )

        existing_email = await self.user_service.get_by_email(enterprise_data.email)
        if existing_email:
            raise HTTPException(status_code=409, detail="Email already exists")

        now = datetime.now(UTC)
        privacy_version = config["privacy_policy_version"]
        enterprise_dict = {
            "name": enterprise_data.name,
            "email": enterprise_data.email,
            "owner_id": "",
            "created_at": now,
            "privacy_accepted_at": now,
            "privacy_version": privacy_version,
        }
        result = await self.repository.create(enterprise_dict)
        enterprise_id = result["id"]

        try:
            owner = await self.user_service.create_owner(
                email=enterprise_data.email,
                password=enterprise_data.password,
                enterprise_id=enterprise_id,
                privacy_accepted=True,
            )
            await self.org_settings_service.create(
                enterprise_id=enterprise_id,
                title=enterprise_data.name,
                plan_type=enterprise_data.plan_type,
                encrypted_openai_api_key=enterprise_data.encrypted_openai_api_key,
                privacy_accepted_at=now,
                privacy_version=privacy_version,
            )
        except Exception:
            await self.repository.delete(enterprise_id)
            raise

        await self.repository.update(enterprise_id, {"owner_id": owner.id})
        result["owner_id"] = owner.id

        return self._to_response(result)

    async def get_by_id(self, enterprise_id: str) -> EnterpriseResponse | None:
        result = await self.repository.get_by_id(enterprise_id)
        if result:
            return self._to_response(result)
        return None

    def _to_response(self, data: dict) -> EnterpriseResponse:
        return EnterpriseResponse(
            id=data["id"],
            name=data["name"],
            owner_id=data["owner_id"],
            email=data["email"],
            created_at=data["created_at"],
            privacy_accepted_at=data.get("privacy_accepted_at"),
            privacy_version=data.get("privacy_version"),
        )
