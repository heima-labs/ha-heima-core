"""Indexed metadata deadlines and bounded writer retention steps."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.deadlines import Unrepresentable
from ..contracts.fact_state import FactIdentityKey
from ..contracts.instants import EvidenceInstant, validate_instant
from ..contracts.location import location_from_key_json, location_key_json
from ..contracts.timing import Window
from .history_record_selection import _where_projection
from .retention_due import evictable_instant
from .retention_time_floors import effective_retention_floor
from .sqlite_retention_time_floors import RetentionTypeWindow


def _transaction(connection: Connection) -> None:
    if not connection.in_transaction:
        raise RuntimeError("Metadata retention requires an explicit transaction")


def _windows(types: tuple[RetentionTypeWindow, ...]) -> dict[str, tuple[Window, ...]]:
    result = {}
    for item in types:
        RetentionTypeWindow.__post_init__(item)
        if item.fact_type in result:
            raise ValueError("Duplicate metadata retention type")
        result[item.fact_type] = item.requirements
    return result


def _instant(value: object) -> EvidenceInstant:
    if type(value) is not str:
        raise ValueError("Metadata has an invalid instant")
    return validate_instant(value)


def _seed_when(
    connection: Connection,
    row: tuple[object, ...],
    fact_type: str,
    where_key: str,
    invalidated: EvidenceInstant,
) -> EvidenceInstant:
    run_id, cycle_id, ordinal = row
    fact = connection.execute(
        """SELECT kind, json_extract(fact_bytes, '$.fact.when'),
                  json_extract(fact_bytes, '$.fact.fact_type'),
                  json_extract(fact_bytes, '$.fact.where') FROM cycle_facts_v1
           WHERE run_id = ? AND cycle_id = ? AND ordinal = ?""",
        row,
    ).fetchone()
    marker = connection.execute(
        "SELECT completed_at FROM cycle_commit_markers_v1 WHERE run_id = ? AND cycle_id = ?",
        (run_id, cycle_id),
    ).fetchone()
    if marker is None:
        raise ValueError("Historical seed lacks its committed cycle")
    completed = _instant(marker[0])
    if fact is None:
        if completed < invalidated:
            raise ValueError("Historical seed predates invalidation")
        return completed
    if (
        fact[0] != "state"
        or fact[2] != fact_type
        or fact[3] != _where_projection(location_from_key_json(where_key))
    ):
        raise ValueError("Historical seed references another state stream")
    when = _instant(fact[1])
    if when > completed or when < invalidated:
        raise ValueError("Historical seed instant is outside its generation")
    return when


@dataclass(frozen=True, slots=True)
class _Candidate:
    kind: str
    identity: tuple[object, ...]
    end: EvidenceInstant | None
    requirements: tuple[Window, ...]

    def due(self, now: EvidenceInstant) -> bool:
        return self.end is not None and self.end < effective_retention_floor(
            now, self.requirements, None
        )

    def instant(self) -> EvidenceInstant | None:
        if self.end is None:
            return None
        instant = evictable_instant(self.end, self.requirements)
        return None if isinstance(instant, Unrepresentable) else instant


def _boundary_candidates(
    connection: Connection,
    stream_ref: str | None,
    requirements: tuple[Window, ...],
) -> list[_Candidate]:
    if stream_ref is not None:
        rows = connection.execute(
            """SELECT gap_id, boundary, when_utc, NULL FROM source_age_gap_boundaries_v1
               WHERE stream_ref = ? ORDER BY gap_id, boundary""",
            (stream_ref,),
        ).fetchall()
        kind = "source_age"
    else:
        rows = connection.execute(
            "SELECT gap_id, boundary, when_utc, includes_boundary FROM clock_gap_boundaries_v1 ORDER BY gap_id, boundary"
        ).fetchall()
        kind = "clock"
    grouped: dict[str, dict[str, tuple[EvidenceInstant, int | None]]] = {}
    for gap_id, boundary, when, included in rows:
        edges = grouped.setdefault(gap_id, {})
        edges[boundary] = (_instant(when), included)
    result = []
    for gap_id, edges in grouped.items():
        opening, closing = edges.get("opening"), edges.get("closing")
        if opening is None or (closing is not None and closing[0] < opening[0]):
            raise ValueError("Metadata gap has inconsistent boundaries")
        if (
            kind == "clock"
            and closing is not None
            and closing[0] == opening[0]
            and not (opening[1] == 1 and closing[1] == 1)
        ):
            raise ValueError("Clock gap has empty boundaries")
        result.append(
            _Candidate(
                kind, (stream_ref, gap_id), None if closing is None else closing[0], requirements
            )
        )
    return result


def _stream_candidates(
    connection: Connection,
    stream_ref: str,
    kind: str,
    fact_type: str,
    where_key: str,
    requirements: tuple[Window, ...],
    epochs: list[tuple[object, ...]],
) -> list[_Candidate]:
    result = []
    marker = connection.execute(
        "SELECT last_early_pruning_at FROM stream_early_pruning_v1 WHERE stream_ref = ?",
        (stream_ref,),
    ).fetchone()
    if marker is not None:
        end: EvidenceInstant | None = _instant(marker[0])
        if kind == "state":
            where = _where_projection(location_from_key_json(where_key))
            before = connection.execute(
                """SELECT 1 FROM cycle_facts_v1 WHERE kind = 'state'
                   AND json_extract(fact_bytes, '$.fact.fact_type') = ?
                   AND json_extract(fact_bytes, '$.fact.where') = ?
                   AND json_extract(fact_bytes, '$.fact.when') <= ? LIMIT 1""",
                (fact_type, where, end),
            ).fetchone()
            if before is not None:
                after = connection.execute(
                    """SELECT MIN(json_extract(fact_bytes, '$.fact.when'))
                       FROM cycle_facts_v1 WHERE kind = 'state'
                       AND json_extract(fact_bytes, '$.fact.fact_type') = ?
                       AND json_extract(fact_bytes, '$.fact.where') = ?
                       AND json_extract(fact_bytes, '$.fact.when') > ?""",
                    (fact_type, where, end),
                ).fetchone()[0]
                end = None if after is None else _instant(after)
        result.append(_Candidate("marker", (stream_ref,), end, requirements))
    for first, last in connection.execute(
        "SELECT first_lost_at, last_lost_at FROM stream_queue_losses_v1 WHERE stream_ref = ?",
        (stream_ref,),
    ):
        opening, closing = _instant(first), _instant(last)
        if closing < opening:
            raise ValueError("Stream loss has inconsistent boundaries")
        result.append(_Candidate("stream_loss", (stream_ref, first, last), closing, requirements))
    if kind == "state":
        result.extend(_boundary_candidates(connection, stream_ref, requirements))
        history = connection.execute(
            """SELECT epoch_id, invalidation_cycle_id, invalidation_ordinal,
                      seed_run_id, seed_cycle_id, seed_ordinal
               FROM state_baseline_seed_history_v1 WHERE fact_type = ? AND where_key = ?
               ORDER BY invalidation_cycle_id, invalidation_ordinal""",
            (fact_type, where_key),
        ).fetchall()
        order = {row[0]: (row[4], row[5], _instant(row[3])) for row in epochs}
        seeds = []
        for epoch_id, cycle, ordinal, run, seed_cycle, seed_ordinal in history:
            if epoch_id not in order or (cycle, ordinal) != order[epoch_id][:2]:
                raise ValueError("Historical seed has an invalid epoch order")
            seeds.append(
                (
                    epoch_id,
                    _seed_when(
                        connection,
                        (run, seed_cycle, seed_ordinal),
                        fact_type,
                        where_key,
                        order[epoch_id][2],
                    ),
                )
            )
        for index, (epoch_id, _) in enumerate(seeds):
            next_when = seeds[index + 1][1] if index + 1 < len(seeds) else None
            result.append(
                _Candidate(
                    "seed_history",
                    (epoch_id, fact_type, where_key),
                    next_when,
                    requirements,
                )
            )
    return result


def _epochs(connection: Connection) -> list[tuple[object, ...]]:
    rows = connection.execute(
        """SELECT epoch_id, first_lost_at, last_lost_at, invalidated_at,
                  invalidation_cycle_id, invalidation_ordinal, open_slot
           FROM global_queue_loss_epochs_v1
           ORDER BY invalidation_cycle_id, invalidation_ordinal"""
    ).fetchall()
    for _epoch_id, first, last, invalidated, _cycle, _ordinal, _open_slot in rows:
        if _instant(last) < _instant(first) or _instant(invalidated) < _instant(first):
            raise ValueError("Global epoch has inconsistent boundaries")
    return rows


def _effective_epoch_end(
    older_end: EvidenceInstant | None,
    own_end: EvidenceInstant | None,
    *,
    has_older: bool,
) -> EvidenceInstant | None:
    if not has_older:
        return own_end
    if older_end is None or own_end is None:
        return None
    return max(older_end, own_end)


def _process_candidates(
    connection: Connection,
    baseline_keys: tuple[FactIdentityKey, ...],
    current_interruption_id: int | None,
    requirements: tuple[Window, ...],
    epochs: list[tuple[object, ...]],
) -> list[_Candidate]:
    result = _boundary_candidates(connection, None, requirements)
    for interruption_id, start, closed, open_slot in connection.execute(
        "SELECT interruption_id, start_at, closed_at, open_slot FROM process_interruptions_v1 ORDER BY interruption_id"
    ):
        if start is not None:
            _instant(start)
        if closed is not None:
            _instant(closed)
        end = (
            None
            if open_slot == 1 or interruption_id == current_interruption_id
            else _instant(closed)
        )
        result.append(_Candidate("interruption", (interruption_id,), end, requirements))
    keys = tuple((key.fact_type, location_key_json(key.where)) for key in baseline_keys)
    epoch_ends: list[EvidenceInstant | None] = []
    for index, (
        epoch_id,
        _first,
        _last,
        _invalidated,
        _cycle,
        _ordinal,
        open_slot,
    ) in enumerate(epochs):
        closure = connection.execute(
            "SELECT intake_cycle_id, intake_at FROM global_queue_loss_closures_v1 WHERE epoch_id = ?",
            (epoch_id,),
        ).fetchone()
        if open_slot == 1 and closure is not None:
            raise ValueError("Open global epoch has a closure")
        if closure is not None and (
            closure[0] <= _cycle
            or _instant(closure[1]) <= _instant(_invalidated)
            or _instant(closure[1]) <= _instant(_last)
        ):
            raise ValueError("Global closure is inconsistent with its epoch")
        end = None if closure is None else _instant(closure[1])
        if end is not None:
            for fact_type, where_key in keys:
                seed_end = None
                for later in epochs[index:]:
                    seed = connection.execute(
                        """SELECT seed_run_id, seed_cycle_id, seed_ordinal
                           FROM state_baseline_seed_history_v1
                           WHERE epoch_id = ? AND fact_type = ? AND where_key = ?""",
                        (later[0], fact_type, where_key),
                    ).fetchone()
                    if seed is not None:
                        seed_end = _seed_when(
                            connection, seed, fact_type, where_key, _instant(later[3])
                        )
                        break
                if seed_end is None:
                    end = None
                    break
                end = max(end, seed_end)
        # A newer epoch cannot be discarded before any older epoch: an older
        # closure may have a later intake instant after clock regression.
        end = _effective_epoch_end(
            epoch_ends[-1] if epoch_ends else None, end, has_older=bool(epoch_ends)
        )
        epoch_ends.append(end)
        result.append(_Candidate("epoch", (epoch_id,), end, requirements))
    return result


@dataclass(frozen=True, slots=True)
class ReadMetadataDiscardInstant:
    types: tuple[RetentionTypeWindow, ...]
    baseline_keys: tuple[FactIdentityKey, ...]
    current_interruption_id: int | None

    def __call__(self, connection: Connection) -> EvidenceInstant | None:
        _transaction(connection)
        windows = _windows(self.types)
        all_requirements = tuple(window for group in windows.values() for window in group)
        epochs = _epochs(connection)
        candidates = _process_candidates(
            connection,
            self.baseline_keys,
            self.current_interruption_id,
            all_requirements,
            epochs,
        )
        for stream_ref, kind, fact_type, where_key in connection.execute(
            "SELECT stream_ref, kind, fact_type, where_key FROM loss_stream_bindings_v1 ORDER BY stream_ref"
        ):
            if fact_type not in windows:
                continue
            if kind not in ("state", "event"):
                raise ValueError("Metadata stream has invalid kind")
            candidates.extend(
                _stream_candidates(
                    connection,
                    stream_ref,
                    kind,
                    fact_type,
                    where_key,
                    windows[fact_type],
                    epochs,
                )
            )
        instants = [
            instant for candidate in candidates if (instant := candidate.instant()) is not None
        ]
        return min(instants, default=None)


@dataclass(frozen=True, slots=True)
class MetadataStepResult:
    stream_ref: str | None
    deleted: int


@dataclass(frozen=True, slots=True)
class ProcessMetadataStepResult:
    deleted: int
    discarded_epoch_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class StreamMetadataStep:
    now: EvidenceInstant
    types: tuple[RetentionTypeWindow, ...]
    after_stream_ref: str | None = None

    def __call__(self, connection: Connection) -> MetadataStepResult:
        _transaction(connection)
        now = _instant(self.now)
        windows = _windows(self.types)
        epochs = _epochs(connection)
        rows = connection.execute(
            """SELECT stream_ref, kind, fact_type, where_key FROM loss_stream_bindings_v1
               WHERE (? IS NULL OR stream_ref > ?) ORDER BY stream_ref""",
            (self.after_stream_ref, self.after_stream_ref),
        ).fetchall()
        selected: tuple[str, str, list[_Candidate]] | None = None
        for stream_ref, kind, fact_type, where_key in rows:
            if fact_type not in windows:
                continue
            if kind not in ("state", "event"):
                raise ValueError("Metadata stream has invalid kind")
            candidates = _stream_candidates(
                connection,
                stream_ref,
                kind,
                fact_type,
                where_key,
                windows[fact_type],
                epochs,
            )
            victims = [candidate for candidate in candidates if candidate.due(now)]
            if victims and selected is None:
                selected = (stream_ref, fact_type, victims)
        if selected is None:
            return MetadataStepResult(None, 0)
        stream_ref, fact_type, victims = selected
        for candidate in victims:
            if candidate.kind == "marker":
                connection.execute(
                    "DELETE FROM stream_early_pruning_v1 WHERE stream_ref = ?",
                    candidate.identity,
                ).close()
            elif candidate.kind == "stream_loss":
                connection.execute(
                    "DELETE FROM stream_queue_losses_v1 WHERE stream_ref = ? AND first_lost_at = ? AND last_lost_at = ?",
                    candidate.identity,
                ).close()
            elif candidate.kind == "source_age":
                connection.execute(
                    "DELETE FROM source_age_gap_boundaries_v1 WHERE stream_ref = ? AND gap_id = ?",
                    candidate.identity,
                ).close()
            elif candidate.kind == "seed_history":
                connection.execute(
                    "DELETE FROM state_baseline_seed_history_v1 WHERE epoch_id = ? AND fact_type = ? AND where_key = ?",
                    candidate.identity,
                ).close()
        if any(candidate.kind == "source_age" for candidate in victims):
            floor = effective_retention_floor(now, windows[fact_type], None)
            connection.execute(
                """INSERT INTO source_age_gap_pruning_floor_v1 (stream_ref, pruned_through)
                   VALUES (?, ?) ON CONFLICT(stream_ref) DO UPDATE SET
                   pruned_through = max(pruned_through, excluded.pruned_through)""",
                (stream_ref, floor),
            ).close()
        return MetadataStepResult(stream_ref, len(victims))


@dataclass(frozen=True, slots=True)
class ProcessMetadataStep:
    now: EvidenceInstant
    types: tuple[RetentionTypeWindow, ...]
    baseline_keys: tuple[FactIdentityKey, ...]
    current_interruption_id: int | None

    def __call__(self, connection: Connection) -> ProcessMetadataStepResult:
        _transaction(connection)
        now = _instant(self.now)
        windows = _windows(self.types)
        requirements = tuple(window for group in windows.values() for window in group)
        candidates = _process_candidates(
            connection,
            self.baseline_keys,
            self.current_interruption_id,
            requirements,
            _epochs(connection),
        )
        victims = [candidate for candidate in candidates if candidate.due(now)]
        for candidate in victims:
            if candidate.kind == "clock":
                connection.execute(
                    "DELETE FROM clock_gap_boundaries_v1 WHERE gap_id = ?",
                    (candidate.identity[1],),
                ).close()
            elif candidate.kind == "interruption":
                connection.execute(
                    "DELETE FROM process_interruption_closures_v1 WHERE interruption_id = ?",
                    candidate.identity,
                ).close()
                connection.execute(
                    "DELETE FROM process_interruptions_v1 WHERE interruption_id = ?",
                    candidate.identity,
                ).close()
            elif candidate.kind == "epoch":
                epoch_id = candidate.identity
                connection.execute(
                    "DELETE FROM state_baseline_seeds_v1 WHERE epoch_id = ?", epoch_id
                ).close()
                connection.execute(
                    "DELETE FROM state_baseline_seed_history_v1 WHERE epoch_id = ?",
                    epoch_id,
                ).close()
                connection.execute(
                    "DELETE FROM global_queue_loss_closures_v1 WHERE epoch_id = ?",
                    epoch_id,
                ).close()
                connection.execute(
                    "DELETE FROM global_queue_loss_epochs_v1 WHERE epoch_id = ?",
                    epoch_id,
                ).close()
        return ProcessMetadataStepResult(
            len(victims),
            tuple(str(candidate.identity[0]) for candidate in victims if candidate.kind == "epoch"),
        )
