"""Apply the frozen learning type's SampleBinding family rules."""

from collections.abc import Callable
from dataclasses import dataclass

from ..contracts.canonical_json import canonical_json_bytes
from .learning_sample_binding_shape import NoOutcome, StagedSampleBindingShape


@dataclass(frozen=True, slots=True)
class RegisteredBindingValidator:
    """One trusted core learning type's binding gate, supplied by its registry."""

    kind_id: str
    version: int
    permits_no_outcome: bool
    publishes_live: bool
    validate_binding: Callable[[StagedSampleBindingShape], None]

    def __post_init__(self) -> None:
        if type(self.kind_id) is not str or not self.kind_id:
            raise ValueError("Learning type needs a kind id")
        canonical_json_bytes(self.kind_id)
        if type(self.version) is not int or self.version < 1:
            raise ValueError("Learning type needs a positive version")
        if type(self.permits_no_outcome) is not bool or type(self.publishes_live) is not bool:
            raise TypeError("Learning type binding flags must be booleans")
        if not callable(self.validate_binding):
            raise TypeError("Learning type needs a pure binding validator")


@dataclass(frozen=True, slots=True, init=False)
class FamilyCheckedSampleBinding:
    binding: StagedSampleBindingShape
    kind_id: str
    kind_version: int

    def __init__(self) -> None:
        raise TypeError("Check a SampleBinding against a registered learning type")


def check_sample_binding_family(
    binding: StagedSampleBindingShape, registered: RegisteredBindingValidator
) -> FamilyCheckedSampleBinding:
    """Run the type gate; retention and full learner admission remain separate."""
    if type(binding) is not StagedSampleBindingShape:
        raise TypeError("Family check needs an assembled SampleBinding shape")
    if type(registered) is not RegisteredBindingValidator:
        raise TypeError("Family check needs a registered core binding validator")
    RegisteredBindingValidator.__post_init__(registered)
    if type(binding.outcome) is NoOutcome and not registered.permits_no_outcome:
        raise ValueError("Learning family does not permit NoOutcome")
    if registered.publishes_live and binding.usage != "runtime_resolvable":
        raise ValueError("Live learning family needs runtime_resolvable binding")
    registered.validate_binding(binding)
    result = object.__new__(FamilyCheckedSampleBinding)
    object.__setattr__(result, "binding", binding)
    object.__setattr__(result, "kind_id", registered.kind_id)
    object.__setattr__(result, "kind_version", registered.version)
    return result
