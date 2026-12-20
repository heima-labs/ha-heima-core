"""Registered Initial-V3 Reaction descriptor versions."""

from copy import deepcopy
from dataclasses import dataclass

from ..contracts.fact_value_contract import FactValueContract
from .form_schema import ProducerRequirement, plain
from .light_state_translation import (
    LIGHT_STATE_ACTION_INTENT,
    ROOM_VACANCY_RETURN_DELAY,
    core_translation_pairs,
    light_safe_direction,
    translate_light_state,
)
from .reaction_guard_capabilities import (
    ROUTINE_PERMITTED_CAPABILITIES,
    routine_required_capabilities,
)


@dataclass(frozen=True, slots=True)
class ReactionGuardCapabilityRef:
    capability_id: str
    version: str


@dataclass(frozen=True, slots=True)
class GoalPresetMember:
    action_intent: str
    parameters: dict[str, object]


@dataclass(frozen=True, slots=True)
class GoalPreset:
    preset_id: str
    trigger: dict[str, object]
    members: tuple[GoalPresetMember, ...]
    guard_capabilities: frozenset[ReactionGuardCapabilityRef]


def preset_member_variant(member: GoalPresetMember) -> str:
    """Use the registered light translation to classify a preset member."""
    variants = {
        "safe_direction"
        if light_safe_direction(
            translate_light_state(
                member.action_intent, channel, adapter, member.parameters["power"] is True
            )
        )
        else "default"
        for channel, adapter in core_translation_pairs(member.action_intent)
    }
    if len(variants) != 1:
        raise ValueError("Goal preset member variants differ by channel")
    return variants.pop()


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
    goal_presets: tuple[GoalPreset, ...] = ()

    def __post_init__(self) -> None:
        ids = tuple(preset.preset_id for preset in self.goal_presets)
        if ids != tuple(sorted(set(ids))):
            raise ValueError("Goal presets need unique ids in canonical order")
        for preset in self.goal_presets:
            intents = tuple(member.action_intent for member in preset.members)
            if not intents:
                raise ValueError("Goal preset bundle is empty")
            if len(intents) > self.max_actuation_members:
                raise ValueError("Goal preset bundle size is invalid")
            if len(set(intents)) != len(intents):
                raise ValueError("Goal preset intents must be unique and legal")
            if any(intent not in self.legal_action_intents for intent in intents):
                raise ValueError("Goal preset intent is illegal")
            if preset.trigger.keys() != {"kind", "fact_type", "from_value", "to_value"}:
                raise ValueError("Goal preset trigger is invalid")
            if preset.trigger["kind"] != "state_transition":
                raise ValueError("Goal preset trigger is invalid")
            if preset.trigger["fact_type"] != "occupancy":
                raise ValueError("Goal preset trigger is invalid")
            if (preset.trigger["from_value"], preset.trigger["to_value"]) not in (
                ("absent", "present"),
                ("present", "absent"),
            ):
                raise ValueError("Goal preset trigger is invalid")
            for member in preset.members:
                if member.parameters.keys() != {"power"}:
                    raise ValueError("Goal preset member parameters are invalid")
                if not isinstance(member.parameters["power"], bool):
                    raise ValueError("Goal preset member parameters are invalid")
                if not core_translation_pairs(member.action_intent):
                    raise ValueError("Goal preset member parameters are invalid")
                preset_member_variant(member)
            required = routine_required_capabilities(
                tuple(preset_member_variant(member) for member in preset.members)
            )
            for ref in preset.guard_capabilities:
                if ref.version != "1":
                    raise ValueError("Goal preset guard version is invalid")
                if ref.capability_id not in ROUTINE_PERMITTED_CAPABILITIES:
                    raise ValueError("Goal preset guard capability is invalid")
                if ref.capability_id in required:
                    raise ValueError("Goal preset guard capability is already required")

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
    (
        GoalPreset(
            "room_entry_light",
            {
                "kind": "state_transition",
                "fact_type": "occupancy",
                "from_value": "absent",
                "to_value": "present",
            },
            (GoalPresetMember(LIGHT_STATE_ACTION_INTENT, {"power": True}),),
            frozenset({ReactionGuardCapabilityRef("ambient_dark", "1")}),
        ),
        GoalPreset(
            "room_vacancy_off",
            {
                "kind": "state_transition",
                "fact_type": "occupancy",
                "from_value": "present",
                "to_value": "absent",
            },
            (GoalPresetMember(LIGHT_STATE_ACTION_INTENT, {"power": False}),),
            frozenset(),
        ),
    ),
)

REGISTERED_REACTION_DESCRIPTORS = (ROUTINE_ACTUATION_BUNDLE,)
