from dataclasses import dataclass
from enum import StrEnum


class PiiEntityType(StrEnum):
    EMAIL = "email"
    PHONE = "phone"
    IBAN = "iban"
    CARD = "card"
    PERSONAL_CODE = "personal_code"


# Label that appears inside the placeholder the LLM, the embeddings provider and
# the database all see. Deliberately human-readable: a masked transcript still
# has to be followable by a person reading it in the admin panel, and the model
# answers better when it can tell an email from a phone number.
TOKEN_LABELS: dict[PiiEntityType, str] = {
    PiiEntityType.EMAIL: "Email",
    PiiEntityType.PHONE: "Phone",
    PiiEntityType.IBAN: "IBAN",
    PiiEntityType.CARD: "Card",
    PiiEntityType.PERSONAL_CODE: "PersonalCode",
}

# Replacement used on the irreversible path (document ingestion). No counter and
# no vault entry, so two different emails in one document collapse onto the same
# marker -- that is the point: nothing here is ever meant to be reversed.
REDACTION_LABELS: dict[PiiEntityType, str] = {
    PiiEntityType.EMAIL: "[EMAIL]",
    PiiEntityType.PHONE: "[PHONE]",
    PiiEntityType.IBAN: "[IBAN]",
    PiiEntityType.CARD: "[CARD]",
    PiiEntityType.PERSONAL_CODE: "[PERSONAL_CODE]",
}


@dataclass(frozen=True)
class Span:
    """One detected entity, as offsets into the text it was found in."""

    start: int
    end: int
    entity_type: PiiEntityType
    value: str
