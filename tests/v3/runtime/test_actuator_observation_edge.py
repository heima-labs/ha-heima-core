"""Contract checks for process-local normalized channel observations."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.runtime.actuator_observation_edge import (
    ActuatorObservationEdgeNormalizer,
    CanonicalChannelObservation,
    VerifiedObservationOrigin,
)

NOW = EvidenceInstant("2026-10-26T12:00:00.000000+00:00")
LATER = EvidenceInstant("2026-10-26T12:00:01.000000+00:00")
FACETS = (("power", "false"),)
CHANGED = (("power", "true"),)


def _observation(facets: tuple[tuple[str, str], ...], when: EvidenceInstant = NOW):
    return CanonicalChannelObservation("lamp", "main", facets, when)


def test_baseline_duplicate_and_changed_edge_share_one_process_epoch() -> None:
    normalizer = ActuatorObservationEdgeNormalizer()
    assert (
        normalizer.observe(_observation(FACETS), VerifiedObservationOrigin("unknown", "none"))
        is None
    )
    assert (
        normalizer.observe(
            _observation(FACETS, LATER), VerifiedObservationOrigin("unknown", "none")
        )
        is None
    )
    edge = normalizer.observe(
        _observation(CHANGED, LATER),
        VerifiedObservationOrigin("manual", "direct_authenticated_command"),
    )
    assert edge is not None
    assert edge.revision == 1
    assert edge.changed_facets == ("power",)
    assert edge.observed_facets == CHANGED
    assert edge.when == LATER
    assert edge.origin == "manual"
    assert edge.origin_proof == "direct_authenticated_command"
    assert len(edge.edge_id) == 32
    assert (
        normalizer.observe(
            _observation(CHANGED, LATER),
            VerifiedObservationOrigin("manual", "direct_authenticated_command"),
        )
        is None
    )


def test_availability_gap_starts_fresh_baseline_without_edge() -> None:
    normalizer = ActuatorObservationEdgeNormalizer()
    normalizer.observe(_observation(FACETS), VerifiedObservationOrigin("unknown", "none"))
    before = normalizer.observe(_observation(CHANGED), VerifiedObservationOrigin("unknown", "none"))
    assert before is not None
    normalizer.mark_unavailable("lamp", "main")
    assert (
        normalizer.observe(_observation(FACETS), VerifiedObservationOrigin("unknown", "none"))
        is None
    )
    after = normalizer.observe(_observation(CHANGED), VerifiedObservationOrigin("unknown", "none"))
    assert after is not None
    assert after.epoch_id != before.epoch_id
    assert after.revision == 1
    assert after.edge_id != before.edge_id


def test_channels_have_independent_epoch_revision_and_edge_identity() -> None:
    normalizer = ActuatorObservationEdgeNormalizer()
    for channel in ("main", "accent"):
        normalizer.observe(
            CanonicalChannelObservation("lamp", channel, FACETS, NOW),
            VerifiedObservationOrigin("unknown", "none"),
        )
    main = normalizer.observe(_observation(CHANGED), VerifiedObservationOrigin("unknown", "none"))
    accent = normalizer.observe(
        CanonicalChannelObservation("lamp", "accent", CHANGED, NOW),
        VerifiedObservationOrigin("unknown", "none"),
    )
    assert main is not None and accent is not None
    assert main.epoch_id != accent.epoch_id
    assert main.edge_id != accent.edge_id
    assert main.revision == accent.revision == 1


@pytest.mark.parametrize(
    ("origin", "proof"),
    [
        ("invented", "none"),
        ("manual", "none"),
        ("manual", "automation_execution"),
        ("external_automation", "none"),
        ("external_integration", "direct_authenticated_command"),
        ("unknown", "approved_physical_control"),
        ("heima", "direct_authenticated_command"),
    ],
)
def test_origin_requires_corresponding_closed_proof(origin: str, proof: str) -> None:
    with pytest.raises(ValueError):
        VerifiedObservationOrigin(origin, proof)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "facets",
    [
        (),
        (("power", "true"), ("power", "false")),
        (("power", "true"), ("mode", '"on"')),
        (("bad-key", "true"),),
        (("power", "True"),),
        (("power", "{}"),),
    ],
)
def test_rejects_incomplete_or_noncanonical_facet_snapshot(
    facets: tuple[tuple[str, str], ...],
) -> None:
    with pytest.raises((TypeError, ValueError)):
        _observation(facets)


def test_changed_facet_set_is_exact_and_sorted() -> None:
    normalizer = ActuatorObservationEdgeNormalizer()
    origin = VerifiedObservationOrigin("unknown", "none")
    normalizer.observe(_observation((("mode", '"off"'), ("power", "false"))), origin)
    edge = normalizer.observe(_observation((("mode", '"heat"'), ("power", "true"))), origin)
    assert edge is not None
    assert edge.changed_facets == ("mode", "power")


def test_facet_key_byte_boundary_is_inclusive_at_sixty_four() -> None:
    assert _observation((("a" * 64, "true"),)).observed_facets == (("a" * 64, "true"),)
    with pytest.raises(ValueError, match="key or value"):
        _observation((("a" * 65, "true"),))


@pytest.mark.parametrize(
    ("origin", "proof"),
    [
        ("heima", "none"),
        ("manual", "direct_authenticated_command"),
        ("manual", "approved_physical_control"),
        ("external_automation", "automation_execution"),
        ("external_integration", "integration_link"),
        ("unknown", "none"),
    ],
)
def test_closed_origin_proof_pairs_are_representable(origin: str, proof: str) -> None:
    assert VerifiedObservationOrigin(origin, proof).proof == proof  # type: ignore[arg-type]


@given(st.lists(st.booleans(), min_size=1, max_size=30))
def test_only_changes_generate_edges_and_revision_is_strict(bits: list[bool]) -> None:
    normalizer = ActuatorObservationEdgeNormalizer()
    origin = VerifiedObservationOrigin("unknown", "none")
    actual = []
    for bit in bits:
        edge = normalizer.observe(_observation((("power", "true" if bit else "false"),)), origin)
        if edge is not None:
            actual.append(edge)
    assert len(actual) == sum(a != b for a, b in zip(bits, bits[1:]))
    assert [edge.revision for edge in actual] == list(range(1, len(actual) + 1))
    assert len({edge.edge_id for edge in actual}) == len(actual)
