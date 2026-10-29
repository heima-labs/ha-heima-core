"""One-cycle intake over a pinned active Layer-2 read inventory."""

from collections.abc import Callable

from ..contracts.cycle_barrier import CycleInputBarrier
from .intake_evidence import CompleteIntakeEvidence, HAIntakeCollector
from .read_binding_inventory import StagedReadBindingInventory, StagedSensorRead


def collect_active_intake(
    *,
    cycle_id: int,
    capture_barrier: Callable[[], CycleInputBarrier],
    current_inventory: Callable[[], StagedReadBindingInventory],
    read_sensor: Callable[[StagedSensorRead], bool],
    source_health: Callable[[], bool],
    other_binding_ids: tuple[str, ...] = (),
    other_results: tuple[tuple[str, bool], ...] = (),
) -> CompleteIntakeEvidence:
    """Collect exact membership while the composed owner holds one cycle view.

    The supplied ports must be owned by the active generation and fresh HA
    adapter. It captures the input barrier only after every read and the
    source-health recheck. This detects a visible pointer swap but cannot
    prove a caller's claim of activation, HA freshness, or an atomic lease.
    """
    if not callable(capture_barrier):
        raise TypeError("Active intake requires a barrier capture port")
    if not callable(current_inventory):
        raise TypeError("Active intake requires an inventory port")
    if not callable(read_sensor):
        raise TypeError("Active intake requires a read port")
    if not callable(source_health):
        raise TypeError("Active intake requires a health port")
    inventory = current_inventory()
    if type(inventory) is not StagedReadBindingInventory:
        raise TypeError("Active intake requires a staged binding inventory")
    inventory.__post_init__()
    healthy_before = source_health()
    if type(healthy_before) is not bool:
        raise TypeError("HA source health must be boolean")
    if not healthy_before:
        raise ValueError("HA source health is invalid before intake")
    collector = HAIntakeCollector(
        cycle_id=cycle_id,
        generation_id=inventory.generation_id,
        staged_binding_ids=inventory.binding_ids + other_binding_ids,
    )
    for sensor in inventory.sensors:
        available = read_sensor(sensor)
        collector.record(
            cycle_id=cycle_id, binding_id=sensor.sensor_id, available=available
        )
    for binding_id, available in other_results:
        collector.record(cycle_id=cycle_id, binding_id=binding_id, available=available)
    healthy_after = source_health()
    if type(healthy_after) is not bool:
        raise TypeError("HA source health must be boolean")
    if not healthy_after:
        raise ValueError("HA source health is invalid after intake")
    if current_inventory() is not inventory:
        raise RuntimeError("Active read inventory changed during intake")
    barrier = capture_barrier()
    if type(barrier) is not CycleInputBarrier:
        raise TypeError("Active intake capture needs a concrete cycle barrier")
    CycleInputBarrier.__post_init__(barrier)
    if current_inventory() is not inventory:
        raise RuntimeError("Active read inventory changed during barrier capture")
    return collector.seal(barrier, source_health_valid=True)
