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
