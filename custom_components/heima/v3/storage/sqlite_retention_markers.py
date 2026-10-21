"""Durable stream-scoped early-pruning high-water marks."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.location import location_key_json
from ..runtime.queue_loss import LossStreamBinding, validate_loss_stream_bindings


def prepare_retention_marker_schema(connection: Connection) -> None:
    """Stage after durable loss-stream bindings in the worker transaction."""
    if not connection.in_transaction:
        raise RuntimeError("Retention marker schema requires an explicit transaction")
    connection.execute(
        """CREATE TABLE IF NOT EXISTS stream_early_pruning_v1 (
            stream_ref TEXT PRIMARY KEY NOT NULL CHECK(stream_ref <> ''),
            last_early_pruning_at TEXT NOT NULL
        ) STRICT"""
    ).close()


@dataclass(frozen=True, slots=True)
class EarlyPruningMarker:
    stream_ref: str
    evicted_when: EvidenceInstant

    def __post_init__(self) -> None:
        if type(self.stream_ref) is not str or not self.stream_ref:
            raise ValueError("Early-pruning marker requires a stream reference")
        parse_instant(self.evicted_when)


@dataclass(frozen=True, slots=True)
class EarlyPruningWrite:
    """Record the evicted fact instant in the same transaction as deletion.

    This primitive cannot itself authorize a deletion. The maintenance owner
    supplies the exact evicted row and composes this operation with its DELETE.
    Replays and older evictions never move the marker backwards.
    """

    markers: tuple[EarlyPruningMarker, ...]

    def __post_init__(self) -> None:
        if type(self.markers) is not tuple:
            raise TypeError("Early-pruning write requires immutable markers")
        for marker in self.markers:
            if type(marker) is not EarlyPruningMarker:
                raise TypeError("Early-pruning write requires concrete markers")
            EarlyPruningMarker.__post_init__(marker)

    def __call__(self, connection: Connection) -> None:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("Early-pruning write requires an explicit transaction")
        for marker in self.markers:
            cursor = connection.execute(
                "SELECT 1 FROM loss_stream_bindings_v1 WHERE stream_ref = ?",
                (marker.stream_ref,),
            )
            try:
                bound = cursor.fetchone() is not None
            finally:
                cursor.close()
            if not bound:
                raise ValueError("Early-pruning marker has no durable stream binding")
            connection.execute(
                """INSERT INTO stream_early_pruning_v1
                   (stream_ref, last_early_pruning_at) VALUES (?, ?)
                   ON CONFLICT(stream_ref) DO UPDATE SET
                     last_early_pruning_at = max(
                       stream_early_pruning_v1.last_early_pruning_at,
                       excluded.last_early_pruning_at
                     )""",
                (marker.stream_ref, marker.evicted_when),
            ).close()


@dataclass(frozen=True, slots=True)
class EarlyPruningEvidence:
    markers: tuple[tuple[str, EvidenceInstant | None], ...]
    metadata_trustworthy: bool


@dataclass(frozen=True, slots=True)
class ReadEarlyPruningMarkers:
    required_streams: tuple[LossStreamBinding, ...]
    metadata_floor_trustworthy: bool

    def __post_init__(self) -> None:
        validate_loss_stream_bindings(self.required_streams)
        if type(self.metadata_floor_trustworthy) is not bool:
            raise TypeError("Retention marker-floor trust must be boolean")

    def __call__(self, connection: Connection) -> EarlyPruningEvidence:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("Early-pruning read requires an explicit transaction")
        trustworthy = self.metadata_floor_trustworthy
        markers: list[tuple[str, EvidenceInstant | None]] = []
        for binding in {item.stream_ref: item for item in self.required_streams}.values():
            cursor = connection.execute(
                """SELECT kind, fact_type, where_key FROM loss_stream_bindings_v1
                   WHERE stream_ref = ?""",
                (binding.stream_ref,),
            )
            try:
                if cursor.fetchone() != (
                    binding.kind,
                    binding.fact_type,
                    location_key_json(binding.where),
                ):
                    trustworthy = False
            finally:
                cursor.close()
            cursor = connection.execute(
                """SELECT last_early_pruning_at FROM stream_early_pruning_v1
                   WHERE stream_ref = ?""",
                (binding.stream_ref,),
            )
            try:
                row = cursor.fetchone()
            finally:
                cursor.close()
            value = None if row is None else row[0]
            if value is not None:
                try:
                    parse_instant(value)
                except TypeError, ValueError:
                    trustworthy = False
                    value = None
            markers.append((binding.stream_ref, value))
        return EarlyPruningEvidence(tuple(markers), trustworthy)
