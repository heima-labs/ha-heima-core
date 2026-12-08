"""Layer-8 health mirrors authoritative Layer-0 causes without polling."""

from typing import get_args

import pytest

from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.runtime_health import DegradationCode
from custom_components.heima.v3.runtime.health_projection import HealthProjection
from custom_components.heima.v3.runtime.persistence_health import (
    DurableWriteOutcome,
    PersistenceHealth,
)


def test_manifest_write_and_degradation_precedence():
    health = HealthProjection()
    seen = []
    health.listen(lambda: seen.append(health.state))
    assert health.state is None
    health.rebuild(manifest_active=False)
    assert health.state == "error"
    assert health.runtime.causes == ("no_active_manifest",)
    health.set_manifest_active(True)
    assert health.state == "ok" and health.runtime.causes == ()
    health.set_degradation("queue_overflow", True)
    assert health.state == "degraded"
    health.record_write_outcome(DurableWriteOutcome("facts", "failed", True))
    assert health.state == "error"
    assert health.runtime.causes == ("persistence_write_failing",)
    health.record_write_outcome(DurableWriteOutcome("clock", "committed", False))
    assert health.state == "error"  # retained facts still failing
    health.record_write_outcome(DurableWriteOutcome("facts", "committed", False))
    assert health.state == "degraded"
    health.set_degradation("queue_overflow", False)
    assert health.state == "ok"
    assert seen == [None, "error", "ok", "degraded", "error", "degraded", "ok"]


def test_no_duplicate_publication_and_uncertain_without_retained_work():
    health = HealthProjection()
    health.rebuild(manifest_active=True)
    seen = []
    health.listen(lambda: seen.append(health.state))
    health.set_manifest_active(True)
    health.record_write_outcome(DurableWriteOutcome("checkpoint", "uncertain", False))
    assert health.state == "error"
    health.record_write_outcome(DurableWriteOutcome("checkpoint", "committed", False))
    assert health.state == "ok"
    assert seen == ["ok", "error", "ok"]


def test_projection_unsubscribe_stops_later_updates():
    health = HealthProjection()
    health.rebuild(manifest_active=True)
    seen = []
    unsubscribe = health.listen(lambda: seen.append(health.state))
    assert seen == ["ok"]
    unsubscribe()
    health.set_degradation("queue_overflow", True)
    assert health.state == "degraded" and seen == ["ok"]


def test_rebuild_preserves_owner_degradations():
    health = HealthProjection()
    health.rebuild(manifest_active=True)
    health.set_degradation("queue_overflow", True)
    health.rebuild(manifest_active=True, restage_mismatch=False)
    assert health.degradation_codes == ("queue_overflow",)
    assert health.state == "degraded"


def test_continuity_failure_has_error_precedence_over_degradation():
    health = HealthProjection()
    health.rebuild(manifest_active=True)
    health.record_write_outcome(DurableWriteOutcome("clock_boundary", "failed", True))
    health.set_degradation("continuity_metadata_unknown", True)
    assert health.runtime.causes == ("persistence_write_failing",)
    assert health.state == "error"
    health.record_write_outcome(DurableWriteOutcome("clock_boundary", "committed", False))
    assert health.state == "degraded"
    health.set_degradation("continuity_metadata_unknown", False)
    assert health.state == "ok"


@pytest.mark.spec("CA4-236/S8")
def test_write_outcome_records_follow_settlements_and_release():
    instants = iter(
        EvidenceInstant(f"2026-12-08T10:00:0{second}.000000+00:00") for second in range(3)
    )
    owner = PersistenceHealth(
        ("continuity_watermark", "notification_outbox"), lambda: next(instants)
    )
    owner.record(DurableWriteOutcome("continuity_watermark", "failed", True))
    owner.record(DurableWriteOutcome("continuity_watermark", "uncertain", True))
    record = owner.records["continuity_watermark"]
    assert (record.failure_count, record.last_failure_outcome) == (2, "uncertain")
    assert record.last_failure_detected_at == "2026-12-08T10:00:01.000000+00:00"
    assert record.retained_failed_work and record.last_commit_at is None
    assert owner.write_failing
    owner.release_failed_work("continuity_watermark")
    assert not owner.records["continuity_watermark"].retained_failed_work
    owner.record(DurableWriteOutcome("continuity_watermark", "committed", False))
    record = owner.records["continuity_watermark"]
    assert record.last_commit_at == "2026-12-08T10:00:02.000000+00:00"
    assert record.failure_count == 2 and not owner.write_failing
    assert "notification_outbox" not in owner.records


@pytest.mark.spec("CA4-236/S12")
@pytest.mark.spec("CA4-236/S13")
def test_degradation_set_is_closed_without_recovery_or_count_ceiling():
    assert get_args(DegradationCode.__value__) == (
        "clock_discontinuity",
        "continuity_metadata_unknown",
        "follow_up_durability_degraded",
        "probe_stale",
        "process_interruption",
        "queue_overflow",
        "storage_pressure",
    )
    health = HealthProjection()
    health.rebuild(manifest_active=True)
    assert health.state == "ok" and health.degradation_codes == ()


@pytest.mark.spec("CA4-236/S15")
def test_health_stays_degraded_until_last_owner_code_closes():
    health = HealthProjection()
    health.rebuild(manifest_active=True)
    health.set_degradation("queue_overflow", True)
    health.set_degradation("process_interruption", True)
    assert health.degradation_codes == ("process_interruption", "queue_overflow")
    health.set_degradation("queue_overflow", False)
    assert health.state == "degraded"
    health.set_degradation("process_interruption", False)
    assert health.state == "ok"


@pytest.mark.parametrize(
    ("outcomes", "expected"),
    [
        ((), False),
        ((("facts", "failed", False),), True),  # failure without a later commit
        ((("facts", "failed", True), ("clock_boundary", "committed", False)), True),  # retained
        ((("facts", "failed", False), ("clock_boundary", "committed", False)), False),
    ],
)
def test_write_failing_mcdc(outcomes, expected):
    owner = PersistenceHealth(("facts", "clock_boundary"))
    for kind, result, retained in outcomes:
        owner.record(DurableWriteOutcome(kind, result, retained))
    assert owner.write_failing is expected
