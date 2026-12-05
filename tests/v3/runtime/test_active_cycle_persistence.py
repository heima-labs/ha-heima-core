"""Progressive baseline admission without Home Assistant or SQLite."""

from types import SimpleNamespace

import pytest

from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime import active_cycle_execution
from custom_components.heima.v3.runtime.active_cycle_execution import ActiveCycleExecutionOwner
from custom_components.heima.v3.runtime.active_cycle_persistence import (
    ActiveCyclePersistenceOwner,
)
from custom_components.heima.v3.runtime.fact_retry_queue import FactRetryQueue
from custom_components.heima.v3.runtime.queue_loss import (
    GLOBAL_LOSS_RESERVE_BYTES,
    GlobalQueueLoss,
)
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder


@pytest.mark.asyncio
async def test_new_cycle_excludes_seed_pending_in_backlog(monkeypatch):
    pending = state_identity_key("occupancy", Location("room", room_id="a"))
    available = state_identity_key("occupancy", Location("room", room_id="b"))
    kwargs = {}
    batch = object()

    def make_batch(*_args, **values):
        kwargs.update(values)
        return batch

    monkeypatch.setattr(active_cycle_execution, "ActiveCycleQueueOwner", make_batch)
    owner = SimpleNamespace(
        _routine_plans=(),
        _next_baseline_target=lambda: None,
        _runner=SimpleNamespace(
            begin=lambda _origin: SimpleNamespace(state=SimpleNamespace(cycle_id=3))
        ),
        _queue=object(),
        _accounting=object(),
        _writer_host=object(),
        _bindings=(),
        _run_id="run",
        _epoch_id="epoch",
        _baseline_epoch_id="baseline",
        _baseline_loss=None,
        _baseline_keys=(pending, available),
        _seeded_keys=set(),
        _pending_writes=[(SimpleNamespace(pending_seed_keys=frozenset((pending,))), None, None)],
    )

    await ActiveCycleExecutionOwner._begin_cycle(owner, None)

    assert kwargs["pending_baseline_keys"] == frozenset((available,))
    assert owner._cycle_batch is batch


def test_progressive_baseline_skips_seeded_claims_and_stops_after_exact_membership():
    when = EvidenceInstant("2026-10-31T10:00:00.000000+00:00")
    loss = GlobalQueueLoss(when, when, when, AppendOrder(1, 1))
    owner = ActiveCyclePersistenceOwner()
    owner._queue = FactRetryQueue(
        (), capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES, acknowledged_global_loss=loss
    )
    owner._baseline_loss = loss
    owner._baseline_keys = tuple(
        state_identity_key("occupancy", Location("room", room_id=room)) for room in ("a", "b", "c")
    )
    owner._seeded_keys = {owner._baseline_keys[0]}
    owner._seed_cursor = 0
    owner._pending_writes = []

    assert owner._next_baseline_target() == owner._baseline_keys[1]
    owner._seeded_keys.add(owner._baseline_keys[1])
    assert owner._next_baseline_target() == owner._baseline_keys[2]
    owner._seeded_keys.add(owner._baseline_keys[2])
    assert owner._next_baseline_target() is None

    owner._seeded_keys = {owner._baseline_keys[0]}
    owner._pending_writes = [
        (SimpleNamespace(pending_seed_keys=frozenset((owner._baseline_keys[1],))), None, None)
    ]
    assert owner._next_baseline_target() == owner._baseline_keys[2]

    owner._baseline_loss = None
    owner._seeded_keys.clear()
    assert owner._next_baseline_target() is None
