from hamcrest import assert_that, contains_string, equal_to, is_, is_in

from app.api.infrastructure.language import (
    detect_explicit_language_request,
    detect_supported_language,
)
from app.api.infrastructure.languages import (
    DEFAULT_LANGUAGE_CODE,
    LANGUAGE_REGISTRY,
    STRING_CATALOGS,
    allowed_languages_clause,
    english_name,
    is_supported_language,
    normalize_language,
    strings_for,
    supported_language_codes,
)


class TestLanguageRegistry:
    def test_given_registry_then_ships_english_and_lithuanian(self):
        assert_that(supported_language_codes(), equal_to(["en", "lt"]))

    def test_given_registry_then_default_is_registered(self):
        assert_that(DEFAULT_LANGUAGE_CODE, is_in(LANGUAGE_REGISTRY))

    def test_given_registry_entry_then_carries_names_and_intl_locale(self):
        info = LANGUAGE_REGISTRY["lt"]

        assert_that(info.english_name, equal_to("Lithuanian"))
        assert_that(info.native_name, equal_to("Lietuvių"))
        assert_that(info.intl_locale, equal_to("lt-LT"))

    def test_given_unregistered_code_then_not_supported(self):
        assert_that(is_supported_language("pl"), is_(False))
        assert_that(is_supported_language(None), is_(False))


class TestStringCatalogCompleteness:
    """
    The test that makes D11 real.

    Registering a language without writing its strings would put English copy
    -- including copy about a person's rights -- in front of a visitor who
    chose another language. Failing here is the only thing that stops that, so
    this test is the reason the registry is safe to extend.
    """

    def test_given_every_registered_language_then_a_catalog_exists(self):
        assert_that(set(STRING_CATALOGS), equal_to(set(LANGUAGE_REGISTRY)))

    def test_given_every_catalog_then_every_string_is_non_empty(self):
        for code in LANGUAGE_REGISTRY:
            catalog = STRING_CATALOGS[code]

            assert catalog.greetings, f"{code} has no greetings"
            for greeting in catalog.greetings:
                assert greeting.strip(), f"{code} has an empty greeting"
            for field in (
                "handoff_proposal",
                "no_documents",
                "internal_no_documents",
                "specialist_unavailable",
            ):
                value = getattr(catalog, field)
                assert value and value.strip(), f"{code}.{field} is empty"

    def test_given_a_catalog_then_it_is_not_a_copy_of_english(self):
        """A catalog that was stubbed out with the English strings would pass
        the completeness check above while still shipping English to a
        Lithuanian visitor."""
        english = STRING_CATALOGS["en"]
        for code, catalog in STRING_CATALOGS.items():
            if code == "en":
                continue
            assert_that(
                catalog.handoff_proposal == english.handoff_proposal,
                is_(False),
                f"{code} handoff copy is identical to English",
            )

    def test_given_lithuanian_catalog_then_uses_the_agreed_specialist_phrase(self):
        catalog = strings_for("lt")

        assert_that(catalog.no_documents, contains_string("klientų aptarnavimo"))
        assert_that(catalog.handoff_proposal, contains_string("klientų aptarnavimo"))

    def test_given_greetings_then_every_one_discloses_ai(self):
        """Art. 50(1): the greeting is the first thing a visitor reads, so the
        disclosure has to survive translation."""
        for greeting in strings_for("en").greetings:
            assert_that(greeting, contains_string("AI assistant"))
        for greeting in strings_for("lt").greetings:
            assert_that(greeting, contains_string("dirbtinio intelekto"))


class TestNormalizeLanguage:
    def test_given_legacy_value_then_normalizes_to_code(self):
        assert_that(normalize_language("english"), equal_to("en"))
        assert_that(normalize_language("lithuanian"), equal_to("lt"))

    def test_given_current_code_then_returned_unchanged(self):
        assert_that(normalize_language("lt"), equal_to("lt"))

    def test_given_mixed_case_or_whitespace_then_still_normalizes(self):
        assert_that(normalize_language("  English "), equal_to("en"))
        assert_that(normalize_language("LT"), equal_to("lt"))

    def test_given_regional_tag_then_falls_back_to_base_language(self):
        assert_that(normalize_language("en-GB"), equal_to("en"))
        assert_that(normalize_language("lt_LT"), equal_to("lt"))

    def test_given_unknown_value_then_returns_fallback_rather_than_raising(self):
        """Read-path behaviour: a document written by an older or newer build
        must not 500 a conversation."""
        assert_that(normalize_language("klingon"), equal_to(DEFAULT_LANGUAGE_CODE))
        assert_that(normalize_language(None), equal_to(DEFAULT_LANGUAGE_CODE))
        assert_that(normalize_language(""), equal_to(DEFAULT_LANGUAGE_CODE))

    def test_given_explicit_fallback_then_uses_it(self):
        assert_that(normalize_language("klingon", fallback="lt"), equal_to("lt"))

    def test_given_legacy_value_then_strings_resolve_to_that_language(self):
        """The whole point of read-time normalisation: a document written
        before the registry still gets its own language's copy."""
        assert_that(strings_for("lithuanian"), equal_to(STRING_CATALOGS["lt"]))


class TestPromptLanguageClause:
    def test_given_registry_then_clause_names_every_language(self):
        clause = allowed_languages_clause()

        for info in LANGUAGE_REGISTRY.values():
            assert_that(clause, contains_string(info.english_name))

    def test_given_two_languages_then_clause_reads_as_a_sentence(self):
        assert_that(allowed_languages_clause(), equal_to("English and Lithuanian"))

    def test_given_code_then_english_name_resolves(self):
        assert_that(english_name("lt"), equal_to("Lithuanian"))
        assert_that(english_name("lithuanian"), equal_to("Lithuanian"))


class TestDetectionReturnsCodes:
    def test_given_lithuanian_text_then_detects_lt(self):
        assert_that(
            detect_supported_language("Sveiki, ar galite padėti?"), equal_to("lt")
        )

    def test_given_english_text_then_detects_en(self):
        assert_that(detect_supported_language("Hello, can you help?"), equal_to("en"))

    def test_given_explicit_request_then_returns_code(self):
        assert_that(
            detect_explicit_language_request("answer in English"), equal_to("en")
        )
        assert_that(
            detect_explicit_language_request("atsakyk lietuviškai"), equal_to("lt")
        )

    def test_given_no_request_then_returns_none(self):
        assert_that(detect_explicit_language_request("what are your hours?"), is_(None))
