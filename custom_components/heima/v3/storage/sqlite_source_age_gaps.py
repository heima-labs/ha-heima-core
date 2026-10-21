"""Durable source-age gap boundaries and required-stream historical selection."""

from dataclasses import dataclass
from sqlite3 import Connection
from typing import Literal

from ..contracts.history_intervals import HistoryInterval
from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.location import location_key_json
from ..contracts.observation_gaps import ObservationGap
from ..runtime.queue_loss import LossStreamBinding, validate_loss_stream_bindings


def prepare_source_age_gap_schema(connection: Connection) -> None:
    """Compose after the durable loss-stream binding table at storage staging."""
    if not connection.in_transaction:
        raise RuntimeError("Source-age gap schema requires an explicit transaction")
    connection.execute(
        """CREATE TABLE IF NOT EXISTS source_age_gap_boundaries_v1 (
            stream_ref TEXT NOT NULL CHECK(stream_ref <> ''),
            gap_id TEXT NOT NULL CHECK(gap_id <> ''),
            boundary TEXT NOT NULL CHECK(boundary IN ('opening', 'closing')),
            when_utc TEXT NOT NULL,
            PRIMARY KEY (stream_ref, gap_id, boundary)
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE TABLE IF NOT EXISTS source_age_gap_pruning_floor_v1 (
            stream_ref TEXT PRIMARY KEY NOT NULL CHECK(stream_ref <> ''),
            pruned_through TEXT NOT NULL
        ) STRICT"""
    ).close()


@dataclass(frozen=True, slots=True)
class SourceAgeGapBoundary:
    stream_ref: str
    gap_id: str
    boundary: Literal["opening", "closing"]
    when: EvidenceInstant

    def __post_init__(self) -> None:
        if type(self.stream_ref) is not str or not self.stream_ref:
            raise ValueError("Source-age gap needs a nonempty stream reference")
        if type(self.gap_id) is not str or not self.gap_id:
            raise ValueError("Source-age gap needs a nonempty id")
        if self.boundary not in ("opening", "closing"):
            raise ValueError("Source-age gap has an unknown boundary")
        parse_instant(self.when)


@dataclass(frozen=True, slots=True)
class SourceAgeGapBoundaryWrite:
    """Idempotent composed boundary write; receipt is publishable after COMMIT."""

    boundary: SourceAgeGapBoundary

    def __post_init__(self) -> None:
        if type(self.boundary) is not SourceAgeGapBoundary:
            raise TypeError("Source-age writer requires a concrete boundary")
        SourceAgeGapBoundary.__post_init__(self.boundary)

    def __call__(self, connection: Connection) -> SourceAgeGapBoundary:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("Source-age gap write requires an explicit transaction")
        candidate = self.boundary
        cursor = connection.execute(
            "SELECT kind FROM loss_stream_bindings_v1 WHERE stream_ref = ?",
            (candidate.stream_ref,),
        )
        try:
            bound = cursor.fetchone()
        finally:
            cursor.close()
        if bound != ("state",):
            raise ValueError("Source-age gap requires a durable state-stream binding")
        expected = (candidate.stream_ref, candidate.gap_id, candidate.boundary, candidate.when)
        connection.execute(
            """INSERT INTO source_age_gap_boundaries_v1
               (stream_ref, gap_id, boundary, when_utc) VALUES (?, ?, ?, ?)
               ON CONFLICT(stream_ref, gap_id, boundary) DO NOTHING""",
            expected,
        ).close()
        cursor = connection.execute(
            """SELECT stream_ref, gap_id, boundary, when_utc
               FROM source_age_gap_boundaries_v1
               WHERE stream_ref = ? AND gap_id = ? AND boundary = ?""",
            expected[:3],
        )
        try:
            stored = cursor.fetchone()
        finally:
            cursor.close()
        if stored != expected:
            raise ValueError("Source-age gap identity has conflicting boundary data")
        return candidate


@dataclass(frozen=True, slots=True)
class SourceAgeGapEvidence:
    gaps: tuple[ObservationGap, ...]
    metadata_trustworthy: bool


@dataclass(frozen=True, slots=True)
class ReadSourceAgeGaps:
    """Read only required state streams; caller supplies pending-write proof."""

    request: HistoryInterval
    required_streams: tuple[LossStreamBinding, ...]
    pending_boundaries_acknowledged: bool

    def __post_init__(self) -> None:
        if not isinstance(self.request, HistoryInterval):
            raise TypeError("Source-age read requires a bounded request")
        HistoryInterval.__post_init__(self.request)
        validate_loss_stream_bindings(self.required_streams)
        if type(self.pending_boundaries_acknowledged) is not bool:
            raise TypeError("Pending source-age acknowledgement requires a boolean")

    def __call__(self, connection: Connection) -> SourceAgeGapEvidence:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("Source-age read requires an explicit transaction")
        trustworthy = self.pending_boundaries_acknowledged
        gaps: list[ObservationGap] = []
        for binding in {item.stream_ref: item for item in self.required_streams}.values():
            if binding.kind != "state":
                continue
            cursor = connection.execute(
                """SELECT kind, fact_type, where_key FROM loss_stream_bindings_v1
                   WHERE stream_ref = ?""",
                (binding.stream_ref,),
            )
            try:
                if cursor.fetchone() != (
                    "state",
                    binding.fact_type,
                    location_key_json(binding.where),
                ):
                    trustworthy = False
            finally:
                cursor.close()
            cursor = connection.execute(
                "SELECT pruned_through FROM source_age_gap_pruning_floor_v1 WHERE stream_ref = ?",
                (binding.stream_ref,),
            )
            try:
                floor_row = cursor.fetchone()
            finally:
                cursor.close()
            if floor_row is not None:
                try:
                    floor = parse_instant(floor_row[0])
                    if parse_instant(self.request.start) < floor:
                        trustworthy = False
                except TypeError, ValueError:
                    trustworthy = False
            cursor = connection.execute(
                """SELECT gap_id, boundary, when_utc FROM source_age_gap_boundaries_v1
                   WHERE stream_ref = ? ORDER BY gap_id, boundary""",
                (binding.stream_ref,),
            )
            try:
                rows = tuple(cursor)
            finally:
                cursor.close()
            by_id: dict[str, dict[str, EvidenceInstant]] = {}
            for gap_id, boundary, when in rows:
                try:
                    validated = SourceAgeGapBoundary(binding.stream_ref, gap_id, boundary, when)
                    entries = by_id.setdefault(gap_id, {})
                    if boundary in entries:
                        raise ValueError("Repeated source-age boundary")
                    entries[boundary] = validated.when
                except TypeError, ValueError:
                    trustworthy = False
            for entries in by_id.values():
                opening = entries.get("opening")
                closing = entries.get("closing")
                if opening is None or (closing is not None and closing < opening):
                    trustworthy = False
                    continue
                if opening > self.request.end:
                    continue
                end = self.request.end if closing is None else closing
                gaps.append(
                    ObservationGap(
                        HistoryInterval(
                            opening,
                            end,
                            True,
                            self.request.include_end if closing is None else False,
                        ),
                        "required_stream_unavailable",
                    )
                )
        return SourceAgeGapEvidence(tuple(gaps), trustworthy)
