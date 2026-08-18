import hashlib
import json
import logging
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends
from pymongo.errors import DuplicateKeyError

from app.api.audit.models import (
    GENESIS_HASH,
    PLATFORM_CHAIN_ID,
    AuditAction,
    AuditActorType,
    AuditChainVerification,
    AuditRecord,
    AuditResourceType,
    AuditStatus,
)
from app.api.audit.repository import AuditRepository
from app.api.security.service import SecurityIncidentService

logger = logging.getLogger(__name__)

# Concurrent writers to the same chain collide on the unique (chain_id, seq)
# index rather than forking the chain. Retries are cheap and contention is per
# tenant, so a small bound is enough.
MAX_INSERT_ATTEMPTS = 5


def _canonical_timestamp(value: datetime) -> str:
    """
    Timestamp form used for hashing.

    BSON stores datetimes at millisecond precision and Motor hands them back
    naive, so hashing the raw `datetime` would make every record fail
    verification after a round trip. Normalising to naive-UTC-milliseconds makes
    the hash stable across the write/read boundary.
    """
    if value.tzinfo is not None:
        value = value.astimezone(UTC).replace(tzinfo=None)
    return value.isoformat(timespec="milliseconds")


def compute_hash(
    *,
    seq: int,
    chain_id: str,
    timestamp: datetime,
    actor_id: str | None,
    actor_type: str,
    action: str,
    resource_type: str,
    resource_id: str | None,
    enterprise_id: str | None,
    status: str,
    records_purged: dict[str, int] | None,
    prev_hash: str,
) -> str:
    payload = {
        "seq": seq,
        "chain_id": chain_id,
        "timestamp": _canonical_timestamp(timestamp),
        "actor_id": actor_id,
        "actor_type": str(actor_type),
        "action": str(action),
        "resource_type": str(resource_type),
        "resource_id": resource_id,
        "enterprise_id": enterprise_id,
        "status": str(status),
        "records_purged": records_purged,
        "prev_hash": prev_hash,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class AuditService:
    def __init__(
        self,
        repository: Annotated[AuditRepository, Depends()],
        security: Annotated[SecurityIncidentService, Depends()] = None,
    ):
        self.repository = repository
        # Optional and defaulted so `AuditService(AuditRepository(db))` keeps
        # working for the tests that construct it directly.
        self.security = security

    async def record(
        self,
        *,
        action: AuditAction,
        resource_type: AuditResourceType,
        actor_id: str | None = None,
        actor_type: AuditActorType = AuditActorType.SYSTEM,
        resource_id: str | None = None,
        enterprise_id: str | None = None,
        status: AuditStatus = AuditStatus.SUCCESS,
        records_purged: dict[str, int] | None = None,
    ) -> AuditRecord:
        """
        Append one record. Raises if the write fails.

        Callers on delete paths must let that propagate: a purge without a
        tombstone is a compliance failure, so the request should fail visibly
        rather than report a success that left no trace. Read and auth paths
        should use `record_safe` instead.

        Only identifiers, counts, statuses and timestamps are accepted --
        `AuditRecord` forbids extra fields, so content cannot be smuggled in.
        """
        chain_id = enterprise_id or PLATFORM_CHAIN_ID

        last_error: Exception | None = None
        for _ in range(MAX_INSERT_ATTEMPTS):
            tip = await self.repository.get_last(chain_id)
            seq = (tip["seq"] + 1) if tip else 1
            prev_hash = tip["hash"] if tip else GENESIS_HASH
            timestamp = datetime.now(UTC)

            record = AuditRecord(
                seq=seq,
                chain_id=chain_id,
                timestamp=timestamp,
                actor_id=actor_id,
                actor_type=actor_type,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                enterprise_id=enterprise_id,
                status=status,
                records_purged=records_purged,
                prev_hash=prev_hash,
                hash=compute_hash(
                    seq=seq,
                    chain_id=chain_id,
                    timestamp=timestamp,
                    actor_id=actor_id,
                    actor_type=actor_type,
                    action=action,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    enterprise_id=enterprise_id,
                    status=status,
                    records_purged=records_purged,
                    prev_hash=prev_hash,
                ),
            )

            try:
                await self.repository.insert(record)
                await self._detect(record)
                return record
            except DuplicateKeyError as error:
                # Another writer took this seq. Re-read the tip and rebuild.
                last_error = error

        raise RuntimeError(
            f"Could not append audit record after {MAX_INSERT_ATTEMPTS} attempts "
            f"for chain {chain_id}"
        ) from last_error

    async def _detect(self, record: AuditRecord) -> None:
        """
        Feed the appended record to Task E1's anomaly detectors.

        Hooked here rather than at the ~15 call sites because this is the one
        place every audited event passes through, including `record_safe`.

        Errors are swallowed on purpose. `record` (as opposed to `record_safe`)
        is used on the deletion paths precisely so a failure aborts the request,
        and letting a detector bug propagate would turn "we could not evaluate an
        alerting heuristic" into "the user's erasure request failed".
        """
        if self.security is None:
            return
        try:
            await self.security.evaluate(record)
        except Exception as error:
            logger.error(
                "Anomaly detection failed for action %s: %s",
                record.action,
                type(error).__name__,
            )

    async def record_safe(self, **kwargs) -> None:
        """
        `record` for paths that must not fail because auditing failed -- reads
        and authentication. An audit outage should not lock users out, but it
        must be loud in the logs. Logs the exception type only, never the
        exception text, which can carry data from the failed operation.
        """
        try:
            await self.record(**kwargs)
        except Exception as error:
            logger.error(
                "Failed to write audit record for action %s: %s",
                kwargs.get("action"),
                type(error).__name__,
            )

    async def list_records(
        self,
        *,
        chain_id: str | None = None,
        enterprise_id: str | None = None,
        action: AuditAction | None = None,
        resource_type: AuditResourceType | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int = 50,
        before_seq: int | None = None,
    ) -> list[dict]:
        query: dict = {}
        if chain_id is not None:
            query["chain_id"] = chain_id
        if enterprise_id is not None:
            query["enterprise_id"] = enterprise_id
        if action is not None:
            query["action"] = str(action)
        if resource_type is not None:
            query["resource_type"] = str(resource_type)
        if start is not None or end is not None:
            timestamp_query: dict = {}
            if start is not None:
                timestamp_query["$gte"] = start
            if end is not None:
                timestamp_query["$lte"] = end
            query["timestamp"] = timestamp_query
        return await self.repository.find_page(query, limit, before_seq)

    async def verify_chain(self, chain_id: str) -> AuditChainVerification:
        """
        Walk a chain and recompute every hash. Detects both edits to stored
        records and removals, since a removal breaks the seq run and the
        prev_hash link of the following record.
        """
        records = await self.repository.iter_chain(chain_id)

        expected_prev = GENESIS_HASH
        expected_seq = 1
        for index, stored in enumerate(records):
            if stored["seq"] != expected_seq:
                return AuditChainVerification(
                    chain_id=chain_id,
                    valid=False,
                    records_checked=index,
                    broken_at_seq=stored["seq"],
                    reason=f"expected seq {expected_seq}, found {stored['seq']}",
                )
            if stored["prev_hash"] != expected_prev:
                return AuditChainVerification(
                    chain_id=chain_id,
                    valid=False,
                    records_checked=index,
                    broken_at_seq=stored["seq"],
                    reason="prev_hash does not match the previous record's hash",
                )
            recomputed = compute_hash(
                seq=stored["seq"],
                chain_id=stored["chain_id"],
                timestamp=stored["timestamp"],
                actor_id=stored["actor_id"],
                actor_type=stored["actor_type"],
                action=stored["action"],
                resource_type=stored["resource_type"],
                resource_id=stored["resource_id"],
                enterprise_id=stored["enterprise_id"],
                status=stored["status"],
                records_purged=stored["records_purged"],
                prev_hash=stored["prev_hash"],
            )
            if recomputed != stored["hash"]:
                return AuditChainVerification(
                    chain_id=chain_id,
                    valid=False,
                    records_checked=index,
                    broken_at_seq=stored["seq"],
                    reason="record contents do not match the stored hash",
                )
            expected_prev = stored["hash"]
            expected_seq += 1

        return AuditChainVerification(
            chain_id=chain_id,
            valid=True,
            records_checked=len(records),
            broken_at_seq=None,
            reason=None,
        )
