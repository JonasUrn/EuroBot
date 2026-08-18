import os

from cryptography.fernet import Fernet, InvalidToken
from dotenv import load_dotenv

load_dotenv()


def _normalize_origin(raw_origin: str) -> str:
    origin = raw_origin.strip().rstrip("/")
    if not origin or origin == "*":
        return origin

    if "://" in origin:
        return origin

    host = origin.split("/", 1)[0]
    scheme = (
        "http" if host.startswith(("localhost", "127.0.0.1", "0.0.0.0")) else "https"
    )
    return f"{scheme}://{host}"


def _build_cors_origins(raw_value: str, fallback_origin: str) -> list[str]:
    origins = [
        _normalize_origin(origin) for origin in raw_value.split(",") if origin.strip()
    ]

    if origins:
        return list(dict.fromkeys(origins))

    return [_normalize_origin(fallback_origin)]


ENVIRONMENT = os.getenv("ENVIRONMENT", "dev")
FRONTEND_BASE_URL = _normalize_origin(
    os.getenv("FRONTEND_BASE_URL", "app.flowabot.com")
)

VALUES = {
    "app_name": os.getenv("APP_NAME", "CS Support Bot API"),
    "debug": os.getenv("DEBUG", "false").lower() == "true",
    "host": os.getenv("HOST", "0.0.0.0"),
    "port": int(os.getenv("PORT", "8000")),
    "environment": ENVIRONMENT,
    "model_provider": os.getenv("MODEL_PROVIDER", "openai"),
    "model_name": os.getenv("MODEL_NAME", "gpt-5.4-nano-2026-03-17"),
    "model_api_key": os.getenv("MODEL_API_KEY", ""),
    "temperature": float(os.getenv("TEMPERATURE", "0.1")),
    "max_tokens": int(os.getenv("MAX_TOKENS", "1024")),
    "retriever_top_k": int(os.getenv("RETRIEVER_TOP_K", "4")),
    "max_context_chars": int(os.getenv("MAX_CONTEXT_CHARS", "6000")),
    "chunk_size": int(os.getenv("CHUNK_SIZE", "1000")),
    "chunk_overlap": int(os.getenv("CHUNK_OVERLAP", "150")),
    "embedding_provider": os.getenv("EMBEDDING_PROVIDER", "openai"),
    "embedding_model": os.getenv("EMBEDDING_MODEL", "text-embedding-3-small"),
    "embedding_api_key": os.getenv("EMBEDDING_API_KEY", os.getenv("MODEL_API_KEY", "")),
    "mongodb_vector_uri": os.getenv("MONGODB_VECTOR_URI", ""),
    "chroma_host": os.getenv("CHROMA_HOST", "127.0.0.1"),
    "chroma_port": int(os.getenv("CHROMA_PORT", "8000")),
    "chroma_ssl": os.getenv("CHROMA_SSL", "false"),
    "chroma_auth_token": os.getenv("CHROMA_AUTH_TOKEN", ""),
    "cloudflare_access_client_id": os.getenv("CLOUDFLARE_ACCESS_CLIENT_ID", ""),
    "cloudflare_access_client_secret": os.getenv("CLOUDFLARE_ACCESS_CLIENT_SECRET", ""),
    "chroma_collection_name": os.getenv("CHROMA_COLLECTION_NAME", "document_chunks"),
    "mongodb_uri": os.getenv("MONGODB_URI", "mongodb://localhost:27017"),
    "database_name": os.getenv(
        "DATABASE_NAME",
        "cs_support_bot_test" if ENVIRONMENT == "test" else "cs_support_bot",
    ),
    # The audit log lives in its own database so a production Mongo/Atlas user
    # can be granted insert+find on it and nothing else, while the main app user
    # has no grant on it at all. Same cluster, separate credential. Falls back to
    # the app connection string in dev, where Mongo runs without auth.
    "mongodb_audit_uri": os.getenv("MONGODB_AUDIT_URI", "")
    or os.getenv("MONGODB_URI", "mongodb://localhost:27017"),
    "audit_database_name": os.getenv(
        "AUDIT_DATABASE_NAME",
        "cs_support_bot_audit_test"
        if ENVIRONMENT == "test"
        else "cs_support_bot_audit",
    ),
    "mongodb_vector_database_name": os.getenv(
        "MONGODB_VECTOR_DATABASE_NAME", "cs_support_bot_vector"
    ),
    "mongodb_vector_collection_name": os.getenv(
        "MONGODB_VECTOR_COLLECTION_NAME", "document_chunks"
    ),
    "mongodb_vector_index_name": os.getenv("MONGODB_VECTOR_INDEX_NAME", "vector_index"),
    "jwt_secret_key": os.getenv(
        "JWT_SECRET_KEY", "change-this-secret-key-in-production"
    ),
    "jwt_algorithm": os.getenv("JWT_ALGORITHM", "HS256"),
    "jwt_expiration_minutes": int(os.getenv("JWT_EXPIRATION_MINUTES", "1440")),
    "admin_jwt_secret_key": os.getenv(
        "ADMIN_JWT_SECRET_KEY", "change-this-admin-secret-key-in-production"
    ),
    "admin_jwt_expiration_minutes": int(
        os.getenv("ADMIN_JWT_EXPIRATION_MINUTES", "60")
    ),
    "admin_accounts_json": os.getenv("ADMIN_ACCOUNTS", "[]"),
    "signup_code_ttl_days": int(os.getenv("SIGNUP_CODE_TTL_DAYS", "14")),
    "require_signup_code": os.getenv("REQUIRE_SIGNUP_CODE", "true").lower() == "true",
    "jwt_anonymous_expiration_minutes": int(
        os.getenv("JWT_ANONYMOUS_EXPIRATION_MINUTES", "60")
    ),
    "widget_browser_session_days": int(os.getenv("WIDGET_BROWSER_SESSION_DAYS", "30")),
    "fernet_key": os.getenv("FERNET_KEY", ""),
    "privacy_policy_version": os.getenv("PRIVACY_POLICY_VERSION", "2026-04-11"),
    # GDPR Art. 5(1)(e) retention windows, enforced by Mongo TTL indexes created
    # at startup (app/api/infrastructure/indexes.py). Conversations must outlive
    # messages, otherwise a conversation expires while its messages remain.
    "retention_messages_days": int(os.getenv("RETENTION_MESSAGES_DAYS", "90")),
    "retention_conversations_days": int(
        os.getenv("RETENTION_CONVERSATIONS_DAYS", "100")
    ),
    "retention_notifications_days": int(
        os.getenv("RETENTION_NOTIFICATIONS_DAYS", "30")
    ),
    "retention_auth_tokens_days": int(os.getenv("RETENTION_AUTH_TOKENS_DAYS", "7")),
    "retention_pii_token_map_hours": int(
        os.getenv("RETENTION_PII_TOKEN_MAP_HOURS", "24")
    ),
    # A consent record is the evidence that processing was lawful, so it has to
    # outlive the data it authorised -- otherwise the conversation is still
    # there and the proof it was allowed is not. Validated against the
    # conversation window at startup.
    "retention_consent_records_days": int(
        os.getenv("RETENTION_CONSENT_RECORDS_DAYS", "1095")
    ),
    # PII masking on the chat path and redaction at document ingestion. The kill
    # switch exists for incident response, not for tuning: with it off, raw
    # customer data reaches the LLM and the embeddings provider again.
    "pii_masking_enabled": os.getenv("PII_MASKING_ENABLED", "true").lower() == "true",
    # Reserved seam for an NER-backed recognizer (Presidio). Off because spaCy
    # has no Lithuanian, Latvian or Estonian model, so it would cost several
    # hundred MB of image to catch almost nothing in the primary market.
    "pii_ner_enabled": os.getenv("PII_NER_ENABLED", "false").lower() == "true",
    "max_active_companies": int(os.getenv("MAX_ACTIVE_COMPANIES", "5")),
    "contact_email": os.getenv("CONTACT_EMAIL", "support@flowabot.com"),
    "rate_limit_public_max_requests": int(
        os.getenv("RATE_LIMIT_PUBLIC_MAX_REQUESTS", "30")
    ),
    "rate_limit_public_window_seconds": int(
        os.getenv("RATE_LIMIT_PUBLIC_WINDOW_SECONDS", "60")
    ),
    "rate_limit_anonymous_max_requests": int(
        os.getenv("RATE_LIMIT_ANONYMOUS_MAX_REQUESTS", "10")
    ),
    "rate_limit_anonymous_window_seconds": int(
        os.getenv("RATE_LIMIT_ANONYMOUS_WINDOW_SECONDS", "60")
    ),
    "rate_limit_anonymous_message_max_requests": int(
        os.getenv("RATE_LIMIT_ANONYMOUS_MESSAGE_MAX_REQUESTS", "30")
    ),
    "rate_limit_anonymous_message_window_seconds": int(
        os.getenv("RATE_LIMIT_ANONYMOUS_MESSAGE_WINDOW_SECONDS", "60")
    ),
    "rate_limit_data_rights_max_requests": int(
        os.getenv("RATE_LIMIT_DATA_RIGHTS_MAX_REQUESTS", "5")
    ),
    "rate_limit_data_rights_window_seconds": int(
        os.getenv("RATE_LIMIT_DATA_RIGHTS_WINDOW_SECONDS", "300")
    ),
    # Window in which a confirmation token issued for an erasure stays valid.
    "erasure_token_ttl_seconds": int(os.getenv("ERASURE_TOKEN_TTL_SECONDS", "300")),
    "gpt_5_4_nano_input_per_1m_usd": float(
        os.getenv("GPT_5_4_NANO_INPUT_PER_1M_USD", "0.22")
    ),
    "gpt_5_4_nano_output_per_1m_usd": float(
        os.getenv("GPT_5_4_NANO_OUTPUT_PER_1M_USD", "1.4")
    ),
    "cors_origins": _build_cors_origins(
        os.getenv("CORS_ORIGINS", ""),
        FRONTEND_BASE_URL,
    ),
    "frontend_base_url": FRONTEND_BASE_URL,
    "email_delivery_mode": os.getenv("EMAIL_DELIVERY_MODE", "smtp"),
    "smtp_host": os.getenv("SMTP_HOST", "smtp.hostinger.com"),
    "smtp_port": int(os.getenv("SMTP_PORT", "465")),
    "smtp_username": os.getenv("SMTP_USERNAME", ""),
    "smtp_password": os.getenv("SMTP_PASSWORD", ""),
    "smtp_from_email": os.getenv("SMTP_FROM_EMAIL", ""),
    "smtp_from_name": os.getenv("SMTP_FROM_NAME", "CS Support Bot"),
    "smtp_use_tls": os.getenv("SMTP_USE_TLS", "true").lower() == "true",
    # --- Task E1: breach detection -------------------------------------------
    # Slack or Discord incoming webhook. Empty means alerts are logged only, and
    # incidents record alert_delivered=False so the gap is visible rather than
    # mistaken for an absence of incidents. See
    # docs/compliance/incident-response.md.
    "security_alert_webhook_url": os.getenv("SECURITY_ALERT_WEBHOOK_URL", ""),
    # How long one (signal, actor) pair stays quiet after alerting. A sustained
    # attack keeps extending its incident, but must not keep posting.
    "security_alert_cooldown_seconds": int(
        os.getenv("SECURITY_ALERT_COOLDOWN_SECONDS", "900")
    ),
    # Thresholds are deliberately loose starting points, set without production
    # traffic to tune against. An alert channel that cries wolf gets muted, and a
    # muted channel is worse than no detector at all.
    "security_bulk_read_threshold": int(
        os.getenv("SECURITY_BULK_READ_THRESHOLD", "100")
    ),
    "security_bulk_read_window_seconds": int(
        os.getenv("SECURITY_BULK_READ_WINDOW_SECONDS", "300")
    ),
    "security_repeated_export_threshold": int(
        os.getenv("SECURITY_REPEATED_EXPORT_THRESHOLD", "3")
    ),
    "security_repeated_export_window_seconds": int(
        os.getenv("SECURITY_REPEATED_EXPORT_WINDOW_SECONDS", "3600")
    ),
    "security_failed_auth_threshold": int(
        os.getenv("SECURITY_FAILED_AUTH_THRESHOLD", "10")
    ),
    "security_failed_auth_window_seconds": int(
        os.getenv("SECURITY_FAILED_AUTH_WINDOW_SECONDS", "300")
    ),
    # Working hours for the off-hours-admin signal, in the business's own
    # timezone -- 03:00 local is the tell, and that is meaningless in UTC.
    "security_off_hours_timezone": os.getenv(
        "SECURITY_OFF_HOURS_TIMEZONE", "Europe/Vilnius"
    ),
    "security_working_hours_start": int(os.getenv("SECURITY_WORKING_HOURS_START", "7")),
    "security_working_hours_end": int(os.getenv("SECURITY_WORKING_HOURS_END", "21")),
}


class Config:
    def __init__(self):
        self.values = VALUES

    def get(self, key: str, default=None):
        return self.values.get(key, default)

    def __getitem__(self, key: str):
        return self.values[key]


config = Config()


# Providers that stay in the registry for local development but must never see
# production traffic. OpenRouter brokers to arbitrary upstream hosts worldwide,
# so an EU guarantee cannot survive it.
_DEVELOPMENT_ONLY_PROVIDERS = frozenset({"openrouter"})


def validate_eu_providers() -> None:
    """
    Task F1. EuroBot's whole claim is that customer data is processed inside the
    EU, so this is not a mode to switch on -- it is unconditional in production.

    Groq and Google are already gone from PROVIDER_REGISTRY. `openrouter`
    survives because it is genuinely useful for testing against cheap models
    locally, and it is the one remaining way to route a real customer
    conversation to a US broker with an unknown downstream host. Enforced here
    rather than written down, because a rule only a README knows is not a
    control.
    """
    if config["environment"] != "production":
        return

    for key, env_name in (
        ("model_provider", "MODEL_PROVIDER"),
        ("embedding_provider", "EMBEDDING_PROVIDER"),
    ):
        if config[key] in _DEVELOPMENT_ONLY_PROVIDERS:
            raise ValueError(
                f"{env_name}={config[key]!r} is development-only and cannot be "
                "used in production: it routes customer data to a non-EU broker. "
                "Use 'openai' (with EU data residency enabled on the account -- "
                "see docs/compliance/openai-eu-residency.md) or 'mistral'."
            )


def validate_startup_config() -> None:
    # Checked in every environment, tests included: a conversation that expires
    # before its messages leaves orphaned message documents behind, which would
    # defeat the retention guarantee rather than merely weaken it.
    messages_days = config["retention_messages_days"]
    conversations_days = config["retention_conversations_days"]
    if conversations_days <= messages_days:
        raise ValueError(
            f"RETENTION_CONVERSATIONS_DAYS ({conversations_days}) must be greater "
            f"than RETENTION_MESSAGES_DAYS ({messages_days}), otherwise "
            "conversations expire before their messages and leave orphans."
        )

    # A consent record proves the processing it authorised was lawful. If it
    # expires first, the conversation outlives its own justification and the
    # record is gone exactly when an auditor would ask for it.
    consent_days = config["retention_consent_records_days"]
    if consent_days <= conversations_days:
        raise ValueError(
            f"RETENTION_CONSENT_RECORDS_DAYS ({consent_days}) must be greater than "
            f"RETENTION_CONVERSATIONS_DAYS ({conversations_days}), otherwise the "
            "consent record expires before the data it authorised."
        )

    validate_eu_providers()

    if config["environment"] == "test":
        return
    jwt_secret_key = config["jwt_secret_key"]
    if len(jwt_secret_key.encode("utf-8")) < 32:
        raise ValueError(
            "JWT_SECRET_KEY must be at least 32 bytes for HS256. "
            'Generate one with: python -c "import secrets; print(secrets.token_urlsafe(32))"'
        )
    admin_jwt_secret_key = config["admin_jwt_secret_key"]
    if len(admin_jwt_secret_key.encode("utf-8")) < 32:
        raise ValueError(
            "ADMIN_JWT_SECRET_KEY must be at least 32 bytes for HS256. "
            'Generate one with: python -c "import secrets; print(secrets.token_urlsafe(32))"'
        )
    if admin_jwt_secret_key == jwt_secret_key:
        raise ValueError(
            "ADMIN_JWT_SECRET_KEY must be different from JWT_SECRET_KEY to "
            "cryptographically isolate platform admin tokens from customer tokens."
        )
    fernet_key = config["fernet_key"]
    if not fernet_key:
        raise ValueError(
            "FERNET_KEY must be configured outside the test environment. "
            'Generate one with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"'
        )
    try:
        Fernet(fernet_key.encode())
    except (ValueError, TypeError, InvalidToken) as error:
        raise ValueError("FERNET_KEY must be a valid Fernet key.") from error


validate_startup_config()
