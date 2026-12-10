"""A4 slow-path health handoff and retry-queue budget publication."""

from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.runtime_resource_health import (
    ResourceCapability,
    RuntimeResourceProbeSnapshot,
)
from custom_components.heima.v3.runtime.pending_facts import BoundedPendingFacts
from custom_components.heima.v3.runtime.resource_health import RuntimeResourceHealthOwner
from custom_components.heima.v3.runtime.resource_health_publication import (
    RuntimeResourceHealthPublisher,
)

FLOOR = 32 * 1024 * 1024


class _BudgetPort:
    def __init__(self, pending: BoundedPendingFacts) -> None:
        self.pending = pending

    def publish_budget(self, budget) -> None:
        self.pending.publish_capacity(budget.capacity_bytes)


def probe(at: int, limit: int | None) -> RuntimeResourceProbeSnapshot:
    capabilities: set[ResourceCapability] = {"process_cpu_time"}
    if limit is not None:
        capabilities.add("enforceable_memory_limit")
    return RuntimeResourceProbeSnapshot(
        at,
        "portable",
        frozenset(capabilities),
        None,
        limit,
        None,
        None,
        100,
        (),
        None,
        None,
    )


def test_publication_recomputes_budget_and_hands_same_snapshot_to_projection():
    owner = RuntimeResourceHealthOwner()
    pending = BoundedPendingFacts(capacity_bytes=FLOOR, reserved_bytes=0)
    projected = []
    publisher = RuntimeResourceHealthPublisher(owner, _BudgetPort(pending), projected.append)

    owner.accept_probe(probe(1, 2 * 1024 * 1024 * 1024))
    first = publisher.publish(2)
    assert pending.capacity_bytes == (2 * 1024 * 1024 * 1024) // 20
    assert projected == [first]

    owner.accept_probe(probe(3, None))
    second = publisher.publish(4)
    assert pending.capacity_bytes == FLOOR
    assert projected == [first, second]
    assert second.probe is not first.probe


def test_failed_probe_retains_last_limit_and_projects_staleness():
    owner = RuntimeResourceHealthOwner()
    pending = BoundedPendingFacts(capacity_bytes=FLOOR, reserved_bytes=0)
    projected = []
    publisher = RuntimeResourceHealthPublisher(owner, _BudgetPort(pending), projected.append)
    owner.accept_probe(probe(1, 2 * 1024 * 1024 * 1024))
    publisher.publish(2)
    owner.probe_failed("OSError")
    stale = publisher.publish(3)
    assert stale.probe_stale
    assert stale.last_probe_failure == "OSError"
    assert pending.capacity_bytes == (2 * 1024 * 1024 * 1024) // 20
    assert projected[-1] is stale


def test_capacity_shrink_does_not_erase_reserved_metadata():
    owner = RuntimeResourceHealthOwner()
    pending = BoundedPendingFacts(capacity_bytes=FLOOR * 4, reserved_bytes=FLOOR * 2)
    publisher = RuntimeResourceHealthPublisher(owner, _BudgetPort(pending), lambda _: None)
    owner.accept_probe(probe(1, None))
    publisher.publish(2)
    assert pending.capacity_bytes == FLOOR
    assert pending.reserved_bytes == FLOOR * 2


@settings(max_examples=25)
@given(st.integers(min_value=1, max_value=8 * 1024 * 1024 * 1024))
def test_published_budget_never_below_floor_and_tracks_known_limit(limit):
    owner = RuntimeResourceHealthOwner()
    pending = BoundedPendingFacts(capacity_bytes=FLOOR, reserved_bytes=0)
    publisher = RuntimeResourceHealthPublisher(owner, _BudgetPort(pending), lambda _: None)
    owner.accept_probe(probe(1, limit))
    publisher.publish(2)
    assert pending.capacity_bytes >= FLOOR
    assert pending.capacity_bytes <= max(FLOOR, limit)
