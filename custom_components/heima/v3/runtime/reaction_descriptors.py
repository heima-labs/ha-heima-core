"""Registered Initial-V3 Reaction descriptor versions."""

from copy import deepcopy
from dataclasses import dataclass

from ..contracts.fact_value_contract import FactValueContract
from .form_schema import ProducerRequirement, plain
from .light_state_translation import (
    LIGHT_STATE_ACTION_INTENT,
    ROOM_VACANCY_RETURN_DELAY,
    core_translation_pairs,
)


@dataclass(frozen=True, slots=True)
class RegisteredReactionDescriptor:
    reaction_descriptor_id: str
    version: str
    label_key: str
    requires_household_consent: bool
    authoring_modes: tuple[str, ...]
    direct_guard_contract: str
    permitted_direct_envelope: dict[str, object]
    legal_action_intents: tuple[str, ...]
    delay_timer_paths: dict[str, tuple[str, ...]]
    single_member_timing_paths: tuple[str, ...]
    max_actuation_members: int
    optional_direct_axes: tuple[dict[str, str], ...] = ()

    def admin_projection(self) -> dict[str, object]:
        return {
            "reaction_descriptor_id": self.reaction_descriptor_id,
            "version": self.version,
            "label_key": self.label_key,
            "requires_household_consent": self.requires_household_consent,
            "direct_guard_contract": self.direct_guard_contract,
            "permitted_direct_envelope": deepcopy(self.permitted_direct_envelope),
            "legal_action_intents": list(self.legal_action_intents),
            "member_channel_pairs": {
                intent: [
                    {"channel_kind": channel_kind, "actuation_adapter_id": adapter_id}
                    for channel_kind, adapter_id in sorted(core_translation_pairs(intent))
                ]
                for intent in self.legal_action_intents
            },
            "delay_timer_paths": {
                key: list(value) for key, value in self.delay_timer_paths.items()
            },
            "single_member_timing_paths": list(self.single_member_timing_paths),
            "max_actuation_members": self.max_actuation_members,
            "optional_direct_axes": [
                {
                    **axis,
                    "buckets": [
                        {
                            "kind": "boolean",
                            "value": value,
                            "label_key": f"when.{axis['slot_id']}.{str(value).lower()}",
                        }
                        for value in (True, False)
                    ],
                    "legal_subject_scopes": ["room"]
                    if axis["slot_id"] == "privacy"
                    else ["room", "zone", "casa"],
                    "producer_requirement": plain(
                        ProducerRequirement(
                            f"{axis['slot_id']}.active",
                            FactValueContract(kind="boolean"),
                            frozenset({"room"})
                            if axis["slot_id"] == "privacy"
                            else frozenset({"casa"}),
                            None,
                        )
                    ),
                }
                for axis in self.optional_direct_axes
            ],
        }


ROUTINE_ACTUATION_BUNDLE = RegisteredReactionDescriptor(
    "routine.actuation_bundle",
    "1",
    "reaction_descriptor.routine.actuation_bundle.label",
    True,
    ("admin_direct", "learner_proposal"),
    "routine.actuation_bundle.guards.v1",
    {
        "axes": [],
        "supported_cells": [{"axis_values": [], "support": None, "calibrated": None}],
    },
    (LIGHT_STATE_ACTION_INTENT,),
    {ROOM_VACANCY_RETURN_DELAY: ("elapsed_if_requalified",)},
    (ROOM_VACANCY_RETURN_DELAY,),
    8,
    (
        {"slot_id": "quiet_hours", "partition_id": "boolean.v1", "value_kind": "categorical"},
        {"slot_id": "privacy", "partition_id": "boolean.v1", "value_kind": "categorical"},
    ),
)

REGISTERED_REACTION_DESCRIPTORS = (ROUTINE_ACTUATION_BUNDLE,)
