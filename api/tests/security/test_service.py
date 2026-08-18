from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from hamcrest import assert_that, contains_inanyorder, equal_to, has_length, is_, none
from pydantic import ValidationError

from app.api.audit.models import (
    AuditAction,
    AuditActorType,
    AuditResourceType,
    AuditStatus,
)
from app.api.audit.repository import AuditRepository
from app.api.security.alerting import OutboxAlerter
from app.api.security.models import IncidentStatus, SecurityIncident, SecuritySignal
from app.api.security.repository import SecurityIncidentRepository
from app.api.security.service import SecurityIncidentService, detector, signals_for
from tests.security.steps import ENTERPRISE_ID, incidents_in, make_audit_record


@pytest.fixture(autouse=True)
def reset_detector():
    """
    The detector is a process-wide singleton, like the rate limiters it is
    modelled on, so its windows would otherwise leak between tests.
    """
    detector._events.clear()
    detector._alerted_at.clear()
    original_rules = dict(detector.rules)
    yield
    detector._events.clear()
    detector._alerted_at.clear()
    detector.rules = original_rules


@pytest_asyncio.fixture
async def alerter() -> OutboxAlerter:
    return OutboxAlerter()


@pytest_asyncio.fixture
async def service(test_db, audit_db, alerter) -> SecurityIncidentService:
    return SecurityIncidentService(
        SecurityIncidentRepository(test_db), AuditRepository(audit_db), alerter
    )


class TestSignalMapping:
    def test_given_cross_tenant_denial_then_maps_to_cross_tenant_signal(self):
        record = make_audit_record(
            action=AuditAction.ACCESS_CROSS_TENANT_DENIED,
            status=AuditStatus.FAILURE,
        )

        assert_that(
            signals_for(record),
            contains_inanyorder(SecuritySignal.CROSS_TENANT_ATTEMPT),
        )

    def test_given_failed_login_then_maps_to_failed_auth_signal(self):
        record = make_audit_record(
            action=AuditAction.AUTH_LOGIN, status=AuditStatus.FAILURE
        )

        assert_that(
            signals_for(record), contains_inanyorder(SecuritySignal.FAILED_AUTH_SPIKE)
        )

    def test_given_successful_login_then_maps_to_no_signal(self):
        record = make_audit_record(
            action=AuditAction.AUTH_LOGIN, status=AuditStatus.SUCCESS
        )

        assert_that(signals_for(record), has_length(0))

    def test_given_export_then_maps_to_repeated_export_signal(self):
        record = make_audit_record(action=AuditAction.DATA_EXPORT)

        assert_that(
            signals_for(record), contains_inanyorder(SecuritySignal.REPEATED_EXPORT)
        )

    def test_given_document_read_then_maps_to_bulk_read_signal(self):
        record = make_audit_record(action=AuditAction.DOCUMENT_READ)

        assert_that(signals_for(record), contains_inanyorder(SecuritySignal.BULK_READ))

    def test_given_admin_reading_at_night_then_maps_to_both_signals(self):
        record = make_audit_record(
            action=AuditAction.DOCUMENT_READ,
            actor_type=AuditActorType.PLATFORM_ADMIN,
            timestamp=datetime(2026, 6, 1, 0, 30, tzinfo=UTC),
        )

        # One record can feed more than one detector, and must not be
        # short-circuited after the first match.
        assert_that(
            signals_for(record),
            contains_inanyorder(
                SecuritySignal.BULK_READ, SecuritySignal.OFF_HOURS_ADMIN
            ),
        )


class TestIncidentCreation:
    @pytest.mark.asyncio
    async def test_given_single_cross_tenant_attempt_then_opens_incident(
        self, service, test_db
    ):
        record = make_audit_record(
            action=AuditAction.ACCESS_CROSS_TENANT_DENIED,
            status=AuditStatus.FAILURE,
        )

        await service.evaluate(record)

        stored = await incidents_in(test_db)
        assert_that(stored, has_length(1))
        assert_that(
            stored[0]["signal"], is_(equal_to(str(SecuritySignal.CROSS_TENANT_ATTEMPT)))
        )
        assert_that(stored[0]["threshold"], is_(equal_to(1)))
        assert_that(stored[0]["status"], is_(equal_to(str(IncidentStatus.OPEN))))

    @pytest.mark.asyncio
    async def test_given_reads_below_threshold_then_no_incident(self, service, test_db):
        detector.rules[SecuritySignal.BULK_READ] = (5, 300)

        for _ in range(4):
            await service.evaluate(make_audit_record(action=AuditAction.DOCUMENT_READ))

        assert_that(await incidents_in(test_db), has_length(0))

    @pytest.mark.asyncio
    async def test_given_reads_at_threshold_then_opens_one_incident(
        self, service, test_db
    ):
        detector.rules[SecuritySignal.BULK_READ] = (5, 300)

        for _ in range(5):
            await service.evaluate(make_audit_record(action=AuditAction.DOCUMENT_READ))

        assert_that(await incidents_in(test_db), has_length(1))

    @pytest.mark.asyncio
    async def test_given_sustained_activity_then_extends_rather_than_duplicates(
        self, service, test_db
    ):
        detector.rules[SecuritySignal.BULK_READ] = (2, 300)

        for _ in range(6):
            await service.evaluate(make_audit_record(action=AuditAction.DOCUMENT_READ))

        stored = await incidents_in(test_db)
        # One incident, not five. detected_at anchors the 72h Art. 33 clock, so
        # continuing activity must not keep resetting it.
        assert_that(stored, has_length(1))
        assert_that(stored[0]["observed_count"], is_(equal_to(6)))

    @pytest.mark.asyncio
    async def test_given_sustained_activity_then_detected_at_does_not_move(
        self, service, test_db
    ):
        detector.rules[SecuritySignal.BULK_READ] = (2, 300)

        await service.evaluate(make_audit_record(action=AuditAction.DOCUMENT_READ))
        await service.evaluate(make_audit_record(action=AuditAction.DOCUMENT_READ))
        first = (await incidents_in(test_db))[0]["detected_at"]

        later = datetime.now(UTC) + timedelta(minutes=5)
        await service.evaluate(
            make_audit_record(action=AuditAction.DOCUMENT_READ, timestamp=later)
        )

        stored = (await incidents_in(test_db))[0]
        assert_that(stored["detected_at"], is_(equal_to(first)))
        assert_that(stored["event_window_end"] > first, is_(equal_to(True)))

    @pytest.mark.asyncio
    async def test_given_different_actors_then_separate_incidents(
        self, service, test_db
    ):
        for actor in ("actor_1", "actor_2"):
            await service.evaluate(
                make_audit_record(
                    action=AuditAction.ACCESS_CROSS_TENANT_DENIED,
                    actor_id=actor,
                    status=AuditStatus.FAILURE,
                )
            )

        assert_that(await incidents_in(test_db), has_length(2))


class TestAlerting:
    @pytest.mark.asyncio
    async def test_given_new_incident_then_alert_is_sent(self, service, alerter):
        await service.evaluate(
            make_audit_record(
                action=AuditAction.ACCESS_CROSS_TENANT_DENIED,
                status=AuditStatus.FAILURE,
            )
        )

        assert_that(alerter.sent, has_length(1))

    @pytest.mark.asyncio
    async def test_given_sustained_activity_then_only_one_alert_within_cooldown(
        self, service, alerter, test_db
    ):
        detector.rules[SecuritySignal.BULK_READ] = (2, 300)

        for _ in range(10):
            await service.evaluate(make_audit_record(action=AuditAction.DOCUMENT_READ))

        # Nine trips, one message. A channel that receives ten alerts for one
        # attack gets muted, which would defeat the control entirely.
        assert_that(alerter.sent, has_length(1))
        assert_that(
            (await incidents_in(test_db))[0]["observed_count"], is_(equal_to(10))
        )

    @pytest.mark.asyncio
    async def test_given_alert_delivered_then_recorded_on_incident(
        self, service, test_db
    ):
        await service.evaluate(
            make_audit_record(
                action=AuditAction.ACCESS_CROSS_TENANT_DENIED,
                status=AuditStatus.FAILURE,
            )
        )

        assert_that(
            (await incidents_in(test_db))[0]["alert_delivered"], is_(equal_to(True))
        )

    @pytest.mark.asyncio
    async def test_given_alert_text_then_contains_no_content_fields(
        self, service, alerter
    ):
        await service.evaluate(
            make_audit_record(
                action=AuditAction.ACCESS_CROSS_TENANT_DENIED,
                status=AuditStatus.FAILURE,
            )
        )

        from app.api.security.alerting import format_alert

        incident, incident_id = alerter.sent[0]
        text = format_alert(incident, incident_id)
        # Identifiers, counts and timestamps only -- an alert lands in a chat
        # channel with far weaker access control than the database.
        assert_that("@" in text, is_(equal_to(False)))


class TestIncidentModel:
    def test_given_extra_field_then_rejected(self):
        # Mirrors AuditRecord: an incident must never become a convenient place
        # to copy message text or personal data.
        with pytest.raises(ValidationError):
            SecurityIncident(
                signal=SecuritySignal.BULK_READ,
                detected_at=datetime.now(UTC),
                event_window_start=datetime.now(UTC),
                event_window_end=datetime.now(UTC),
                actor_id="actor_1",
                actor_type=AuditActorType.USER,
                enterprise_id=ENTERPRISE_ID,
                threshold=1,
                observed_count=1,
                status=IncidentStatus.OPEN,
                alert_delivered=False,
                message_content="the user said something private",
            )


class TestScopeQueries:
    @pytest.mark.asyncio
    async def test_given_incident_then_scope_counts_distinct_resources(
        self, service, audit_db, test_db
    ):
        from app.api.audit.service import AuditService

        audit_service = AuditService(AuditRepository(audit_db))
        for index in range(6):
            await audit_service.record(
                action=AuditAction.DOCUMENT_READ,
                resource_type=AuditResourceType.DOCUMENT,
                actor_id="actor_1",
                actor_type=AuditActorType.USER,
                # Three distinct documents, read twice each.
                resource_id=f"doc_{index % 3}",
                enterprise_id=ENTERPRISE_ID,
            )

        await service.evaluate(
            make_audit_record(
                action=AuditAction.ACCESS_CROSS_TENANT_DENIED,
                status=AuditStatus.FAILURE,
                timestamp=datetime.now(UTC) + timedelta(minutes=1),
            )
        )
        incident_id = (await incidents_in(test_db))[0]["_id"]

        scope = await service.scope_for(str(incident_id))

        assert_that(scope.total_records, is_(equal_to(6)))
        assert_that(scope.distinct_resources, is_(equal_to(3)))
        assert_that(scope.distinct_enterprises, is_(equal_to(1)))
        assert_that(scope.records_by_resource_type["document"], is_(equal_to(6)))

    @pytest.mark.asyncio
    async def test_given_unknown_incident_then_scope_is_none(self, service):
        assert_that(await service.scope_for("507f1f77bcf86cd799439011"), is_(none()))
