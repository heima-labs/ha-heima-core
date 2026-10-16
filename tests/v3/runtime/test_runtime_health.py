"""CA4-109/110 cause transitions, write outcomes and per-run identities."""

from dataclasses import FrozenInstanceError, replace
from itertools import product

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.runtime_health import (
    build_runtime_health_occurrence,
    canonical_error_causes,
    runtime_health_operation_id,
)
from custom_components.heima.v3.runtime.persistence_health import (
    DurableWriteOutcome,
    PersistenceHealth,
)
from custom_components.heima.v3.runtime.runtime_health import RuntimeHealthTracker

NOW = EvidenceInstant("2026-10-16T12:00:00.000000+00:00")
LATER = EvidenceInstant("2026-10-16T12:00:01.000000+00:00")
A = "no_active_manifest"
B = "persistence_write_failing"
STATES = ((), (A,), (B,), (A, B))
KINDS = ("facts", "metadata", "generation", "checkpoint")


def observe(tracker, causes, when=NOW):
    return tracker.observe(
        no_active_manifest=A in causes, persistence_write_failing=B in causes, detected_at=when
    )


def occurrence():
    return build_runtime_health_occurrence("run-A", 1, "error_opened", (A,), NOW)


@pytest.mark.parametrize("before,after", list(product(STATES, repeat=2)))
def test_all_before_after_cause_decisions(before, after):
    tracker = RuntimeHealthTracker("run-A")
    observe(tracker, before)
    previous = tracker.last_occurrence
    result = observe(tracker, after, LATER)
    assert tracker.causes == after
    if before == after:
        assert result is None
        assert tracker.last_occurrence is previous
    else:
        expected = "restored" if not after else ("error_opened" if not before else "causes_changed")
        assert result.phase == expected
        assert result.causes == (after or before)
        assert result.detected_at == LATER
        assert result.transition_sequence == (2 if before else 1)
        assert result is tracker.last_occurrence


@pytest.mark.parametrize(
    "a,b,expected",
    [(False, False, False), (True, False, True), (False, True, True), (True, True, True)],
)
def test_overall_error_predicate_independent_cause_effects(a, b, expected):
    tracker = RuntimeHealthTracker("run-A")
    result = tracker.observe(no_active_manifest=a, persistence_write_failing=b, detected_at=NOW)
    assert bool(tracker.causes) is expected
    assert (result is not None) is expected


def test_transition_identity_scenario_and_stable_exact_retry():
    tracker = RuntimeHealthTracker("run-A")
    values = []
    held_retry = None
    for causes in ((A,), (A, B), (A,), (A, B)):
        values.append(observe(tracker, causes))
        if len(values) == 2:
            held_retry = tracker.last_occurrence
            assert held_retry is values[1]
    assert [v.phase for v in values] == [
        "error_opened",
        "causes_changed",
        "causes_changed",
        "causes_changed",
    ]
    assert [v.transition_sequence for v in values] == [1, 2, 3, 4]
    assert len({v.operation_id for v in values}) == 4
    assert held_retry.causes == values[3].causes
    assert held_retry.operation_id != values[3].operation_id
    assert observe(tracker, (A, B), LATER) is None
    assert tracker.last_occurrence is values[3]
    assert held_retry is values[1] and held_retry.detected_at == NOW
    restored = observe(tracker, ())
    reopened = observe(tracker, (A,))
    assert restored.phase == "restored" and restored.causes == (A, B)
    assert reopened.phase == "error_opened" and reopened.transition_sequence == 6
    restart = observe(RuntimeHealthTracker("run-B"), (A,))
    assert restart.transition_sequence == 1
    assert restart.operation_id != values[0].operation_id


def test_operation_identity_known_vector_and_content_independence():
    from hashlib import sha256

    expected = sha256(b'system.health.operation.v1:["run-A",1]').hexdigest()
    assert runtime_health_operation_id("run-A", 1) == expected
    different_content = build_runtime_health_occurrence("run-A", 1, "restored", (B,), LATER)
    assert different_content.operation_id == occurrence().operation_id
    assert different_content != occurrence()


@pytest.mark.parametrize(
    "bad,error", [(None, TypeError), (True, TypeError), ("", ValueError), ("\ud800", ValueError)]
)
def test_invalid_run_identity_rejected(bad, error):
    with pytest.raises(error):
        RuntimeHealthTracker(bad)


@pytest.mark.parametrize(
    "bad,error",
    [(True, TypeError), (1.0, TypeError), (0, ValueError), (-1, ValueError), (2**53, ValueError)],
)
def test_sequence_boundaries(bad, error):
    with pytest.raises(error):
        runtime_health_operation_id("run-A", bad)
    with pytest.raises(error):
        replace(occurrence(), transition_sequence=bad)


def test_largest_canonical_sequence_is_representable():
    assert len(runtime_health_operation_id("run-A", 2**53 - 1)) == 64


@pytest.mark.parametrize(
    "causes,error",
    [
        ([A], TypeError),
        ((True,), TypeError),
        (("unknown",), ValueError),
        ((), ValueError),
        ((B, A), ValueError),
        ((A, A), ValueError),
    ],
)
def test_occurrence_causes_require_closed_nonempty_canonical_tuple(causes, error):
    with pytest.raises(error):
        replace(occurrence(), causes=causes)


def test_builder_canonicalizes_causes_without_mutating_input():
    causes = (B, A, B)
    built = build_runtime_health_occurrence("run-A", 1, "error_opened", causes, NOW)
    assert built.causes == (A, B) and causes == (B, A, B)
    assert canonical_error_causes(()) == ()
    assert not hasattr(built, "__dict__")
    with pytest.raises(FrozenInstanceError):
        built.phase = "restored"


@pytest.mark.parametrize(
    "field,bad,error",
    [
        ("operation_id", True, TypeError),
        ("operation_id", "", ValueError),
        ("operation_id", "a" * 63, ValueError),
        ("operation_id", "a" * 65, ValueError),
        ("operation_id", "A" * 64, ValueError),
        ("operation_id", "X" * 64, ValueError),
        ("operation_id", "g" * 64, ValueError),
        ("phase", True, TypeError),
        ("phase", "bad", ValueError),
        ("detected_at", "2026-10-16T12:00:00Z", ValueError),
    ],
)
def test_malformed_occurrence_rejected(field, bad, error):
    with pytest.raises(error):
        replace(occurrence(), **{field: bad})


@pytest.mark.parametrize("field", ["no_active_manifest", "persistence_write_failing"])
def test_invalid_input_does_not_consume_transition_sequence(field):
    tracker = RuntimeHealthTracker("run-A")
    kwargs = dict(no_active_manifest=False, persistence_write_failing=False, detected_at=NOW)
    kwargs[field] = 1
    with pytest.raises(TypeError):
        tracker.observe(**kwargs)
    with pytest.raises(ValueError):
        observe(tracker, (A,), "bad")
    assert tracker.causes == () and tracker.last_occurrence is None
    assert observe(tracker, (A,)).transition_sequence == 1


def test_six_step_write_scenario_and_closed_writer_refusals():
    owner = PersistenceHealth(KINDS)
    tracker = RuntimeHealthTracker("run-A")

    def sample(outcome):
        owner.record(outcome)
        return observe(tracker, (B,) if owner.write_failing else ())

    assert sample(DurableWriteOutcome("facts", "failed", True)).phase == "error_opened"
    assert sample(None) is None  # Connection reopened with nothing written.
    assert sample(None) is None  # Transaction committed without mutation.
    assert sample(DurableWriteOutcome("metadata", "committed", False)) is None
    assert owner.write_failing  # Failed facts are still retained.
    assert (
        sample(DurableWriteOutcome("facts", "committed", True)).phase == "restored"
    )  # Other work stays queued.
    assert sample(DurableWriteOutcome("facts", "failed", True)).phase == "error_opened"
    last = tracker.last_occurrence
    for _ in range(3):
        assert sample(None) is None  # Closed-writer refusals.
    assert tracker.last_occurrence is last and owner.write_failing


def test_nonretained_generation_failure_ends_on_checkpoint_commit():
    owner = PersistenceHealth(KINDS)
    tracker = RuntimeHealthTracker("run-A")
    owner.record(DurableWriteOutcome("generation", "failed", False))
    assert observe(tracker, (B,)).phase == "error_opened"
    owner.record(DurableWriteOutcome("checkpoint", "committed", True))
    assert not owner.write_failing
    assert observe(tracker, ()).phase == "restored"


def test_original_ca4109_acceptance_scenario():
    owner = PersistenceHealth(KINDS)
    tracker = RuntimeHealthTracker("run-A")
    owner.record(DurableWriteOutcome("facts", "failed", True))
    assert observe(tracker, (B,)).phase == "error_opened"
    assert observe(tracker, (A, B)).phase == "causes_changed"
    owner.record(DurableWriteOutcome("facts", "committed", False))
    result = observe(tracker, ())
    assert result.phase == "restored" and result.causes == (A, B)


@pytest.mark.parametrize(
    "retained,commit,expected",
    [(False, True, False), (False, False, True), (True, True, True), (True, False, True)],
)
def test_persistence_predicate_mcdc(retained, commit, expected):
    owner = PersistenceHealth(KINDS)
    owner.record(DurableWriteOutcome("facts", "failed", retained))
    if commit:
        owner.record(DurableWriteOutcome("metadata", "committed", False))
    assert owner.write_failing is expected


@pytest.mark.parametrize("first_commit", [False, True])
def test_discarding_failed_work_clears_only_retained_condition(first_commit):
    owner = PersistenceHealth(KINDS)
    owner.record(DurableWriteOutcome("facts", "uncertain", True))
    if first_commit:
        owner.record(DurableWriteOutcome("metadata", "committed", False))
    owner.release_failed_work("facts")
    assert owner.write_failing is (not first_commit)
    owner.record(DurableWriteOutcome("checkpoint", "committed", False))
    assert not owner.write_failing


def test_later_nonretained_failure_replaces_kind_retention_and_resets_commit_proof():
    owner = PersistenceHealth(KINDS)
    owner.record(DurableWriteOutcome("facts", "failed", True))
    owner.record(DurableWriteOutcome("metadata", "committed", False))
    owner.record(DurableWriteOutcome("facts", "uncertain", False))
    assert owner.write_failing
    owner.record(DurableWriteOutcome("checkpoint", "committed", False))
    assert not owner.write_failing


@pytest.mark.parametrize(
    "field,bad,error",
    [
        ("kind", True, TypeError),
        ("kind", "", ValueError),
        ("kind", "\ud800", ValueError),
        ("outcome", True, TypeError),
        ("outcome", "read", ValueError),
        ("retained", 1, TypeError),
    ],
)
def test_malformed_write_outcome_rejected(field, bad, error):
    with pytest.raises(error):
        replace(DurableWriteOutcome("facts", "failed", True), **{field: bad})


def test_outcome_is_frozen_and_slotted():
    result = DurableWriteOutcome("facts", "committed", True)
    assert not hasattr(result, "__dict__")
    with pytest.raises(FrozenInstanceError):
        result.retained = False


@pytest.mark.parametrize(
    "bad,error", [(["facts"], TypeError), ((True,), TypeError), (("",), ValueError)]
)
def test_invalid_inventory_rejected(bad, error):
    with pytest.raises(error):
        PersistenceHealth(bad)


def test_unknown_kind_or_non_outcome_rejects_before_mutation():
    owner = PersistenceHealth(KINDS)
    for call in (
        lambda: owner.record("read"),
        lambda: owner.record(DurableWriteOutcome("unknown", "failed", True)),
        lambda: owner.release_failed_work("unknown"),
    ):
        with pytest.raises((TypeError, ValueError)):
            call()
    assert not owner.write_failing
    owner.record(None)
    owner.release_failed_work("facts")
    assert not owner.write_failing


@given(st.lists(st.sampled_from(STATES), min_size=1, max_size=50))
@settings(max_examples=75, deadline=None)
def test_generated_transitions_have_unique_stable_identity_and_balanced_episodes(states):
    tracker = RuntimeHealthTracker("run-A")
    previous = ()
    emitted = []
    open_episode = False
    for state in states:
        result = observe(tracker, state)
        if state == previous:
            assert result is None
        else:
            assert result is not None
            if not open_episode:
                assert result.phase == "error_opened"
                open_episode = True
            elif not state:
                assert result.phase == "restored"
                assert result.causes == previous
                open_episode = False
            else:
                assert result.phase == "causes_changed"
            emitted.append(result)
            assert tracker.last_occurrence is result
        previous = state
    assert [r.transition_sequence for r in emitted] == list(range(1, len(emitted) + 1))
    assert len({r.operation_id for r in emitted}) == len(emitted)
    other = RuntimeHealthTracker("run-B")
    others = [r for state in states if (r := observe(other, state)) is not None]
    assert {r.operation_id for r in emitted}.isdisjoint(r.operation_id for r in others)


@given(
    st.lists(
        st.tuples(
            st.sampled_from(KINDS),
            st.sampled_from(["committed", "failed", "uncertain", "release", "none"]),
            st.booleans(),
        ),
        min_size=1,
        max_size=50,
    )
)
@settings(max_examples=75, deadline=None)
def test_generated_write_state_matches_observed_history(events):
    owner = PersistenceHealth(KINDS)
    history = []
    for kind, outcome, retained in events:
        if outcome == "release":
            owner.release_failed_work(kind)
        else:
            owner.record(
                None if outcome == "none" else DurableWriteOutcome(kind, outcome, retained)
            )
        history.append((kind, outcome, retained))
        failures = [i for i, (_, o, _) in enumerate(history) if o in ("failed", "uncertain")]
        commits = [i for i, (_, o, _) in enumerate(history) if o == "committed"]
        uncommitted = bool(failures) and (not commits or max(failures) > max(commits))
        retained_failure = False
        for k in KINDS:
            attempts = [
                (i, o, r)
                for i, (key, o, r) in enumerate(history)
                if key == k and o in ("committed", "failed", "uncertain")
            ]
            releases = [i for i, (key, o, _) in enumerate(history) if key == k and o == "release"]
            if attempts:
                i, o, r = attempts[-1]
                if o != "committed" and r and (not releases or max(releases) < i):
                    retained_failure = True
        assert owner.write_failing is bool(uncommitted or retained_failure)
