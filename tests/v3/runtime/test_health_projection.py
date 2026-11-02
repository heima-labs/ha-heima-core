"""Layer-8 health mirrors authoritative Layer-0 causes without polling."""

from custom_components.heima.v3.runtime.health_projection import HealthProjection
from custom_components.heima.v3.runtime.persistence_health import DurableWriteOutcome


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
    health.set_degradation("recovery", True)
    assert health.state == "degraded"
    health.record_write_outcome(DurableWriteOutcome("facts", "failed", True))
    assert health.state == "error"
    assert health.runtime.causes == ("persistence_write_failing",)
    health.record_write_outcome(DurableWriteOutcome("clock", "committed", False))
    assert health.state == "error"  # retained facts still failing
    health.record_write_outcome(DurableWriteOutcome("facts", "committed", False))
    assert health.state == "degraded"
    health.set_degradation("recovery", False)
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
