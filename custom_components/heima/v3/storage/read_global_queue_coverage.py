"""Read global overflow epochs and per-state recovery from durable metadata."""

import json
from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.history_intervals import HistoryInterval
from ..contracts.instants import EvidenceInstant, parse_instant, validate_instant
from ..contracts.location import Location, location_key_json
from ..contracts.observation import ObservationCoverage
from ..contracts.observation_gaps import ObservationGap, assess_observation_coverage
from ..runtime.queue_loss import GlobalQueueLoss, LossStreamBinding, validate_loss_stream_bindings
from ..runtime.state_acceptance import AppendOrder


def _seed_instant(
    connection: Connection,
    epoch: GlobalQueueLoss,
    binding: LossStreamBinding,
    row: tuple[object, ...],
) -> EvidenceInstant:
    invalidation = (epoch.invalidation_order.cycle_id, epoch.invalidation_order.ordinal)
    if len(row) != 5 or row[:2] != invalidation:
        raise ValueError("Historical seed has a different invalidation generation")
    run_id, cycle_id, ordinal = row[2:]
    if type(run_id) is not str or not run_id:
        raise ValueError("Historical seed has an invalid run")
    if type(cycle_id) is not int or type(ordinal) is not int:
        raise TypeError("Historical seed has an invalid append position")
    if (cycle_id, ordinal) <= invalidation:
        raise ValueError("Historical seed does not follow invalidation")
    cursor = connection.execute(
        """SELECT f.kind, f.fact_bytes, m.completed_at FROM cycle_facts_v1 AS f
           JOIN cycle_commit_markers_v1 AS m
             ON m.run_id = f.run_id AND m.cycle_id = f.cycle_id
           WHERE f.run_id = ? AND f.cycle_id = ? AND f.ordinal = ?""",
        (run_id, cycle_id, ordinal),
    )
    try:
        fact_row = cursor.fetchone()
    finally:
        cursor.close()
    if fact_row is None:
        # A seed was verified when its ledger row was written. The fact may
        # later be deleted by retention; require a durable deletion boundary
        # from that path before using the ledger as the remaining proof.
        cursor = connection.execute(
            """SELECT completed_at FROM cycle_commit_markers_v1
               WHERE run_id = ? AND cycle_id = ?""",
            (run_id, cycle_id),
        )
        try:
            cycle = cursor.fetchone()
        finally:
            cursor.close()
        if cycle is None:
            raise ValueError("Historical seed lacks its committed cycle")
        when = validate_instant(cycle[0])
        if when < epoch.invalidated_at:
            raise ValueError("Historical seed instant predates invalidation")
        cursor = connection.execute(
            "SELECT last_cutoff FROM fact_type_time_pruning_v1 WHERE fact_type = ?",
            (binding.fact_type,),
        )
        try:
            cutoff_row = cursor.fetchone()
        finally:
            cursor.close()
        cursor = connection.execute(
            """SELECT last_early_pruning_at FROM stream_early_pruning_v1
               WHERE stream_ref = ?""",
            (binding.stream_ref,),
        )
        try:
            marker_row = cursor.fetchone()
        finally:
            cursor.close()
        cutoff = None if cutoff_row is None else validate_instant(cutoff_row[0])
        marker = None if marker_row is None else validate_instant(marker_row[0])
        if not ((cutoff is not None and cutoff > when) or (marker is not None and marker >= when)):
            raise ValueError("Historical seed lacks a durable pruning boundary")
        return when
    if fact_row[0] != "state" or type(fact_row[1]) is not bytes:
        raise ValueError("Historical seed lacks its committed state fact")
    encoded = fact_row[1]
    projection = json.loads(encoded)
    if type(projection) is not dict or canonical_json_bytes(projection) != encoded:
        raise ValueError("Historical seed fact is not canonical")
    fact = projection.get("fact")
    order = projection.get("order")
    if type(fact) is not dict or type(order) is not dict:
        raise ValueError("Historical seed fact has no canonical envelope")
    if order != {"cycle_id": cycle_id, "ordinal": ordinal}:
        raise ValueError("Historical seed fact has a different append order")
    where = fact.get("where")
    if type(where) is not dict or set(where) != {"scope", "room_id", "zone_id", "room_ids"}:
        raise ValueError("Historical seed fact has an invalid Location")
    room_ids = where["room_ids"]
    if room_ids is not None:
        if type(room_ids) is not list:
            raise TypeError("Historical seed room set has an invalid shape")
        room_ids = frozenset(room_ids)
    location = Location(where["scope"], where["room_id"], where["zone_id"], room_ids)
    if fact.get("fact_type") != binding.fact_type or location_key_json(
        location
    ) != location_key_json(binding.where):
        raise ValueError("Historical seed fact belongs to another state stream")
    when = validate_instant(fact.get("when"))
    if when != validate_instant(fact_row[2]):
        raise ValueError("Historical seed instant differs from its committed cycle")
    if when < epoch.invalidated_at:
        raise ValueError("Historical seed fact predates invalidation")
    return when


def _next_seed_instant(
    connection: Connection,
    epoch_rows: tuple[tuple[object, ...], ...],
    binding: LossStreamBinding,
    where_key: str,
) -> EvidenceInstant | None:
    """A later invalidation's acknowledged seed also ends an older unseeded gap."""
    for row in epoch_rows:
        epoch_id, first, last, invalidated, cycle_id, ordinal, _open_slot = row
        if type(epoch_id) is not str or not epoch_id:
            raise ValueError("Historical seed epoch has an invalid identity")
        if type(cycle_id) is not int or type(ordinal) is not int:
            raise TypeError("Historical seed epoch has an invalid append position")
        epoch = GlobalQueueLoss(
            validate_instant(first),
            validate_instant(last),
            validate_instant(invalidated),
            AppendOrder(cycle_id, ordinal),
        )
        cursor = connection.execute(
            """SELECT invalidation_cycle_id, invalidation_ordinal,
                      seed_run_id, seed_cycle_id, seed_ordinal
               FROM state_baseline_seed_history_v1
               WHERE epoch_id = ? AND fact_type = ? AND where_key = ?""",
            (epoch_id, binding.fact_type, where_key),
        )
        try:
            seed_row = cursor.fetchone()
        finally:
            cursor.close()
        if seed_row is not None:
            return _seed_instant(connection, epoch, binding, seed_row)
    return None


@dataclass(frozen=True, slots=True)
class ReadGlobalQueueCoverage:
    """Project global gaps and required-state seed limits for one request.

    This is partial coverage. The caller supplies staged required streams and
    confirms no pending global opening/closure boundary is unacknowledged.
    Process, clock, ordinary stream loss, source availability and retention
    remain separate inputs to the full historical reader.
    """

    request: HistoryInterval
    required_streams: tuple[LossStreamBinding, ...]
    pending_boundaries_acknowledged: bool

    def __post_init__(self) -> None:
        if not isinstance(self.request, HistoryInterval):
            raise TypeError("Global coverage requires a bounded request")
        HistoryInterval.__post_init__(self.request)
        validate_loss_stream_bindings(self.required_streams)
        if type(self.pending_boundaries_acknowledged) is not bool:
            raise TypeError("Global boundary acknowledgement requires a boolean")

    def __call__(self, connection: Connection) -> ObservationCoverage:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("Global coverage requires an explicit transaction")
        trustworthy = self.pending_boundaries_acknowledged
        gaps: list[ObservationGap] = []
        required_states = {
            (binding.fact_type, location_key_json(binding.where)): binding
            for binding in self.required_streams
            if binding.kind == "state"
        }
        cursor = connection.execute(
            """SELECT epoch_id, first_lost_at, last_lost_at, invalidated_at,
                      invalidation_cycle_id, invalidation_ordinal, open_slot
               FROM global_queue_loss_epochs_v1
               ORDER BY invalidation_cycle_id, invalidation_ordinal"""
        )
        try:
            epochs = tuple(cursor)
        finally:
            cursor.close()
        for index, (
            epoch_id,
            first,
            last,
            invalidated,
            cycle_id,
            ordinal,
            open_slot,
        ) in enumerate(epochs):
            try:
                if type(epoch_id) is not str or not epoch_id:
                    raise ValueError("Global epoch has an invalid identity")
                epoch = GlobalQueueLoss(first, last, invalidated, AppendOrder(cycle_id, ordinal))
                closure = self._closure(connection, epoch_id, epoch, open_slot)
            except TypeError, ValueError:
                trustworthy = False
                continue
            if first > self.request.end:
                continue
            if closure is None:
                gaps.append(
                    ObservationGap(
                        HistoryInterval(first, self.request.end, True, self.request.include_end),
                        "queue_overflow",
                    )
                )
                continue
            gaps.append(
                ObservationGap(HistoryInterval(first, closure, True, False), "queue_overflow")
            )
            for (fact_type, where_key), binding in required_states.items():
                seed_when = None
                try:
                    seed_when = _next_seed_instant(connection, epochs[index:], binding, where_key)
                except TypeError, ValueError, KeyError, OverflowError:
                    trustworthy = False
                end = (
                    self.request.end
                    if seed_when is None or seed_when > self.request.end
                    else seed_when
                )
                if end > first:
                    gaps.append(
                        ObservationGap(
                            HistoryInterval(
                                first,
                                end,
                                True,
                                self.request.include_end if end == self.request.end else False,
                            ),
                            "queue_overflow",
                        )
                    )
        return assess_observation_coverage(
            self.request, tuple(gaps), metadata_trustworthy=trustworthy
        )

    @staticmethod
    def _closure(
        connection: Connection,
        epoch_id: str,
        epoch: GlobalQueueLoss,
        open_slot: object,
    ) -> EvidenceInstant | None:
        cursor = connection.execute(
            """SELECT intake_cycle_id, intake_at, intake_ordinal, completed_ordinal
               FROM global_queue_loss_closures_v1 WHERE epoch_id = ?""",
            (epoch_id,),
        )
        try:
            row = cursor.fetchone()
        finally:
            cursor.close()
        if open_slot == 1:
            if row is not None:
                raise ValueError("Open global epoch has a closure receipt")
            return None
        if open_slot is not None or row is None:
            raise ValueError("Closed global epoch lacks its receipt")
        intake_cycle, intake_at, intake_ordinal, completed_ordinal = row
        parse_instant(intake_at)
        if (
            type(intake_cycle) is not int
            or type(intake_ordinal) is not int
            or type(completed_ordinal) is not int
            or intake_cycle <= epoch.invalidation_order.cycle_id
            or intake_at <= epoch.last_lost_at
            or intake_at <= epoch.invalidated_at
            or completed_ordinal < intake_ordinal
        ):
            raise ValueError("Global closure is inconsistent with its epoch")
        return intake_at
