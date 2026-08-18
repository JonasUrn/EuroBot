from fastapi import APIRouter

from app.api.admin.router import router as admin_router
from app.api.ai_marking.router import router as ai_marking_router
from app.api.analytics.router import router as analytics_router
from app.api.audit.router import router as audit_router
from app.api.auth.router import router as auth_router
from app.api.consent.router import router as consent_router
from app.api.conversation.router import router as conversation_router
from app.api.conversation_knowledge.router import router as knowledge_router
from app.api.documents.router import router as documents_router
from app.api.enterprise.router import router as enterprise_router
from app.api.enterprise_settings.router import router as org_settings_router
from app.api.health.router import router as health_router
from app.api.notifications.router import router as notifications_router
from app.api.security.router import router as security_router
from app.api.user.router import router as user_router

router = APIRouter()

router.include_router(auth_router)
router.include_router(health_router)
router.include_router(user_router)
router.include_router(enterprise_router)
router.include_router(org_settings_router)
router.include_router(conversation_router)
router.include_router(documents_router)
router.include_router(knowledge_router)
router.include_router(admin_router)
router.include_router(notifications_router)
router.include_router(analytics_router)
router.include_router(audit_router)
router.include_router(consent_router)
router.include_router(security_router)
router.include_router(ai_marking_router)
