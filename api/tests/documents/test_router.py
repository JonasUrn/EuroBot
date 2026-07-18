from datetime import UTC, datetime, timedelta

import jwt
import pytest
from hamcrest import assert_that, equal_to, has_key
from httpx import ASGITransport, AsyncClient

from app.api.user.models import UserCreate, UserRole
from app.api.user.repository import UserRepository
from app.api.user.service import UserService
from app.config import config
from app.main import app


async def _set_reference_doc_visibility(
    test_db,
    enterprise_id: str,
    *,
    allow_anonymous: bool,
    allow_logged_in: bool,
) -> None:
    await test_db["enterprise_settings"].update_one(
        {"enterprise_id": enterprise_id},
        {
            "$set": {
                "allow_anonymous_reference_docs": allow_anonymous,
                "allow_logged_in_reference_docs": allow_logged_in,
            }
        },
    )


class TestDocumentRouter:
    @pytest.mark.asyncio
    async def test_given_valid_txt_file_when_uploading_then_returns_201(
        self, employee_client
    ):
        files = {"file": ("test.txt", b"Test content", "text/plain")}

        response = await employee_client.post("/documents", files=files)

        assert_that(response.status_code, equal_to(201))
        assert_that(response.json(), has_key("id"))
        assert_that(response.json()["filename"], equal_to("test.txt"))

    @pytest.mark.asyncio
    async def test_given_internal_use_only_when_uploading_then_marks_document(
        self, employee_client
    ):
        files = {"file": ("internal.txt", b"Internal content", "text/plain")}

        response = await employee_client.post(
            "/documents", files=files, params={"internal_use_only": "true"}
        )

        assert_that(response.status_code, equal_to(201))
        assert_that(response.json()["internal_use_only"], equal_to(True))

    @pytest.mark.asyncio
    async def test_given_unsupported_file_when_uploading_then_returns_400(
        self, employee_client
    ):
        files = {"file": ("test.exe", b"Binary content", "application/octet-stream")}

        response = await employee_client.post("/documents", files=files)

        assert_that(response.status_code, equal_to(400))

    @pytest.mark.asyncio
    async def test_given_existing_document_when_get_by_id_then_returns_document_with_content(
        self, employee_client
    ):
        files = {"file": ("test.txt", b"Test content", "text/plain")}
        upload_response = await employee_client.post("/documents", files=files)
        document_id = upload_response.json()["id"]

        response = await employee_client.get(f"/documents/{document_id}")

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json(), has_key("text_content"))
        assert_that(response.json(), has_key("file_data"))

    @pytest.mark.asyncio
    async def test_given_existing_document_when_previewed_by_anonymous_then_returns_content(
        self, employee_client, anonymous_client, test_db
    ):
        files = {"file": ("test.txt", b"Test content", "text/plain")}
        upload_response = await employee_client.post("/documents", files=files)
        document_id = upload_response.json()["id"]
        await _set_reference_doc_visibility(
            test_db,
            upload_response.json()["enterprise_id"],
            allow_anonymous=True,
            allow_logged_in=True,
        )

        response = await anonymous_client.get(f"/documents/{document_id}/preview")

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json(), has_key("text_content"))
        assert_that(response.json(), has_key("file_data"))

    @pytest.mark.asyncio
    async def test_given_internal_document_when_previewed_by_customer_then_returns_404(
        self, employee_client, anonymous_client, test_db
    ):
        files = {"file": ("internal.txt", b"Internal content", "text/plain")}
        upload_response = await employee_client.post(
            "/documents", files=files, params={"internal_use_only": "true"}
        )
        document_id = upload_response.json()["id"]
        await _set_reference_doc_visibility(
            test_db,
            upload_response.json()["enterprise_id"],
            allow_anonymous=True,
            allow_logged_in=True,
        )

        response = await anonymous_client.get(f"/documents/{document_id}/preview")

        assert_that(response.status_code, equal_to(404))

    @pytest.mark.asyncio
    async def test_given_existing_document_when_excerpt_requested_then_returns_text_without_file_data(
        self, employee_client, test_db
    ):
        files = {"file": ("test.txt", b"Test content", "text/plain")}
        upload_response = await employee_client.post("/documents", files=files)
        document_id = upload_response.json()["id"]
        await _set_reference_doc_visibility(
            test_db,
            upload_response.json()["enterprise_id"],
            allow_anonymous=False,
            allow_logged_in=True,
        )

        response = await employee_client.get(f"/documents/{document_id}/excerpt")

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json(), has_key("text_content"))
        assert_that("file_data" in response.json(), equal_to(False))

    @pytest.mark.asyncio
    async def test_given_customer_without_enterprise_when_previewed_with_owned_conversation_then_returns_content(
        self, employee_client, test_db
    ):
        files = {"file": ("test.txt", b"Test content", "text/plain")}
        upload_response = await employee_client.post("/documents", files=files)
        document_id = upload_response.json()["id"]
        enterprise_id = upload_response.json()["enterprise_id"]
        await _set_reference_doc_visibility(
            test_db,
            enterprise_id,
            allow_anonymous=False,
            allow_logged_in=True,
        )

        user_service = UserService(UserRepository(test_db))
        user = await user_service.create(
            UserCreate(
                email="customer-preview@test.com",
                role=UserRole.USER,
                enterprise_id=None,
                password="testpassword123",
            )
        )
        now = datetime.now(UTC)
        token = jwt.encode(
            {
                "sub": user.id,
                "email": user.email,
                "role": user.role.value,
                "enterprise_id": user.enterprise_id,
                "exp": int((now + timedelta(minutes=60)).timestamp()),
                "iat": int(now.timestamp()),
            },
            config["jwt_secret_key"],
            algorithm=config["jwt_algorithm"],
        )

        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport,
            base_url="http://test",
            headers={"Authorization": f"Bearer {token}"},
        ) as user_client:
            conversation_response = await user_client.post(
                "/conversations",
                json={"enterprise_id": enterprise_id},
            )
            conversation_id = conversation_response.json()["id"]

            response = await user_client.get(
                f"/documents/{document_id}/preview",
                params={"conversation_id": conversation_id},
            )

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json(), has_key("text_content"))
        assert_that(response.json(), has_key("file_data"))

    @pytest.mark.asyncio
    async def test_given_anonymous_when_reference_docs_disabled_then_preview_returns_403(
        self, employee_client, anonymous_client, test_db
    ):
        files = {"file": ("test.txt", b"Test content", "text/plain")}
        upload_response = await employee_client.post("/documents", files=files)
        document_id = upload_response.json()["id"]
        await _set_reference_doc_visibility(
            test_db,
            upload_response.json()["enterprise_id"],
            allow_anonymous=False,
            allow_logged_in=True,
        )

        response = await anonymous_client.get(f"/documents/{document_id}/preview")

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_logged_in_user_when_reference_docs_disabled_then_excerpt_returns_403(
        self, employee_client, user_client, test_db
    ):
        files = {"file": ("test.txt", b"Test content", "text/plain")}
        upload_response = await employee_client.post("/documents", files=files)
        document_id = upload_response.json()["id"]
        await _set_reference_doc_visibility(
            test_db,
            upload_response.json()["enterprise_id"],
            allow_anonymous=True,
            allow_logged_in=False,
        )

        response = await user_client.get(f"/documents/{document_id}/excerpt")

        assert_that(response.status_code, equal_to(403))

    @pytest.mark.asyncio
    async def test_given_nonexistent_document_when_get_by_id_then_returns_404(
        self, employee_client
    ):
        response = await employee_client.get("/documents/507f1f77bcf86cd799439011")

        assert_that(response.status_code, equal_to(404))

    @pytest.mark.asyncio
    async def test_given_existing_document_when_delete_then_returns_204(
        self, employee_client
    ):
        files = {"file": ("test.txt", b"Test content", "text/plain")}
        upload_response = await employee_client.post("/documents", files=files)
        document_id = upload_response.json()["id"]

        response = await employee_client.delete(f"/documents/{document_id}")

        assert_that(response.status_code, equal_to(204))

    @pytest.mark.asyncio
    async def test_given_multiple_documents_when_listing_then_returns_paginated_list(
        self, employee_client
    ):
        for i in range(3):
            files = {"file": (f"test{i}.txt", f"Content {i}".encode(), "text/plain")}
            await employee_client.post("/documents", files=files)

        response = await employee_client.get("/documents")

        assert_that(response.status_code, equal_to(200))
        assert_that(response.json()["total"], equal_to(3))

    @pytest.mark.asyncio
    async def test_given_custom_project_when_uploading_then_stores_project(
        self, employee_client
    ):
        files = {"file": ("test.txt", b"Test content", "text/plain")}
        params = {"project": "custom_project"}

        response = await employee_client.post("/documents", files=files, params=params)

        assert_that(response.status_code, equal_to(201))
        assert_that(response.json()["project"], equal_to("custom_project"))

    @pytest.mark.asyncio
    async def test_given_enterprise_level_false_when_uploading_then_stores_value(
        self, employee_client
    ):
        files = {"file": ("test.txt", b"Test content", "text/plain")}
        params = {"enterprise_level": "false"}

        response = await employee_client.post("/documents", files=files, params=params)

        assert_that(response.status_code, equal_to(201))
        assert_that(response.json()["enterprise_level"], equal_to(False))
