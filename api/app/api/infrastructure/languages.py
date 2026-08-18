"""
The language registry: one place that decides which languages the assistant
may answer in, and what every localised string is in each of them.

Languages are keyed by BCP-47 code (`en`, `lt`). Before this module the key was
the long English word -- `"english"` / `"lithuanian"` -- and that same string
was simultaneously a `StrEnum` member, a MongoDB value, a prompt token, a
dictionary key for every localised bot message, and the input to a hand-written
`Intl` ternary in the widget. Adding a third language meant touching all five
meanings of one string.

Adding a language now is deliberately two edits and nothing else: a
`LANGUAGE_REGISTRY` entry and a `STRING_CATALOGS` entry.
`tests/infrastructure/test_languages.py` fails if you do only the first, so a
half-registered language cannot reach a visitor -- which is the point, since
these strings include rights-bearing copy that must not silently fall back to
English.

There is **no migration script**. Documents written before this module hold
`"english"` / `"lithuanian"`, and `normalize_language()` maps them at read time.
That matches how the rest of the repo evolves its schema (every `_to_response`
in `enterprise_settings/service.py` is a `data.get(key, default)`). Writes
always store codes.
"""

from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class LanguageInfo:
    """One registered language.

    `intl_locale` exists so the widget stops deriving a locale from the
    language name with a ternary; it is what gets handed to `Intl`.
    """

    code: str
    english_name: str
    native_name: str
    intl_locale: str


LANGUAGE_REGISTRY: MappingProxyType[str, LanguageInfo] = MappingProxyType(
    {
        "en": LanguageInfo(
            code="en",
            english_name="English",
            native_name="English",
            intl_locale="en-US",
        ),
        "lt": LanguageInfo(
            code="lt",
            english_name="Lithuanian",
            native_name="Lietuvių",
            intl_locale="lt-LT",
        ),
    }
)

DEFAULT_LANGUAGE_CODE = "en"

# Values written by the pre-registry schema. Read-time only -- nothing writes
# these back.
_LEGACY_ALIASES: MappingProxyType[str, str] = MappingProxyType(
    {
        "english": "en",
        "lithuanian": "lt",
    }
)


@dataclass(frozen=True)
class LanguageStrings:
    """Every localised string the backend emits, for one language.

    Consolidated from four dicts across two files:
    `GREETING_MESSAGES_BY_LANGUAGE`, `NO_DOCUMENTS_RESPONSE_BY_LANGUAGE` and its
    internal variant in `langchain/config.py`, and
    `HANDOFF_MESSAGES_BY_LANGUAGE` in `conversation/chat_message_service.py`.
    `specialist_unavailable` was not localised at all before this -- a
    Lithuanian visitor read it in English.
    """

    greetings: tuple[str, ...]
    handoff_proposal: str
    no_documents: str
    internal_no_documents: str
    specialist_unavailable: str


STRING_CATALOGS: MappingProxyType[str, LanguageStrings] = MappingProxyType(
    {
        "en": LanguageStrings(
            greetings=(
                "Hello! I'm an AI assistant. How can I help you today?",
                "Hi there! I'm an AI assistant. What can I help you with?",
                "Welcome! You're talking to an AI assistant. How may I help?",
                "Hello! I'm an AI assistant here to help. What do you need?",
                "Hi! I'm an AI assistant. How can I assist you today?",
                "Welcome! I'm an AI assistant. What can I help you with?",
                "Hello! I'm an AI assistant. What questions do you have for me?",
                "Hi there! I'm an AI assistant and ready to help. What do you need?",
            ),
            handoff_proposal=(
                "I can connect you with a support specialist. "
                "Please choose to continue with live support."
            ),
            no_documents=(
                "I don't have any relevant documentation available yet. "
                "Do you want to contact our support team specialist for further "
                "assistance?"
            ),
            internal_no_documents=(
                "I do not have information about that in the internal documentation."
            ),
            specialist_unavailable=(
                "This specialist is no longer available. "
                "Please wait for another specialist to assist you."
            ),
        ),
        "lt": LanguageStrings(
            greetings=(
                "Sveiki! Esu dirbtinio intelekto (DI) asistentas. "
                "Kuo galiu jums padėti šiandien?",
                "Labas! Esu dirbtinio intelekto (DI) asistentas. Kuo galiu padėti?",
                "Sveiki atvykę! Bendraujate su dirbtinio intelekto (DI) asistentu. "
                "Kaip galiu jums padėti?",
                "Sveiki! Esu dirbtinio intelekto (DI) asistentas ir esu pasiruošęs "
                "padėti. Ko jums reikia?",
            ),
            handoff_proposal=(
                "Galiu sujungti jus su klientų aptarnavimo specialistu. "
                "Pasirinkite tęsti su klientų aptarnavimo specialistu."
            ),
            no_documents=(
                "Kol kas neturiu aktualios dokumentacijos. "
                "Ar norite susisiekti su klientų aptarnavimo specialistu?"
            ),
            internal_no_documents=(
                "Vidinėje dokumentacijoje neturiu informacijos apie tai."
            ),
            specialist_unavailable=(
                "Šis specialistas nebepasiekiamas. "
                "Palaukite, kol jums padės kitas specialistas."
            ),
        ),
    }
)


def supported_language_codes() -> list[str]:
    """Registered codes, in registry order."""
    return list(LANGUAGE_REGISTRY)


def is_supported_language(value: str | None) -> bool:
    return value in LANGUAGE_REGISTRY


def normalize_language(value: str | None, fallback: str = DEFAULT_LANGUAGE_CODE) -> str:
    """
    Coerce anything that has ever been stored in a `language` field to a
    registered code.

    Accepts a current code (`en`), a legacy long name (`english`), and a
    regional tag (`en-GB` -> `en`) so a browser-supplied value does not have to
    be sanitised at every call site. Anything unrecognised becomes `fallback`
    rather than raising: this runs on the read path, and a document written by
    an older build must not 500 a conversation.
    """
    if not value:
        return fallback
    candidate = str(value).strip().lower().replace("_", "-")
    if candidate in LANGUAGE_REGISTRY:
        return candidate
    if candidate in _LEGACY_ALIASES:
        return _LEGACY_ALIASES[candidate]
    base = candidate.split("-", 1)[0]
    if base in LANGUAGE_REGISTRY:
        return base
    if base in _LEGACY_ALIASES:
        return _LEGACY_ALIASES[base]
    return fallback


def language_info(code: str | None) -> LanguageInfo:
    return LANGUAGE_REGISTRY[normalize_language(code)]


def strings_for(code: str | None) -> LanguageStrings:
    """
    The catalog for a language, guaranteed complete.

    `normalize_language` has already collapsed anything unregistered to the
    default, and the registry/catalog parity test guarantees the lookup exists,
    so this cannot return a partially-English catalog.
    """
    return STRING_CATALOGS[normalize_language(code)]


def english_name(code: str | None) -> str:
    return language_info(code).english_name


def allowed_languages_clause() -> str:
    """
    The allowed-language list as the system prompts want to read it.

    Both prompts used to hardcode "English and Lithuanian only", so a third
    registered language would have failed silently at the prompt layer -- the
    registry would allow it and the model would be told not to use it.
    """
    names = [info.english_name for info in LANGUAGE_REGISTRY.values()]
    if len(names) == 1:
        return names[0]
    return f"{', '.join(names[:-1])} and {names[-1]}"
