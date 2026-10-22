"""Single-use clean-cycle marker, separate from historical observation stops."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.payloads import freeze_persisted_projection


def _transaction(connection: Connection) -> None:
    if not connection.in_transaction:
        raise RuntimeError("Clean shutdown SQL requires an explicit transaction")


def prepare_clean_shutdown_schema(connection: Connection) -> None:
    _transaction(connection)
    connection.execute(
        """CREATE TABLE IF NOT EXISTS clean_shutdown_markers_v1 (
            slot INTEGER PRIMARY KEY CHECK(slot = 1),
            run_id TEXT NOT NULL CHECK(run_id <> ''),
            cycle_id INTEGER NOT NULL CHECK(cycle_id >= 1),
            completed_at TEXT NOT NULL,
            generation_id TEXT NOT NULL CHECK(generation_id <> '')
        ) STRICT"""
    ).close()


@dataclass(frozen=True, slots=True)
class CleanCycleMarker:
    run_id: str
    cycle_id: int
    completed_at: EvidenceInstant
    generation_id: str

    def __post_init__(self) -> None:
        if type(self.run_id) is not str or not self.run_id:
            raise ValueError("Clean marker requires a run ID")
        if type(self.cycle_id) is not int or self.cycle_id < 1:
            raise ValueError("Clean marker requires a completed cycle ID")
        parse_instant(self.completed_at)
        if type(self.generation_id) is not str or not self.generation_id:
            raise ValueError("Clean marker requires a generation ID")
        freeze_persisted_projection(
            {
                "run_id": self.run_id,
                "cycle_id": self.cycle_id,
                "completed_at": self.completed_at,
                "generation_id": self.generation_id,
            }
        )


@dataclass(frozen=True, slots=True)
class CleanMarkerWriteResult:
    marker: CleanCycleMarker
    recorded: bool


@dataclass(frozen=True, slots=True)
class RecordCleanCycleMarker:
    """Final write after a proved stop and last successful durable cycle.

    The lifecycle owner must pass only its last matched committed batch and
    active generation. SQL independently checks the stop and last cycle row.
    """

    marker: CleanCycleMarker
    stopped_at: EvidenceInstant

    def __post_init__(self) -> None:
        if type(self.marker) is not CleanCycleMarker:
            raise TypeError("Clean marker write requires a concrete marker")
        CleanCycleMarker.__post_init__(self.marker)
        parse_instant(self.stopped_at)
        if self.marker.completed_at > self.stopped_at:
            raise ValueError("Clean cycle completed after observation stop")

    def __call__(self, connection: Connection) -> CleanMarkerWriteResult:
        self.__post_init__()
        _transaction(connection)
        marker = self.marker
        stop = connection.execute(
            "SELECT run_id, stopped_at FROM orderly_observation_stops_v1 WHERE slot = 1"
        ).fetchone()
        if stop != (marker.run_id, self.stopped_at):
            raise ValueError("Clean marker requires its durable orderly stop")
        latest = connection.execute(
            """SELECT cycle_id, completed_at FROM cycle_commit_markers_v1
               WHERE run_id = ? ORDER BY cycle_id DESC LIMIT 1""",
            (marker.run_id,),
        ).fetchone()
        if latest != (marker.cycle_id, marker.completed_at):
            raise ValueError("Clean marker requires the last durable cycle")
        stored = connection.execute(
            """SELECT run_id, cycle_id, completed_at, generation_id
               FROM clean_shutdown_markers_v1 WHERE slot = 1"""
        ).fetchone()
        identity = (
            marker.run_id,
            marker.cycle_id,
            marker.completed_at,
            marker.generation_id,
        )
        if stored is not None:
            if stored != identity:
                raise ValueError("Clean marker conflicts with an existing final cycle")
            return CleanMarkerWriteResult(marker, False)
        connection.execute(
            "INSERT INTO clean_shutdown_markers_v1 VALUES (1, ?, ?, ?, ?)", identity
        ).close()
        return CleanMarkerWriteResult(marker, True)


def consume_clean_cycle_marker(connection: Connection) -> CleanCycleMarker | None:
    """Remove the marker in the startup-opening transaction before exposure.

    A malformed or mismatched marker is spent and provides no hydration token.
    The separate orderly observation stop still decides the process gap start.
    """
    _transaction(connection)
    row = connection.execute(
        """SELECT run_id, cycle_id, completed_at, generation_id
           FROM clean_shutdown_markers_v1 WHERE slot = 1"""
    ).fetchone()
    if row is None:
        return None
    connection.execute("DELETE FROM clean_shutdown_markers_v1 WHERE slot = 1").close()
    try:
        marker = CleanCycleMarker(*row)
    except TypeError, ValueError:
        return None
    stop = connection.execute(
        "SELECT run_id, stopped_at FROM orderly_observation_stops_v1 WHERE slot = 1"
    ).fetchone()
    if stop is None or stop[0] != marker.run_id:
        return None
    try:
        parse_instant(stop[1])
    except TypeError, ValueError:
        return None
    if stop[1] < marker.completed_at:
        return None
    latest = connection.execute(
        """SELECT cycle_id, completed_at FROM cycle_commit_markers_v1
           WHERE run_id = ? ORDER BY cycle_id DESC LIMIT 1""",
        (marker.run_id,),
    ).fetchone()
    return marker if latest == (marker.cycle_id, marker.completed_at) else None
