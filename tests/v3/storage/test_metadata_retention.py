"""Marker retention follows the state predecessor dependency."""

import json
import sqlite3
from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.history_intervals import HistoryInterval
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location, location_key_json
from custom_components.heima.v3.contracts.observation import ObservationCoverage
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.storage.history_record_selection import (
    _where_projection,
)
from custom_components.heima.v3.storage.metadata_retention import (
    MetadataStepResult,
    ProcessMetadataStep,
    ReadMetadataDiscardInstant,
    StreamMetadataStep,
    _effective_epoch_end,
)
from custom_components.heima.v3.storage.process_interruption_history import (
    ReadProcessInterruptionCoverage,
)
from custom_components.heima.v3.storage.read_clock_gap_coverage import (
    ReadClockGapCoverage,
)
from custom_components.heima.v3.storage.read_stream_queue_losses import (
    ReadStreamQueueLossCoverage,
)
from custom_components.heima.v3.storage.sqlite_baseline_validity import (
    prepare_baseline_validity_schema,
)
from custom_components.heima.v3.storage.sqlite_clock_gaps import (
    prepare_clock_gap_schema,
)
from custom_components.heima.v3.storage.sqlite_cycle_batch import (
    prepare_cycle_batch_schema,
)
from custom_components.heima.v3.storage.sqlite_global_queue_closure import (
    prepare_global_queue_closure_schema,
)
from custom_components.heima.v3.storage.sqlite_global_queue_loss import (
    prepare_global_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_process_interruption import (
    ProcessInterruptionOpening,
    prepare_process_interruption_schema,
)
from custom_components.heima.v3.storage.sqlite_queue_loss import (
    prepare_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_retention_markers import (
    prepare_retention_marker_schema,
)
from custom_components.heima.v3.storage.sqlite_retention_time_floors import (
    RetentionTypeWindow,
    prepare_retention_time_floor_schema,
)
from custom_components.heima.v3.storage.sqlite_source_age_gaps import (
    prepare_source_age_gap_schema,
)

START = datetime(2026, 10, 17, tzinfo=UTC)
TYPES = (RetentionTypeWindow("signal", ()), RetentionTypeWindow("signal.event", ()))


def at(second: int, days: int = 0):
    return format_instant(START + timedelta(days=days, seconds=second))


def database():
    db = sqlite3.connect(":memory:")
    db.execute("BEGIN")
    prepare_cycle_batch_schema(db)
    prepare_queue_loss_schema(db)
    prepare_retention_time_floor_schema(db)
    prepare_retention_marker_schema(db)
    prepare_source_age_gap_schema(db)
    prepare_global_queue_loss_schema(db)
    prepare_global_queue_closure_schema(db)
    prepare_baseline_validity_schema(db)
    prepare_clock_gap_schema(db)
    prepare_process_interruption_schema(db)
    where = location_key_json(Location("casa"))
    db.execute(
        "INSERT INTO loss_stream_bindings_v1 VALUES ('state', 'state', 'signal', ?)",
        (where,),
    )
    db.execute(
        "INSERT INTO loss_stream_bindings_v1 VALUES ('event', 'event', 'signal.event', ?)",
        (where,),
    )
    return db


def state(db, second: int):
    where = json.loads(_where_projection(Location("casa")))
    payload = json.dumps({"fact": {"when": at(second), "fact_type": "signal", "where": where}})
    db.execute(
        "INSERT INTO cycle_facts_v1 VALUES ('run', ?, 1, 'state', ?)",
        (second, payload.encode()),
    )
    db.execute("INSERT INTO cycle_commit_markers_v1 VALUES ('run', ?, ?)", (second, at(second)))


def interruption(db, identifier: int, closed: int | None):
    db.execute(
        """INSERT INTO process_interruptions_v1
           (interruption_id, start_at, closed_at, closed_cycle_id, open_slot)
           VALUES (?, ?, ?, ?, ?)""",
        (
            identifier,
            at(1),
            None if closed is None else at(closed),
            None if closed is None else closed,
            1 if closed is None else None,
        ),
    )
    if closed is not None:
        db.execute(
            """INSERT INTO process_interruption_closures_v1 VALUES
               (?, ?, ?, 0, 'generation', 0, 'fingerprint')""",
            (identifier, closed, at(closed)),
        )


@pytest.mark.spec("CA4-235/S4")
def test_state_marker_waits_for_later_record():
    db = database()
    state(db, 5)
    db.execute("INSERT INTO stream_early_pruning_v1 VALUES ('state', ?)", (at(6),))
    assert ReadMetadataDiscardInstant(TYPES, (), None)(db) is None
    assert StreamMetadataStep(at(30, 14), TYPES)(db).deleted == 0
    state(db, 20)
    assert ReadMetadataDiscardInstant(TYPES, (), None)(db) == format_instant(
        START + timedelta(days=14, seconds=20, microseconds=1)
    )
    assert StreamMetadataStep(at(20, 14), TYPES)(db).deleted == 0
    assert StreamMetadataStep(at(21, 14), TYPES)(db).deleted == 1
    assert db.execute("SELECT COUNT(*) FROM stream_early_pruning_v1").fetchone() == (0,)
    db.close()


@pytest.mark.spec("CA4-235/S4")
def test_event_marker_uses_strict_boundary():
    db = database()
    db.execute("INSERT INTO stream_early_pruning_v1 VALUES ('event', ?)", (at(10),))
    assert StreamMetadataStep(at(10, 14), TYPES)(db).deleted == 0
    assert StreamMetadataStep(at(11, 14), TYPES)(db).deleted == 1
    assert db.execute("SELECT COUNT(*) FROM stream_early_pruning_v1").fetchone() == (0,)
    db.close()


def test_step_requires_transaction():
    db = database()
    db.commit()
    with pytest.raises(RuntimeError, match="explicit transaction"):
        StreamMetadataStep(at(11, 14), TYPES)(db)
    db.close()


@pytest.mark.spec("CA4-235/S1")
def test_closed_process_interruption_is_due_after_longest_window():
    db = database()
    interruption(db, 1, 5)
    interruption(db, 2, None)
    assert ReadMetadataDiscardInstant(TYPES, (), 2)(db) == format_instant(
        START + timedelta(days=14, seconds=5, microseconds=1)
    )
    assert ProcessMetadataStep(at(5, 14), TYPES, (), 2)(db).deleted == 0
    assert ProcessMetadataStep(at(6, 14), TYPES, (), 2)(db).deleted == 1
    assert db.execute("SELECT interruption_id FROM process_interruptions_v1").fetchall() == [(2,)]
    assert ReadMetadataDiscardInstant(TYPES, (), 2)(db) is None
    assert db.execute("SELECT * FROM process_interruption_closures_v1").fetchall() == []
    db.close()


@pytest.mark.spec("CA4-235/S2")
def test_process_waits_for_longest_type_while_other_stream_expires():
    db = database()
    interruption(db, 1, 5)
    db.execute("INSERT INTO stream_queue_losses_v1 VALUES ('event', ?, ?)", (at(1), at(5)))
    types = (TYPES[1], RetentionTypeWindow("signal", (Window(30 * 86400),)))
    assert StreamMetadataStep(at(6, 14), types)(db).deleted == 1
    assert ProcessMetadataStep(at(6, 14), types, (), None)(db).deleted == 0
    assert ProcessMetadataStep(at(6, 30), types, (), None)(db).deleted == 1
    db.close()


@pytest.mark.spec("CA4-235/S3")
def test_open_metadata_has_no_instant():
    db = database()
    interruption(db, 1, None)
    db.execute(
        "INSERT INTO clock_gap_boundaries_v1 VALUES ('clock', 'opening', ?, 1)",
        (at(2),),
    )
    db.execute(
        "INSERT INTO source_age_gap_boundaries_v1 VALUES ('state', 'source', 'opening', ?)",
        (at(2),),
    )
    db.execute(
        "INSERT INTO global_queue_loss_epochs_v1 VALUES ('epoch', ?, ?, ?, 3, 1, 1)",
        (at(1), at(4), at(3)),
    )
    assert ReadMetadataDiscardInstant(TYPES, (), 1)(db) is None
    assert ReadMetadataDiscardInstant(TYPES, (), None)(db) is None
    assert StreamMetadataStep(at(30, 30), TYPES)(db).deleted == 0
    assert ProcessMetadataStep(at(30, 30), TYPES, (), 1)(db).deleted == 0
    assert ProcessMetadataStep(at(30, 30), TYPES, (), None)(db).deleted == 0
    db.close()


@pytest.mark.spec("CA4-235/S5")
def test_epoch_waits_for_last_key_seed_and_removes_its_dependents():
    db = database()
    db.execute(
        "INSERT INTO global_queue_loss_epochs_v1 VALUES ('epoch', ?, ?, ?, 5, 1, NULL)",
        (at(1), at(2), at(5)),
    )
    db.execute(
        """INSERT INTO global_queue_loss_closures_v1 VALUES
               ('epoch', 10, ?, 0, 0, 'generation', 0, 'fingerprint', 'run', 10)""",
        (at(10),),
    )
    key = state_identity_key("signal", Location("casa"))
    other = state_identity_key("other", Location("casa"))
    state(db, 20)
    where = location_key_json(Location("casa"))
    db.execute(
        "INSERT INTO state_baseline_seed_history_v1 VALUES ('epoch', 'signal', ?, 5, 1, 'run', 20, 1)",
        (where,),
    )
    db.execute(
        "INSERT INTO state_baseline_seeds_v1 VALUES ('signal', ?, 'epoch', 5, 1, 'run', 20, 1)",
        (where,),
    )
    assert ReadMetadataDiscardInstant(TYPES, (key, other), None)(db) is None
    assert ProcessMetadataStep(at(30, 30), TYPES, (key, other), None)(db).deleted == 0
    assert ProcessMetadataStep(at(20, 14), TYPES, (key,), None)(db).deleted == 0
    assert ProcessMetadataStep(at(21, 14), TYPES, (key,), None)(db).deleted == 1
    for table in (
        "global_queue_loss_epochs_v1",
        "global_queue_loss_closures_v1",
        "state_baseline_seed_history_v1",
        "state_baseline_seeds_v1",
    ):
        assert db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0
    db.close()


def test_malformed_process_metadata_rolls_back_whole_step():
    db = database()
    interruption(db, 1, 5)
    db.execute("INSERT INTO clock_gap_boundaries_v1 VALUES ('bad', 'opening', 'invalid', 1)")
    with pytest.raises(ValueError):
        ProcessMetadataStep(at(6, 14), TYPES, (), None)(db)
    assert db.execute("SELECT COUNT(*) FROM process_interruptions_v1").fetchone() == (1,)
    db.close()


@pytest.mark.spec("CA4-235/S5")
def test_oldest_global_epoch_is_discarded_first():
    db = database()
    for epoch_id, first, last, invalidated, cycle, closure in (
        ("old", 1, 2, 5, 5, 10),
        ("new", 11, 12, 15, 15, 30),
    ):
        db.execute(
            "INSERT INTO global_queue_loss_epochs_v1 VALUES (?, ?, ?, ?, ?, 1, NULL)",
            (epoch_id, at(first), at(last), at(invalidated), cycle),
        )
        db.execute(
            """INSERT INTO global_queue_loss_closures_v1 VALUES
               (?, ?, ?, 0, 0, 'generation', 0, 'fingerprint', 'run', ?)""",
            (epoch_id, closure, at(closure), closure),
        )
    state(db, 20)
    where = location_key_json(Location("casa"))
    db.execute(
        "INSERT INTO state_baseline_seed_history_v1 VALUES ('new', 'signal', ?, 15, 1, 'run', 20, 1)",
        (where,),
    )
    key = state_identity_key("signal", Location("casa"))
    assert ProcessMetadataStep(at(21, 14), TYPES, (key,), None)(db).deleted == 1
    assert db.execute("SELECT epoch_id FROM global_queue_loss_epochs_v1").fetchall() == [("new",)]
    assert ProcessMetadataStep(at(31, 14), TYPES, (key,), None)(db).deleted == 1
    db.close()


@pytest.mark.spec("CA4-235/S5")
def test_regressed_closure_keeps_newer_epoch_until_older_epoch_is_due():
    db = database()
    for epoch_id, first, last, invalidated, cycle, closure in (
        ("old", 1, 2, 5, 5, 30),
        ("new", 11, 12, 15, 15, 20),
    ):
        db.execute(
            "INSERT INTO global_queue_loss_epochs_v1 VALUES (?, ?, ?, ?, ?, 1, NULL)",
            (epoch_id, at(first), at(last), at(invalidated), cycle),
        )
        db.execute(
            """INSERT INTO global_queue_loss_closures_v1 VALUES
               (?, ?, ?, 0, 0, 'generation', 0, 'fingerprint', 'run', ?)""",
            (epoch_id, closure, at(closure), closure),
        )
    state(db, 18)
    where = location_key_json(Location("casa"))
    db.execute(
        "INSERT INTO state_baseline_seed_history_v1 VALUES ('new', 'signal', ?, 15, 1, 'run', 18, 1)",
        (where,),
    )
    key = state_identity_key("signal", Location("casa"))
    assert ProcessMetadataStep(at(25, 14), TYPES, (key,), None)(db).deleted == 0
    assert ReadMetadataDiscardInstant(TYPES, (key,), None)(db) == format_instant(
        START + timedelta(days=14, seconds=30, microseconds=1)
    )
    result = ProcessMetadataStep(at(31, 14), TYPES, (key,), None)(db)
    assert result.deleted == 2
    assert result.discarded_epoch_ids == ("old", "new")
    db.close()


@pytest.mark.spec("CA4-235/S5")
@pytest.mark.parametrize(
    ("older", "own", "has_older", "expected"),
    (
        (None, 20, False, 20),
        (None, 20, True, None),
        (30, 20, True, 30),
        (30, None, True, None),
        (20, 30, True, 30),
    ),
)
def test_effective_epoch_end_dependencies(older, own, has_older, expected):
    assert _effective_epoch_end(
        None if older is None else at(older),
        None if own is None else at(own),
        has_older=has_older,
    ) == (None if expected is None else at(expected))


@pytest.mark.spec("CA4-235/S5")
@seed(3145)
@settings(max_examples=30)
@given(
    st.one_of(st.none(), st.integers(min_value=0, max_value=60)),
    st.one_of(st.none(), st.integers(min_value=0, max_value=60)),
)
def test_effective_epoch_end_preserves_older_dependency(older, own):
    older_end = None if older is None else at(older)
    own_end = None if own is None else at(own)
    effective = _effective_epoch_end(older_end, own_end, has_older=True)
    if older_end is None or own_end is None:
        assert effective is None
    else:
        assert effective is not None
        assert effective >= older_end
        assert effective >= own_end


def test_current_closed_interruption_stays_and_next_id_advances():
    db = database()
    interruption(db, 1, 5)
    interruption(db, 2, 6)
    assert ProcessMetadataStep(at(10, 14), TYPES, (), 2)(db).deleted == 1
    assert db.execute("SELECT interruption_id FROM process_interruptions_v1").fetchall() == [(2,)]
    db.execute(
        """INSERT INTO process_interruptions_v1
           (start_at, closed_at, closed_cycle_id, open_slot) VALUES (?, NULL, NULL, 1)""",
        (at(11),),
    )
    assert db.execute("SELECT MAX(interruption_id) FROM process_interruptions_v1").fetchone() == (
        3,
    )
    db.close()


@pytest.mark.spec("CA4-235/S2")
def test_stream_queue_coverage_is_stable_inside_retention():
    db = database()
    db.execute("INSERT INTO stream_queue_losses_v1 VALUES ('event', ?, ?)", (at(1), at(5)))
    request = HistoryInterval(at(6), at(30), True, True)
    from custom_components.heima.v3.runtime.queue_loss import LossStreamBinding

    binding = LossStreamBinding("event", "event", "signal.event", Location("casa"))
    read = ReadStreamQueueLossCoverage(request, (binding,), True)
    before = read(db)
    assert StreamMetadataStep(at(6, 14), TYPES)(db) == MetadataStepResult("event", 1)
    assert db.execute("SELECT COUNT(*) FROM stream_queue_losses_v1").fetchone() == (0,)
    assert read(db) == before
    db.close()


@pytest.mark.spec("CA4-235/S3")
def test_clock_coverage_is_stable_inside_retention():
    db = database()
    db.execute("INSERT INTO clock_gap_boundaries_v1 VALUES ('gap', 'opening', ?, 1)", (at(1),))
    db.execute("INSERT INTO clock_gap_boundaries_v1 VALUES ('gap', 'closing', ?, 0)", (at(5),))
    read = ReadClockGapCoverage(HistoryInterval(at(6), at(30), True, True), True)
    before = read(db)
    assert ProcessMetadataStep(at(6, 14), TYPES, (), None)(db).deleted == 1
    assert db.execute("SELECT COUNT(*) FROM clock_gap_boundaries_v1").fetchone() == (0,)
    assert read(db) == before
    db.close()


@pytest.mark.spec("CA4-235/S1")
def test_process_coverage_is_stable_inside_retention():
    db = database()
    interruption(db, 1, 5)
    interruption(db, 2, None)
    read = ReadProcessInterruptionCoverage(
        HistoryInterval(at(6), at(30), True, True),
        ProcessInterruptionOpening(2, at(1), True),
        None,
        ObservationCoverage("complete", (), None),
        True,
    )
    before = read(db)
    assert ProcessMetadataStep(at(6, 14), TYPES, (), 2)(db).deleted == 1
    assert read(db) == before
    db.close()


def test_stream_step_validates_later_malformed_row_before_deleting():
    db = database()
    db.execute("INSERT INTO stream_queue_losses_v1 VALUES ('event', ?, ?)", (at(1), at(5)))
    db.execute(
        "INSERT INTO source_age_gap_boundaries_v1 VALUES ('state', 'bad', 'opening', 'invalid')"
    )
    with pytest.raises(ValueError):
        StreamMetadataStep(at(6, 14), TYPES)(db)
    assert db.execute("SELECT COUNT(*) FROM stream_queue_losses_v1").fetchone() == (1,)
    db.close()


def test_open_epoch_with_closure_is_malformed():
    db = database()
    db.execute(
        "INSERT INTO global_queue_loss_epochs_v1 VALUES ('epoch', ?, ?, ?, 5, 1, 1)",
        (at(1), at(2), at(5)),
    )
    db.execute(
        """INSERT INTO global_queue_loss_closures_v1 VALUES
               ('epoch', 10, ?, 0, 0, 'generation', 0, 'fingerprint', 'run', 10)""",
        (at(10),),
    )
    with pytest.raises(ValueError, match="Open global epoch"):
        ProcessMetadataStep(at(11, 14), TYPES, (), None)(db)
    assert db.execute("SELECT COUNT(*) FROM global_queue_loss_epochs_v1").fetchone() == (1,)
    db.close()


@seed(3145)
@settings(max_examples=20)
@given(st.integers(min_value=2, max_value=100))
@pytest.mark.spec("CA4-235/S1")
def test_process_deadline_is_strict_for_closed_instants(closed):
    db = database()
    interruption(db, 1, closed)
    assert ProcessMetadataStep(at(closed, 14), TYPES, (), None)(db).deleted == 0
    assert ProcessMetadataStep(at(closed + 1, 14), TYPES, (), None)(db).deleted == 1
    db.close()


@pytest.mark.parametrize(("opening_included", "closing_included"), ((1, 0), (0, 1), (0, 0)))
def test_empty_clock_gap_is_malformed(opening_included, closing_included):
    db = database()
    db.execute(
        "INSERT INTO clock_gap_boundaries_v1 VALUES ('gap', 'opening', ?, ?)",
        (at(5), opening_included),
    )
    db.execute(
        "INSERT INTO clock_gap_boundaries_v1 VALUES ('gap', 'closing', ?, ?)",
        (at(5), closing_included),
    )
    with pytest.raises(ValueError, match="empty boundaries"):
        ProcessMetadataStep(at(6, 14), TYPES, (), None)(db)
    assert db.execute("SELECT COUNT(*) FROM clock_gap_boundaries_v1").fetchone() == (2,)
    db.close()


def test_single_instant_clock_gap_is_discardable():
    db = database()
    db.execute("INSERT INTO clock_gap_boundaries_v1 VALUES ('gap', 'opening', ?, 1)", (at(5),))
    db.execute("INSERT INTO clock_gap_boundaries_v1 VALUES ('gap', 'closing', ?, 1)", (at(5),))
    assert ProcessMetadataStep(at(6, 14), TYPES, (), None)(db).deleted == 1
    db.close()


def test_closing_without_opening_is_malformed():
    db = database()
    db.execute("INSERT INTO clock_gap_boundaries_v1 VALUES ('gap', 'closing', ?, 0)", (at(5),))
    with pytest.raises(ValueError, match="inconsistent boundaries"):
        ProcessMetadataStep(at(6, 14), TYPES, (), None)(db)
    db.close()


def test_epoch_closure_before_invalidation_is_malformed():
    db = database()
    db.execute(
        "INSERT INTO global_queue_loss_epochs_v1 VALUES ('epoch', ?, ?, ?, 5, 1, NULL)",
        (at(1), at(2), at(5)),
    )
    db.execute(
        """INSERT INTO global_queue_loss_closures_v1 VALUES
               ('epoch', 10, ?, 0, 0, 'generation', 0, 'fingerprint', 'run', 10)""",
        (at(5),),
    )
    with pytest.raises(ValueError, match="inconsistent"):
        ProcessMetadataStep(at(6, 14), TYPES, (), None)(db)
    db.close()


@pytest.mark.spec("CA4-235/S6")
def test_discard_read_selects_earliest_metadata_kind():
    db = database()
    interruption(db, 1, 20)
    db.execute("INSERT INTO clock_gap_boundaries_v1 VALUES ('clock', 'opening', ?, 1)", (at(1),))
    db.execute("INSERT INTO clock_gap_boundaries_v1 VALUES ('clock', 'closing', ?, 0)", (at(12),))
    db.execute(
        "INSERT INTO source_age_gap_boundaries_v1 VALUES ('state', 'source', 'opening', ?)",
        (at(1),),
    )
    db.execute(
        "INSERT INTO source_age_gap_boundaries_v1 VALUES ('state', 'source', 'closing', ?)",
        (at(8),),
    )
    db.execute("INSERT INTO stream_queue_losses_v1 VALUES ('event', ?, ?)", (at(1), at(5)))
    db.execute("INSERT INTO stream_early_pruning_v1 VALUES ('state', ?)", (at(6),))
    assert ReadMetadataDiscardInstant(TYPES, (), None)(db) == format_instant(
        START + timedelta(days=14, seconds=5, microseconds=1)
    )
    assert StreamMetadataStep(at(6, 14), TYPES)(db) == MetadataStepResult("event", 1)
    assert ReadMetadataDiscardInstant(TYPES, (), None)(db) == format_instant(
        START + timedelta(days=14, seconds=6, microseconds=1)
    )
    db.close()


@pytest.mark.spec("CA4-235/S5")
def test_seed_history_uses_immediate_next_seed():
    db = database()
    where = location_key_json(Location("casa"))
    for epoch_id, invalidated, seeded in (("one", 5, 10), ("two", 15, 20), ("three", 25, 30)):
        db.execute(
            "INSERT INTO global_queue_loss_epochs_v1 VALUES (?, ?, ?, ?, ?, 1, NULL)",
            (epoch_id, at(invalidated), at(invalidated), at(invalidated), invalidated),
        )
        state(db, seeded)
        db.execute(
            """INSERT INTO state_baseline_seed_history_v1 VALUES
               (?, 'signal', ?, ?, 1, 'run', ?, 1)""",
            (epoch_id, where, invalidated, seeded),
        )
    assert StreamMetadataStep(at(21, 14), TYPES)(db) == MetadataStepResult("state", 1)
    assert db.execute(
        "SELECT epoch_id FROM state_baseline_seed_history_v1 ORDER BY seed_cycle_id"
    ).fetchall() == [("two",), ("three",)]
    db.close()


def seeded_epoch_database():
    db = database()
    db.execute(
        "INSERT INTO global_queue_loss_epochs_v1 VALUES ('epoch', ?, ?, ?, 5, 1, NULL)",
        (at(1), at(2), at(5)),
    )
    db.execute(
        """INSERT INTO global_queue_loss_closures_v1 VALUES
           ('epoch', 12, ?, 0, 0, 'generation', 0, 'fingerprint', 'run', 12)""",
        (at(12),),
    )
    state(db, 10)
    where = location_key_json(Location("casa"))
    db.execute(
        "INSERT INTO state_baseline_seed_history_v1 VALUES ('epoch', 'signal', ?, 5, 1, 'run', 10, 1)",
        (where,),
    )
    return db


@pytest.mark.parametrize(
    ("kind", "fact_type", "where", "when"),
    (
        ("event", "signal", Location("casa"), 10),
        ("state", "other", Location("casa"), 10),
        ("state", "signal", Location("room", room_id="bedroom"), 10),
        ("state", "signal", Location("casa"), 4),
        ("state", "signal", Location("casa"), 11),
    ),
)
def test_seed_fact_must_match_stream_and_generation(kind, fact_type, where, when):
    db = seeded_epoch_database()
    payload = json.dumps(
        {
            "fact": {
                "when": at(when),
                "fact_type": fact_type,
                "where": json.loads(_where_projection(where)),
            }
        }
    ).encode()
    db.execute(
        "UPDATE cycle_facts_v1 SET kind = ?, fact_bytes = ? WHERE run_id = 'run' AND cycle_id = 10",
        (kind, payload),
    )
    key = state_identity_key("signal", Location("casa"))
    with pytest.raises(ValueError):
        ProcessMetadataStep(at(13, 14), TYPES, (key,), None)(db)
    assert db.execute("SELECT COUNT(*) FROM global_queue_loss_epochs_v1").fetchone() == (1,)
    db.close()


@pytest.mark.spec("CA4-235/S5")
def test_seed_at_invalidation_instant_is_valid():
    db = seeded_epoch_database()
    payload = json.dumps(
        {
            "fact": {
                "when": at(5),
                "fact_type": "signal",
                "where": json.loads(_where_projection(Location("casa"))),
            }
        }
    ).encode()
    db.execute(
        "UPDATE cycle_facts_v1 SET fact_bytes = ? WHERE run_id = 'run' AND cycle_id = 10",
        (payload,),
    )
    key = state_identity_key("signal", Location("casa"))
    assert ProcessMetadataStep(at(13, 14), TYPES, (key,), None)(db).deleted == 1
    db.close()


@pytest.mark.spec("CA4-235/S5")
def test_evicted_seed_uses_completed_at_even_when_equal_to_invalidation():
    db = seeded_epoch_database()
    db.execute("DELETE FROM cycle_facts_v1 WHERE run_id = 'run' AND cycle_id = 10")
    db.execute(
        "UPDATE cycle_commit_markers_v1 SET completed_at = ? WHERE run_id = 'run' AND cycle_id = 10",
        (at(5),),
    )
    key = state_identity_key("signal", Location("casa"))
    assert ProcessMetadataStep(at(13, 14), TYPES, (key,), None)(db).deleted == 1
    db.close()


def test_single_instant_stream_loss_is_discardable():
    db = database()
    db.execute("INSERT INTO stream_queue_losses_v1 VALUES ('event', ?, ?)", (at(5), at(5)))
    assert StreamMetadataStep(at(6, 14), TYPES)(db) == MetadataStepResult("event", 1)
    db.close()


def test_historical_seed_with_wrong_epoch_order_is_malformed():
    db = seeded_epoch_database()
    db.execute("UPDATE state_baseline_seed_history_v1 SET invalidation_cycle_id = 6")
    with pytest.raises(ValueError, match="epoch order"):
        StreamMetadataStep(at(13, 14), TYPES)(db)
    db.close()


def test_closed_interruption_with_unknown_start_is_discardable():
    db = database()
    db.execute(
        """INSERT INTO process_interruptions_v1
               (interruption_id, start_at, closed_at, closed_cycle_id, open_slot)
               VALUES (1, NULL, ?, 5, NULL)""",
        (at(5),),
    )
    assert ProcessMetadataStep(at(6, 14), TYPES, (), None)(db).deleted == 1
    db.close()


def test_current_closed_interruption_contributes_no_deadline():
    db = database()
    interruption(db, 1, 5)
    assert ReadMetadataDiscardInstant(TYPES, (), 1)(db) is None
    assert ProcessMetadataStep(at(6, 14), TYPES, (), 1)(db).deleted == 0
    db.close()


def test_unsupported_earlier_stream_does_not_hide_later_deadline():
    db = database()
    db.execute("INSERT INTO stream_early_pruning_v1 VALUES ('state', ?)", (at(5),))
    assert ReadMetadataDiscardInstant((TYPES[0],), (), None)(db) == format_instant(
        START + timedelta(days=14, seconds=5, microseconds=1)
    )
    assert StreamMetadataStep(at(6, 14), TYPES)(db) == MetadataStepResult("state", 1)
    db.close()


def test_unrepresentable_marker_has_no_deadline():
    db = database()
    latest = "9999-12-31T23:59:59.999999+00:00"
    db.execute("INSERT INTO stream_early_pruning_v1 VALUES ('event', ?)", (latest,))
    assert ReadMetadataDiscardInstant(TYPES, (), None)(db) is None
    db.close()


def test_equal_global_loss_boundaries_are_valid():
    db = database()
    db.execute(
        "INSERT INTO global_queue_loss_epochs_v1 VALUES ('epoch', ?, ?, ?, 5, 1, 1)",
        (at(5), at(5), at(5)),
    )
    assert ReadMetadataDiscardInstant(TYPES, (), None)(db) is None
    assert ProcessMetadataStep(at(6, 14), TYPES, (), None)(db).deleted == 0
    db.close()


def test_epoch_closure_cycle_must_follow_invalidation_cycle():
    db = database()
    db.execute(
        "INSERT INTO global_queue_loss_epochs_v1 VALUES ('epoch', ?, ?, ?, 5, 1, NULL)",
        (at(1), at(2), at(5)),
    )
    db.execute(
        """INSERT INTO global_queue_loss_closures_v1 VALUES
               ('epoch', 5, ?, 0, 0, 'generation', 0, 'fingerprint', 'run', 5)""",
        (at(10),),
    )
    with pytest.raises(ValueError, match="inconsistent"):
        ProcessMetadataStep(at(11, 14), TYPES, (), None)(db)
    db.close()


@pytest.mark.parametrize(("first", "last", "invalidated"), ((5, 4, 6), (5, 6, 4)))
def test_inconsistent_global_loss_boundaries_raise(first, last, invalidated):
    db = database()
    db.execute(
        "INSERT INTO global_queue_loss_epochs_v1 VALUES ('epoch', ?, ?, ?, 5, 1, 1)",
        (at(first), at(last), at(invalidated)),
    )
    with pytest.raises(ValueError, match="inconsistent"):
        ReadMetadataDiscardInstant(TYPES, (), None)(db)
    db.close()


def test_stream_cursor_selects_first_due_stream_only():
    db = database()
    db.execute("INSERT INTO stream_early_pruning_v1 VALUES ('event', ?)", (at(5),))
    db.execute("INSERT INTO stream_early_pruning_v1 VALUES ('state', ?)", (at(5),))
    assert StreamMetadataStep(at(6, 14), TYPES)(db) == MetadataStepResult("event", 1)
    assert db.execute("SELECT stream_ref FROM stream_early_pruning_v1").fetchall() == [("state",)]
    assert StreamMetadataStep(at(6, 14), TYPES, "event")(db) == MetadataStepResult("state", 1)
    db.close()


def test_epoch_closure_must_follow_last_loss():
    db = database()
    db.execute(
        "INSERT INTO global_queue_loss_epochs_v1 VALUES ('epoch', ?, ?, ?, 5, 1, NULL)",
        (at(1), at(10), at(5)),
    )
    db.execute(
        """INSERT INTO global_queue_loss_closures_v1 VALUES
               ('epoch', 11, ?, 0, 0, 'generation', 0, 'fingerprint', 'run', 11)""",
        (at(10),),
    )
    with pytest.raises(ValueError, match="inconsistent"):
        ProcessMetadataStep(at(11, 14), TYPES, (), None)(db)
    db.close()
