"""Discard historical seed references superseded outside supported windows."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.instants import EvidenceInstant, parse_instant, validate_instant
from ..contracts.location import location_key_json
from ..runtime.queue_loss import GlobalQueueLoss, LossStreamBinding, validate_loss_stream_bindings
from ..runtime.state_acceptance import AppendOrder
from .read_global_queue_coverage import _seed_instant
from .retention_time_floors import effective_retention_floor
from .sqlite_retention_time_floors import RetentionTypeWindow


@dataclass(frozen=True, slots=True)
class PruneHistoricalBaselineSeeds:
    """Retain the newest seed and every older seed a supported read may need."""

    now: EvidenceInstant
    state_streams: tuple[LossStreamBinding, ...]
    types: tuple[RetentionTypeWindow, ...]

    def __post_init__(self) -> None:
        parse_instant(self.now)
        validate_loss_stream_bindings(self.state_streams)
        if any(item.kind != "state" for item in self.state_streams):
            raise ValueError("Historical seed pruning requires state streams")
        if type(self.types) is not tuple:
            raise TypeError("Historical seed pruning requires immutable retention windows")
        names: set[str] = set()
        for item in self.types:
            if type(item) is not RetentionTypeWindow:
                raise TypeError("Historical seed pruning requires concrete retention windows")
            RetentionTypeWindow.__post_init__(item)
            if item.fact_type in names:
                raise ValueError("Historical seed pruning has duplicate type windows")
            names.add(item.fact_type)
        if names != {item.fact_type for item in self.state_streams}:
            raise ValueError("Historical seed pruning lacks exact state retention windows")

    def __call__(self, connection: Connection) -> int:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("Historical seed pruning requires an explicit transaction")
        windows = {item.fact_type: item.requirements for item in self.types}
        victims = []
        for binding in {item.stream_ref: item for item in self.state_streams}.values():
            key = (binding.fact_type, location_key_json(binding.where))
            cursor = connection.execute(
                """SELECT kind, stream_ref FROM loss_stream_bindings_v1
                   WHERE fact_type = ? AND where_key = ?""",
                key,
            )
            try:
                if cursor.fetchone() != ("state", binding.stream_ref):
                    raise ValueError("Historical seed pruning needs durable state binding")
            finally:
                cursor.close()
            floor = effective_retention_floor(self.now, windows[binding.fact_type], None)
            cursor = connection.execute(
                """SELECT h.epoch_id, h.invalidation_cycle_id, h.invalidation_ordinal,
                          h.seed_run_id, h.seed_cycle_id, h.seed_ordinal,
                          e.first_lost_at, e.last_lost_at, e.invalidated_at,
                          e.invalidation_cycle_id, e.invalidation_ordinal
                   FROM state_baseline_seed_history_v1 AS h
                   LEFT JOIN global_queue_loss_epochs_v1 AS e ON e.epoch_id = h.epoch_id
                   WHERE h.fact_type = ? AND h.where_key = ?
                   ORDER BY h.invalidation_cycle_id, h.invalidation_ordinal""",
                key,
            )
            try:
                history = tuple(cursor)
            finally:
                cursor.close()
            seeds = []
            for row in history:
                (
                    epoch_id,
                    invalidation_cycle,
                    invalidation_ordinal,
                    seed_run,
                    seed_cycle,
                    seed_ordinal,
                    first,
                    last,
                    invalidated,
                    epoch_cycle,
                    epoch_ordinal,
                ) = row
                if type(epoch_id) is not str or not epoch_id:
                    raise ValueError("Historical seed has invalid epoch identity")
                if (
                    type(epoch_cycle) is not int
                    or type(epoch_ordinal) is not int
                    or type(invalidation_cycle) is not int
                    or type(invalidation_ordinal) is not int
                ):
                    raise ValueError("Historical seed has orphan or invalid epoch order")
                epoch = GlobalQueueLoss(
                    validate_instant(first),
                    validate_instant(last),
                    validate_instant(invalidated),
                    AppendOrder(epoch_cycle, epoch_ordinal),
                )
                seed_when = _seed_instant(
                    connection,
                    epoch,
                    binding,
                    (
                        invalidation_cycle,
                        invalidation_ordinal,
                        seed_run,
                        seed_cycle,
                        seed_ordinal,
                    ),
                )
                seeds.append((epoch_id, seed_when))
            for (epoch_id, _old_when), (_next_epoch, next_when) in zip(seeds, seeds[1:]):
                if next_when <= floor:
                    victims.append((epoch_id, *key))
        if victims:
            connection.executemany(
                """DELETE FROM state_baseline_seed_history_v1
                   WHERE epoch_id = ? AND fact_type = ? AND where_key = ?""",
                victims,
            ).close()
        return len(victims)
