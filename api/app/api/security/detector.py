import logging
from collections import defaultdict
from datetime import datetime
from time import time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.api.security.models import SecuritySignal
from app.config import config

logger = logging.getLogger(__name__)


class AnomalyDetector:
    """
    In-memory sliding-window counters, one window per (signal, actor).

    Deliberately the same shape as `SimpleRateLimiter` in
    infrastructure/rate_limit.py, whose comment already anticipated this task.
    No new infrastructure: counting happens in the API process, so a restart
    forgets partial windows. That is an accepted trade -- the durable record is
    the audit log, which is complete regardless, and the scope queries recompute
    from it. What would be lost is at most a delayed alert, not evidence.

    A multi-process deployment gets one detector per worker, so effective
    thresholds are per worker. The thresholds are starting points to be tuned
    against real traffic anyway (see docs/compliance/incident-response.md); if
    the API is ever scaled out widely, this is the piece to move to Redis.
    """

    def __init__(self, rules: dict[SecuritySignal, tuple[int, int]]):
        # signal -> (threshold, window_seconds)
        self.rules = rules
        self._events: dict[tuple[str, str | None], list[float]] = defaultdict(list)
        self._alerted_at: dict[tuple[str, str | None], float] = {}

    def observe(
        self, signal: SecuritySignal, actor_id: str | None, now: float | None = None
    ) -> tuple[int, float] | None:
        """
        Record one occurrence. Returns `(count, window_start)` if this pushed the
        actor over the threshold for the signal, otherwise None.

        `window_start` is the start of the whole evaluation window, not the
        timestamp of the earliest retained event. Those differ, and the
        distinction matters: for a threshold-1 signal like
        `cross_tenant_attempt` the earliest retained event *is* the current one,
        so reporting it would collapse the incident's event window to a single
        instant and make the Art. 33 scope query return nothing. The window
        bound is also the more honest claim -- it is the period the detector was
        actually considering when it decided something was wrong.
        """
        threshold, window_seconds = self.rules[signal]
        now = time() if now is None else now
        key = (str(signal), actor_id)
        window_start = now - window_seconds

        recent = [t for t in self._events[key] if t > window_start]
        recent.append(now)
        self._events[key] = recent

        if len(recent) < threshold:
            return None
        return len(recent), window_start

    def should_alert(
        self,
        signal: SecuritySignal,
        actor_id: str | None,
        cooldown_seconds: int,
        now: float | None = None,
    ) -> bool:
        """
        Whether to actually post to the human channel.

        Without this, a sustained attack posts a webhook message for every audit
        write it causes, and the channel gets muted -- which would defeat the
        control far more thoroughly than a missing alert. The incident record is
        still updated on every trip; only the notification is throttled.
        """
        now = time() if now is None else now
        key = (str(signal), actor_id)
        last = self._alerted_at.get(key)
        if last is not None and now - last < cooldown_seconds:
            return False
        self._alerted_at[key] = now
        return True


def _off_hours_zone() -> ZoneInfo:
    name = config["security_off_hours_timezone"]
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        # Falling back to UTC shifts when the window fires rather than disabling
        # the signal. A misconfigured timezone should degrade the detector, not
        # silently switch it off.
        logger.warning(
            "Unknown SECURITY_OFF_HOURS_TIMEZONE %r; falling back to UTC", name
        )
        return ZoneInfo("UTC")


def is_off_hours(moment: datetime) -> bool:
    """
    Whether `moment` falls outside configured working hours in the business's
    own timezone. Admin activity at 03:00 local is the classic shape of a
    credential being used by someone other than its owner.
    """
    local = moment.astimezone(_off_hours_zone())
    start = config["security_working_hours_start"]
    end = config["security_working_hours_end"]
    return not (start <= local.hour < end)
