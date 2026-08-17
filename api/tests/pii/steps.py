from unittest.mock import AsyncMock, MagicMock

from app.api.pii.masker import TokenMapping

# Real identifiers in shape but not in origin: every one of these satisfies the
# checksum of the scheme it belongs to, which is what makes them usable as a
# detection corpus. The invalid twins below differ by one digit.
VALID_LT_PERSONAL_CODES = ["39001010000", "48512011238", "50012310458"]
VALID_EE_PERSONAL_CODE = "61205157778"
VALID_LV_PERSONAL_CODES = ["12079012344", "01018001234"]
# Latvian codes issued since 2017 start `32` and carry no birth date.
LV_POST_2017_PERSONAL_CODE = "32123456789"
VALID_IBANS = [
    "LT75100001000100001000",
    "LV80BANK0000435195001",
    "EE382200221020145685",
]
VALID_CARDS = ["4111111111111111", "5555555555554444"]
VALID_EMAILS = ["jonas@example.com", "first.last+tag@sub.example.co.uk"]
VALID_PHONES = ["+37060012345", "+371 2012 3456", "860012345"]

# One digit off in the check position, or a digit run that belongs to nothing.
INVALID_IDENTIFIERS = [
    "39001010001",
    "12079012345",
    "LT75100001000100001001",
    "4111111111111112",
    "12345678901234",
    "0000000000",
]


def mock_pii_service() -> MagicMock:
    """
    A PiiService stand-in that passes text through untouched, for tests that
    exercise a code path masking happens to run through but are not about
    masking themselves.
    """
    service = MagicMock()
    service.mask = AsyncMock(side_effect=lambda text, **_: (text, TokenMapping()))
    service.unmask = AsyncMock(side_effect=lambda text, **_: text)
    service.unmask_all = AsyncMock(side_effect=lambda texts, **_: texts)
    service.load_mapping = AsyncMock(return_value=TokenMapping())
    service.redact = MagicMock(side_effect=lambda text: text)
    return service


def mock_pii_vault_repository() -> MagicMock:
    repository = MagicMock()
    repository.get_by_conversation = AsyncMock(return_value=[])
    repository.insert_many = AsyncMock(return_value=None)
    repository.delete_by_conversation = AsyncMock(return_value=0)
    return repository
