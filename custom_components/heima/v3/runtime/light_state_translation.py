"""Frozen Initial-V3 light-state translation and delay permission."""

from dataclasses import dataclass
from typing import cast

from ..contracts.timing import Window
from .staging_error import StagingFailure

LIGHT_POWER_OFF_DELAY_PERMISSION = "light_state.power_off.room_vacancy_return_delay.v1"
SWITCH_POWER_OFF_DELAY_PERMISSION = "light_state.power_off.room_vacancy_return_delay.switch.v1"
LIGHT_POWER_OFF_SAFE_DIRECTION_RATIONALE = (
    "Turning a light off reduces its active output without increasing occupancy exposure."
)
LIGHT_STATE_ACTION_INTENT = "light_state"
ROOM_VACANCY_RETURN_DELAY = "room_vacancy_return_delay"
MAX_LIGHT_POWER_OFF_DELAY = Window(3600)


@dataclass(frozen=True, slots=True)
class LightStateTranslation:
    target_contract_id: str
    values: dict[str, bool]
    targeted_facets: tuple[str, ...]
    service: str
    expected_channel_state: dict[str, bool]
    actuation_adapter_id: str


_POWER_OFF_ENTRIES = {
    "ha_light_v1": (
        "light.turn_off",
        LIGHT_POWER_OFF_DELAY_PERMISSION,
    ),
    "ha_switch_v1": (
        "switch.turn_off",
        SWITCH_POWER_OFF_DELAY_PERMISSION,
    ),
}


def core_translation_pairs(action_intent: str) -> frozenset[tuple[str, str]]:
    """Return the channel and adapter pairs indexed by a core action intent."""
    if action_intent == LIGHT_STATE_ACTION_INTENT:
        return frozenset(("light", adapter_id) for adapter_id in _POWER_OFF_ENTRIES)
    return frozenset()


def _power_off_target(
    target_contract_id: str,
    targeted_facets: tuple[str, ...],
    target: dict[str, bool],
    expected_channel_state: dict[str, bool],
) -> bool:
    return (
        target_contract_id == "light_state_target_v1"
        and targeted_facets == ("power",)
        and target == {"power": False}
        and expected_channel_state == {"power": False}
    )


def light_safe_direction(translated: LightStateTranslation) -> bool:
    """Accept only the complete reviewed power-off target of this frozen translation."""
    entry = _POWER_OFF_ENTRIES.get(translated.actuation_adapter_id)
    if entry is None:
        return False
    return (
        _power_off_target(
            translated.target_contract_id,
            translated.targeted_facets,
            translated.values,
            translated.expected_channel_state,
        )
        and translated.service == entry[0]
    )


def compiled_light_variant(compiled: dict[str, object]) -> str:
    """Derive a member variant from an archived compiled target."""
    return (
        "safe_direction"
        if _power_off_target(
            cast(str, compiled["target_contract_id"]),
            tuple(cast(list[str] | tuple[str, ...], compiled["targeted_facets"])),
            cast(dict[str, bool], compiled["target"]),
            cast(dict[str, bool], compiled["expected_channel_state"]),
        )
        else "default"
    )


def translate_light_state(
    action_intent: str,
    channel_kind: str,
    actuation_adapter_id: str,
    power: bool,
) -> LightStateTranslation:
    """Compile one semantic intent without accepting a caller-supplied HA command."""
    if (channel_kind, actuation_adapter_id) not in core_translation_pairs(action_intent):
        raise StagingFailure(
            "unsupported",
            None,
            "No core translation for this intent, channel and adapter",
        )
    values = {"power": power}
    domain = _POWER_OFF_ENTRIES[actuation_adapter_id][0].partition(".")[0]
    return LightStateTranslation(
        "light_state_target_v1",
        values,
        ("power",),
        f"{domain}.turn_on" if power else f"{domain}.turn_off",
        values.copy(),
        actuation_adapter_id,
    )


def light_delay_permission(
    translated: LightStateTranslation, *, timing_path_id: str, maximum_seconds: float
) -> str:
    """Authorize only the reviewed power-off target for at most 60 minutes."""
    if timing_path_id != ROOM_VACANCY_RETURN_DELAY:
        raise StagingFailure("unsupported", "/timing_path_id", "Unknown light-state delay path")
    entry = _POWER_OFF_ENTRIES.get(translated.actuation_adapter_id)
    if (
        entry is None
        or not _power_off_target(
            translated.target_contract_id,
            translated.targeted_facets,
            translated.values,
            translated.expected_channel_state,
        )
        or translated.service != entry[0]
    ):
        raise StagingFailure(
            "unsupported", None, "Light delay permission applies only to power off"
        )
    if not 0 < maximum_seconds <= MAX_LIGHT_POWER_OFF_DELAY.seconds:
        raise StagingFailure(
            "out_of_range",
            "/maximum_delay_seconds",
            "Light delay maximum exceeds the core permission",
            {"min": 0, "max": 3600},
        )
    return entry[1]
