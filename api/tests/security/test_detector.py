from datetime import UTC, datetime

from hamcrest import assert_that, equal_to, is_, none, not_none

from app.api.security.detector import AnomalyDetector, is_off_hours
from app.api.security.models import SecuritySignal
from app.config import config

SIGNAL = SecuritySignal.BULK_READ


def _detector(threshold: int = 3, window_seconds: int = 60) -> AnomalyDetector:
    return AnomalyDetector({SIGNAL: (threshold, window_seconds)})


class TestSlidingWindow:
    def test_given_events_below_threshold_when_observed_then_no_breach(self):
        detector = _detector(threshold=3)

        assert_that(detector.observe(SIGNAL, "actor_1", now=100.0), is_(none()))
        assert_that(detector.observe(SIGNAL, "actor_1", now=101.0), is_(none()))

    def test_given_threshold_reached_when_observed_then_reports_count_and_start(self):
        detector = _detector(threshold=3, window_seconds=60)

        detector.observe(SIGNAL, "actor_1", now=100.0)
        detector.observe(SIGNAL, "actor_1", now=101.0)
        breach = detector.observe(SIGNAL, "actor_1", now=102.0)

        assert_that(breach, is_(not_none()))
        count, window_start = breach
        assert_that(count, is_(equal_to(3)))
        # The whole evaluation window, not the earliest retained event.
        assert_that(window_start, is_(equal_to(42.0)))

    def test_given_threshold_of_one_then_window_does_not_collapse_to_an_instant(self):
        # Would otherwise make the Art. 33 scope query for cross_tenant_attempt
        # cover zero seconds and report nothing was touched.
        detector = _detector(threshold=1, window_seconds=60)

        count, window_start = detector.observe(SIGNAL, "actor_1", now=100.0)

        assert_that(count, is_(equal_to(1)))
        assert_that(window_start, is_(equal_to(40.0)))

    def test_given_events_outside_window_when_observed_then_they_expire(self):
        detector = _detector(threshold=3, window_seconds=60)

        detector.observe(SIGNAL, "actor_1", now=100.0)
        detector.observe(SIGNAL, "actor_1", now=101.0)
        # 200s later the first two have aged out, so this is event 1 of a new
        # window rather than the third of the old one.
        assert_that(detector.observe(SIGNAL, "actor_1", now=300.0), is_(none()))

    def test_given_two_actors_when_observed_then_windows_are_independent(self):
        detector = _detector(threshold=2)

        detector.observe(SIGNAL, "actor_1", now=100.0)
        # One event each: neither actor should trip, even though there are two
        # events in total.
        assert_that(detector.observe(SIGNAL, "actor_2", now=100.0), is_(none()))


class TestAlertCooldown:
    def test_given_first_breach_when_checked_then_alerts(self):
        detector = _detector()

        assert_that(
            detector.should_alert(SIGNAL, "actor_1", 900, now=100.0),
            is_(equal_to(True)),
        )

    def test_given_repeat_within_cooldown_when_checked_then_suppressed(self):
        detector = _detector()

        detector.should_alert(SIGNAL, "actor_1", 900, now=100.0)

        assert_that(
            detector.should_alert(SIGNAL, "actor_1", 900, now=500.0),
            is_(equal_to(False)),
        )

    def test_given_cooldown_elapsed_when_checked_then_alerts_again(self):
        detector = _detector()

        detector.should_alert(SIGNAL, "actor_1", 900, now=100.0)

        assert_that(
            detector.should_alert(SIGNAL, "actor_1", 900, now=1100.0),
            is_(equal_to(True)),
        )

    def test_given_other_actor_when_checked_then_cooldown_does_not_apply(self):
        detector = _detector()

        detector.should_alert(SIGNAL, "actor_1", 900, now=100.0)

        assert_that(
            detector.should_alert(SIGNAL, "actor_2", 900, now=100.0),
            is_(equal_to(True)),
        )


class TestOffHours:
    def test_given_midday_local_when_checked_then_within_hours(self):
        # 12:00 UTC is 14:00 or 15:00 in Europe/Vilnius year round -- inside the
        # default 07-21 window under either offset.
        assert_that(
            is_off_hours(datetime(2026, 6, 1, 12, 0, tzinfo=UTC)), is_(equal_to(False))
        )

    def test_given_small_hours_local_when_checked_then_off_hours(self):
        assert_that(
            is_off_hours(datetime(2026, 6, 1, 0, 30, tzinfo=UTC)), is_(equal_to(True))
        )

    def test_given_unknown_timezone_when_checked_then_falls_back_without_raising(self):
        original = config.values["security_off_hours_timezone"]
        config.values["security_off_hours_timezone"] = "Not/AZone"
        try:
            # Degrades to UTC rather than disabling the signal or blowing up the
            # audit write that triggered it.
            assert_that(
                is_off_hours(datetime(2026, 6, 1, 3, 0, tzinfo=UTC)),
                is_(equal_to(True)),
            )
        finally:
            config.values["security_off_hours_timezone"] = original
