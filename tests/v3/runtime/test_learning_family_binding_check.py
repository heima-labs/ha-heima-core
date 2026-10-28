"""The registered learning type gates binding outcome and live usage."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.learning_family_binding_check import (
    FamilyCheckedSampleBinding,
    RegisteredBindingValidator,
    check_sample_binding_family,
)
from custom_components.heima.v3.runtime.learning_sample_binding_shape import NoOutcome
from tests.v3.runtime.test_learning_sample_binding_shape import _assemble


def _registered(*, no_outcome=False, live=False, validate=None):
    return RegisteredBindingValidator(
        "learning.test", 2, no_outcome, live, validate or (lambda _binding: None)
    )


@pytest.mark.parametrize(
    "no_outcome,permits,live,usage,accepts",
    [
        (False, False, False, "analysis_only", True),
        (True, False, False, "analysis_only", False),
        (True, True, False, "analysis_only", True),
        (False, False, True, "analysis_only", False),
        (False, False, True, "runtime_resolvable", True),
        (True, True, True, "runtime_resolvable", True),
    ],
)
def test_family_gate_decision_table(no_outcome, permits, live, usage, accepts):
    binding = _assemble(outcome=NoOutcome() if no_outcome else _assemble().outcome, usage=usage)
    registered = _registered(no_outcome=permits, live=live)
    if not accepts:
        with pytest.raises(ValueError):
            check_sample_binding_family(binding, registered)
    else:
        checked = check_sample_binding_family(binding, registered)
        assert checked.binding is binding
        assert (checked.kind_id, checked.kind_version) == ("learning.test", 2)


def test_family_validator_rejection_prevents_checked_binding():
    def reject(_binding):
        raise ValueError("family feature schema mismatch")

    with pytest.raises(ValueError, match="feature schema mismatch"):
        check_sample_binding_family(_assemble(), _registered(validate=reject))


@settings(max_examples=16)
@given(no_outcome=st.booleans(), permits=st.booleans(), live=st.booleans(), runtime=st.booleans())
def test_property_family_gate_conditions_are_independent(no_outcome, permits, live, runtime):
    binding = _assemble(
        outcome=NoOutcome() if no_outcome else _assemble().outcome,
        usage="runtime_resolvable" if runtime else "analysis_only",
    )
    registered = _registered(no_outcome=permits, live=live)
    if (no_outcome and not permits) or (live and not runtime):
        with pytest.raises(ValueError):
            check_sample_binding_family(binding, registered)
    else:
        assert check_sample_binding_family(binding, registered).binding is binding


def test_family_checked_binding_is_sealed_and_invalid_registry_rejects():
    with pytest.raises(TypeError):
        FamilyCheckedSampleBinding()
    with pytest.raises(ValueError, match="positive version"):
        _registered().__class__("learning.test", 0, False, False, lambda _binding: None)
    with pytest.raises(TypeError, match="registered core"):
        check_sample_binding_family(_assemble(), object())
