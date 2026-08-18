import inspect

from hamcrest import assert_that, calling, empty, is_, raises
from pydantic import ValidationError

from app.api.audit.models import AuditRecord
from app.api.audit.repository import AuditRepository
from app.api.infrastructure.database import BaseRepository

MUTATING_METHOD_NAMES = (
    "update",
    "update_one",
    "update_many",
    "delete",
    "delete_one",
    "delete_many",
    "replace",
    "replace_one",
    "drop",
)


class TestAuditRepositoryIsAppendOnly:
    def test_given_audit_repository_when_inspecting_then_has_no_mutating_methods(self):
        found = [
            name for name in MUTATING_METHOD_NAMES if hasattr(AuditRepository, name)
        ]

        assert_that(found, is_(empty()))

    def test_given_audit_repository_when_inspecting_then_does_not_inherit_base(self):
        # BaseRepository ships update() and delete(). Inheriting it would put a
        # mutation path on the audit log one autocomplete away, which is exactly
        # what the append-only guarantee forbids.
        assert_that(issubclass(AuditRepository, BaseRepository), is_(False))

    def test_given_base_repository_when_inspecting_then_still_has_mutators(self):
        # Guards the test above against silently passing if BaseRepository ever
        # drops its mutators and the inheritance check stops meaning anything.
        assert_that(hasattr(BaseRepository, "update"), is_(True))
        assert_that(hasattr(BaseRepository, "delete"), is_(True))

    def test_given_audit_repository_when_listing_public_methods_then_all_are_reads_or_insert(
        self,
    ):
        public = {
            name
            for name, _ in inspect.getmembers(AuditRepository, inspect.isfunction)
            if not name.startswith("_")
        }

        # Exact set, not a subset check: the point is that adding a method here
        # is a deliberate act. `scope_for_actor` is Task E1's Art. 33 scope
        # aggregation -- a read, and the only write remains `insert`.
        assert_that(
            public,
            is_(
                {
                    "insert",
                    "get_last",
                    "find_page",
                    "iter_chain",
                    "scope_for_actor",
                }
            ),
        )

    def test_given_audit_record_when_adding_unknown_field_then_rejected(self):
        # extra="forbid" is what stops a call site attaching message text or a
        # filename to a record.
        assert_that(
            calling(AuditRecord).with_args(content="secret message"),
            raises(ValidationError),
        )
