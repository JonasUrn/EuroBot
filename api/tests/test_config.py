import pytest

from app.config import config, validate_startup_config


def test_given_non_test_environment_without_fernet_key_when_validating_then_raises(
    monkeypatch,
):
    monkeypatch.setitem(config.values, "environment", "production")
    monkeypatch.setitem(config.values, "fernet_key", "")
    monkeypatch.setitem(config.values, "jwt_secret_key", "a" * 32)
    monkeypatch.setitem(config.values, "admin_jwt_secret_key", "b" * 32)

    with pytest.raises(ValueError, match="FERNET_KEY must be configured"):
        validate_startup_config()


def test_given_conversations_expiring_before_messages_when_validating_then_raises(
    monkeypatch,
):
    # Conversations must outlive their messages, otherwise the conversation TTL
    # fires first and leaves orphaned message documents behind.
    monkeypatch.setitem(config.values, "retention_messages_days", 90)
    monkeypatch.setitem(config.values, "retention_conversations_days", 30)

    with pytest.raises(ValueError, match="RETENTION_CONVERSATIONS_DAYS"):
        validate_startup_config()


def test_given_equal_retention_windows_when_validating_then_raises(monkeypatch):
    monkeypatch.setitem(config.values, "retention_messages_days", 90)
    monkeypatch.setitem(config.values, "retention_conversations_days", 90)

    with pytest.raises(ValueError, match="RETENTION_CONVERSATIONS_DAYS"):
        validate_startup_config()


def test_given_default_retention_windows_when_validating_then_passes():
    # The defaults themselves must satisfy the rule; this fails loudly if
    # someone edits them into an inconsistent pair.
    validate_startup_config()
