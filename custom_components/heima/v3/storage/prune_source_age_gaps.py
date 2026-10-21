"""Prune closed source-age gaps outside every staged supported history window."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.location import location_key_json
from ..runtime.queue_loss import LossStreamBinding, validate_loss_stream_bindings
from .retention_time_floors import effective_retention_floor
from .sqlite_retention_time_floors import RetentionTypeWindow


@dataclass(frozen=True, slots=True)
class PruneSourceAgeGaps:
    now: EvidenceInstant
    state_streams: tuple[LossStreamBinding, ...]
    types: tuple[RetentionTypeWindow, ...]
    pending_boundaries_acknowledged: bool

    def __post_init__(self) -> None:
        parse_instant(self.now)
        validate_loss_stream_bindings(self.state_streams)
        if any(item.kind != "state" for item in self.state_streams):
            raise ValueError("Source-age pruning requires state streams")
        if type(self.types) is not tuple:
            raise TypeError("Source-age pruning requires immutable retention windows")
        names: set[str] = set()
        for item in self.types:
            if type(item) is not RetentionTypeWindow:
                raise TypeError("Source-age pruning requires concrete retention windows")
            RetentionTypeWindow.__post_init__(item)
            if item.fact_type in names:
                raise ValueError("Source-age pruning has duplicate type windows")
            names.add(item.fact_type)
        if names != {item.fact_type for item in self.state_streams}:
            raise ValueError("Source-age pruning lacks exact state retention windows")
        if type(self.pending_boundaries_acknowledged) is not bool:
            raise TypeError("Source-age pruning requires boolean acknowledgement proof")

    def __call__(self, connection: Connection) -> int:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("Source-age pruning requires an explicit transaction")
        if not self.pending_boundaries_acknowledged:
            raise ValueError("Cannot prune source-age gaps with pending boundaries")
        windows = {item.fact_type: item.requirements for item in self.types}
        deleted = 0
        for binding in {item.stream_ref: item for item in self.state_streams}.values():
            cursor = connection.execute(
                """SELECT kind, fact_type, where_key FROM loss_stream_bindings_v1
                   WHERE stream_ref = ?""",
                (binding.stream_ref,),
            )
            try:
                durable = cursor.fetchone()
            finally:
                cursor.close()
            if durable != ("state", binding.fact_type, location_key_json(binding.where)):
                raise ValueError("Source-age pruning needs its durable state binding")
            floor = effective_retention_floor(self.now, windows[binding.fact_type], None)
            cursor = connection.execute(
                """SELECT gap_id, boundary, when_utc FROM source_age_gap_boundaries_v1
                   WHERE stream_ref = ? ORDER BY gap_id, boundary""",
                (binding.stream_ref,),
            )
            try:
                rows = tuple(cursor)
            finally:
                cursor.close()
            gaps: dict[str, dict[str, EvidenceInstant]] = {}
            for gap_id, boundary, when in rows:
                if (
                    type(gap_id) is not str
                    or not gap_id
                    or boundary
                    not in (
                        "opening",
                        "closing",
                    )
                ):
                    raise ValueError("Source-age pruning found invalid gap identity")
                parse_instant(when)
                edges = gaps.setdefault(gap_id, {})
                if boundary in edges:
                    raise ValueError("Source-age pruning found duplicate boundary")
                edges[boundary] = when
            victims = []
            for gap_id, edges in gaps.items():
                opening = edges.get("opening")
                closing = edges.get("closing")
                if opening is None or (closing is not None and closing < opening):
                    raise ValueError("Source-age pruning found inconsistent gap boundaries")
                if closing is not None and closing <= floor:
                    victims.append((binding.stream_ref, gap_id))
            if not victims:
                continue
            connection.executemany(
                "DELETE FROM source_age_gap_boundaries_v1 WHERE stream_ref = ? AND gap_id = ?",
                victims,
            ).close()
            connection.execute(
                """INSERT INTO source_age_gap_pruning_floor_v1 (stream_ref, pruned_through)
                   VALUES (?, ?) ON CONFLICT(stream_ref) DO UPDATE SET
                   pruned_through = max(source_age_gap_pruning_floor_v1.pruned_through,
                                        excluded.pruned_through)""",
                (binding.stream_ref, floor),
            ).close()
            deleted += len(victims)
        return deleted
