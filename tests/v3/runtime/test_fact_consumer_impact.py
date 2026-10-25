"""Layer-0 impact classification for an exact declared fact binding."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.fact_consumer_impact import (
    FactConsumerBinding,
    ProducerValueSignature,
    classify_fact_consumer_binding,
)

SOURCE = ("household.planned_absence", Location("casa"))
SCHEMA_V1 = FactValueContract("structured", schema_id="household.planned_absence.v1")
SCHEMA_V2 = FactValueContract("structured", schema_id="household.planned_absence.v2")
BINDING = FactConsumerBinding("layer5", "plan.absence", SOURCE, SCHEMA_V1)
ACTIVE = ProducerValueSignature(SCHEMA_V1, "execution-v1")


@pytest.mark.parametrize(
    ("candidate", "classification", "cause"),
    [
        (ACTIVE, None, None),
        (
            ProducerValueSignature(SCHEMA_V1, "execution-v2"),
            "semantic_only",
            "execution semantic changed",
        ),
        (ProducerValueSignature(SCHEMA_V2, "execution-v1"), "breaking", "value contract changed"),
        (ProducerValueSignature(SCHEMA_V2, "execution-v2"), "breaking", "value contract changed"),
        (None, "breaking", "producer missing"),
    ],
)
def test_contract_and_semantic_impact_decision_table(candidate, classification, cause):
    entry = classify_fact_consumer_binding(BINDING, ACTIVE, candidate)
    if classification is None:
        assert entry is None
    else:
        assert entry is not None
        assert (entry.layer, entry.consumer_id, entry.classification) == (
            "layer5",
            "plan.absence",
            classification,
        )
        assert cause in entry.cause


def test_binding_rejects_inconsistent_active_contract_and_bad_signatures():
    with pytest.raises(ValueError, match="active contract"):
        classify_fact_consumer_binding(
            BINDING, ProducerValueSignature(SCHEMA_V2, "execution-v1"), ACTIVE
        )
    with pytest.raises(ValueError, match="fingerprint"):
        ProducerValueSignature(SCHEMA_V1, "")


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (FactValueContract("boolean"), FactValueContract("numeric", canonical_unit="°C")),
        (
            FactValueContract("numeric", canonical_unit="°C"),
            FactValueContract("numeric", canonical_unit="%"),
        ),
        (
            FactValueContract("categorical", vocabulary=("away", "home")),
            FactValueContract("categorical", vocabulary=("home",)),
        ),
    ],
)
def test_type_unit_and_vocabulary_changes_break_consumers(old, new):
    binding = FactConsumerBinding("layer4", "resolver.home", SOURCE, old)
    entry = classify_fact_consumer_binding(
        binding,
        ProducerValueSignature(old, "same"),
        ProducerValueSignature(new, "same"),
    )
    assert entry is not None and entry.classification == "breaking"


@pytest.mark.parametrize(
    "source",
    [(), ("", Location("casa")), ("valid", "casa"), ("valid", Location("casa"), 1)],
)
def test_binding_rejects_non_exact_source_claim(source):
    with pytest.raises(ValueError, match="exact source"):
        FactConsumerBinding("layer5", "plan.absence", source, SCHEMA_V1)


@settings(max_examples=25, derandomize=True)
@given(st.text(alphabet="abc012", min_size=1, max_size=12))
def test_property_exact_execution_fingerprint_controls_semantic_impact(fingerprint):
    candidate = ProducerValueSignature(SCHEMA_V1, fingerprint)
    entry = classify_fact_consumer_binding(BINDING, ACTIVE, candidate)
    assert (entry is None) == (fingerprint == ACTIVE.execution_fingerprint)
    if entry is not None:
        assert entry.classification == "semantic_only"
