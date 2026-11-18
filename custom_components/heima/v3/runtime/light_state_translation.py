"""Frozen Initial-V3 light-state translation and delay permission."""

from dataclasses import dataclass
from typing import cast

from ..contracts.timing import Window
from .staging_error import StagingFailure

LIGHT_POWER_OFF_DELAY_PERMISSION = "light_state.power_off.room_vacancy_return_delay.v1"
LIGHT_POWER_OFF_SAFE_DIRECTION = "light_state.power_off.safe_direction.v1"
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


def light_safe_direction(translated: LightStateTranslation) -> bool:
    """Accept only the complete reviewed power-off target of this frozen translation."""
    return (
        translated.target_contract_id == "light_state_target_v1"
        and translated.targeted_facets == ("power",)
        and translated.values == {"power": False}
        and translated.expected_channel_state == {"power": False}
        and translated.service == "light.turn_off"
    )


def compiled_light_variant(compiled: dict[str, object]) -> str:
    """Derive a member variant from the archived compiled target, without changing its shape."""
    values = cast(dict[str, bool], compiled["target"])
    translated = LightStateTranslation(
        cast(str, compiled["target_contract_id"]),
        values,
        tuple(cast(list[str] | tuple[str, ...], compiled["targeted_facets"])),
        "light.turn_off",
        cast(dict[str, bool], compiled["expected_channel_state"]),
    )
    return "safe_direction" if light_safe_direction(translated) else "default"


def translate_light_state(
    action_intent: str,
    channel_kind: str,
    actuation_adapter_id: str,
    power: bool,
) -> LightStateTranslation:
    """Compile one semantic intent without accepting a caller-supplied HA command."""
    if (action_intent, channel_kind, actuation_adapter_id) != (
        LIGHT_STATE_ACTION_INTENT,
        "light",
        "ha_light_v1",
    ):
        raise StagingFailure(
            "unsupported", None, "No core translation for this intent, channel and adapter"
        )
    values = {"power": power}
    return LightStateTranslation(
        "light_state_target_v1",
        values,
        ("power",),
        "light.turn_on" if power else "light.turn_off",
        values.copy(),
    )


def light_delay_permission(
    translated: LightStateTranslation, *, timing_path_id: str, maximum_seconds: float
) -> str:
    """Authorize only the reviewed power-off target for at most 60 minutes."""
    if timing_path_id != ROOM_VACANCY_RETURN_DELAY:
        raise StagingFailure("unsupported", "/timing_path_id", "Unknown light-state delay path")
    if (
        translated.target_contract_id != "light_state_target_v1"
        or translated.targeted_facets != ("power",)
        or translated.values != {"power": False}
        or translated.expected_channel_state != {"power": False}
        or translated.service != "light.turn_off"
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
    return LIGHT_POWER_OFF_DELAY_PERMISSION
