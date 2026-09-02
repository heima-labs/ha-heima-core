"""Tests for HeimaEngine._rebuild_configured_reactions()."""

from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from custom_components.heima.runtime.engine import HeimaEngine
from custom_components.heima.runtime.reactions import (
    builtin_reaction_plugin_descriptors,
    create_builtin_reaction_plugin_registry,
    normalize_reaction_options_payload,
)
from custom_components.heima.runtime.reactions.alarm_policy import AlarmStateActionReaction
from custom_components.heima.runtime.reactions.context_conditioned_lighting import (
    ContextConditionedLightingReaction,
)
from custom_components.heima.runtime.reactions.heating import (
    HeatingEcoReaction,
    HeatingPreferenceReaction,
)
from custom_components.heima.runtime.reactions.presence import PresencePatternReaction
from custom_components.heima.runtime.reactions.scheduled_routine import (
    ScheduledRoutineReaction,
    present_scheduled_routine_label,
)
from custom_components.heima.runtime.reactions.security_presence_simulation import (
    VacationPresenceSimulationReaction,
)
from custom_components.heima.runtime.reactions.signal_assist import (
    RoomSignalAssistReaction,
    build_room_cooling_assist_reaction,
    build_room_signal_assist_reaction,
    normalize_room_signal_assist_config,
)
from custom_components.heima.runtime.reactions.smart_lighting_assist import (
    RoomSmartLightingAssistReaction,
)
from custom_components.heima.runtime.snapshot import DecisionSnapshot

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_engine(options: dict | None = None) -> HeimaEngine:
    hass = MagicMock()
    hass.states.get.return_value = None
    entry = MagicMock()
    entry.options = options or {}
    entry.entry_id = "test_entry"

    engine = HeimaEngine.__new__(HeimaEngine)
    engine._hass = hass
    engine._entry = entry
    engine._reactions = []
    engine._muted_reactions = set()
    engine._configured_reaction_ids = set()
    engine._reaction_plugin_registry = create_builtin_reaction_plugin_registry()
    engine._events_domain = MagicMock()
    return engine


def _presence_cfg(
    weekday: int = 0,
    median_arrival_min: int = 480,
    **kwargs,
) -> dict:
    return {
        "reaction_type": "presence_preheat",
        "reaction_class": "PresencePatternReaction",
        "weekday": weekday,
        "median_arrival_min": median_arrival_min,
        "window_half_min": kwargs.get("window_half_min", 15),
        "pre_condition_min": kwargs.get("pre_condition_min", 20),
        "min_arrivals": kwargs.get("min_arrivals", 5),
        "steps": kwargs.get("steps", []),
    }


class _FakeState:
    def __init__(self, state: str, attributes: dict | None = None) -> None:
        self.state = state
        self.attributes = dict(attributes or {})


def _heating_options(configured: dict[str, dict]) -> dict:
    return {
        "heating": {"climate_entity": "climate.test_heating"},
        "reactions": {"configured": configured},
    }


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_no_configured_entries_noop():
    engine = _make_engine()
    engine._rebuild_configured_reactions()
    assert engine._reactions == []
    assert engine._configured_reaction_ids == set()


def test_builtin_reaction_plugin_registry_exposes_current_rebuildable_plugins():
    registry = create_builtin_reaction_plugin_registry()

    assert {descriptor.reaction_type for descriptor in registry.descriptors()} == {
        "presence_preheat",
        "context_conditioned_lighting_scene",
        "heating_preference",
        "heating_eco",
        "room_signal_assist",
        "room_cooling_assist",
        "room_air_quality_assist",
        "room_smart_lighting_assist",
        "room_vacancy_lighting_off",
        "scheduled_routine",
        "alarm_state_action",
        "vacation_presence_simulation",
    }
    assert registry.builder_for("room_signal_assist") is not None
    assert registry.builder_for("MissingReaction") is None


def test_builtin_reaction_plugin_descriptors_expose_minimal_metadata():
    descriptors = builtin_reaction_plugin_descriptors()

    assert [d.reaction_type for d in descriptors] == [
        "presence_preheat",
        "context_conditioned_lighting_scene",
        "heating_preference",
        "heating_eco",
        "room_signal_assist",
        "room_cooling_assist",
        "room_air_quality_assist",
        "room_smart_lighting_assist",
        "room_vacancy_lighting_off",
        "scheduled_routine",
        "alarm_state_action",
        "vacation_presence_simulation",
    ]
    by_type = {descriptor.reaction_type: descriptor for descriptor in descriptors}
    assert by_type["vacation_presence_simulation"].supported_config_contracts == (
        "vacation_presence_simulation",
    )
    assert by_type["vacation_presence_simulation"].supports_normalizer is False
    assert by_type["alarm_state_action"].supported_config_contracts == ("alarm_state_action",)
    assert by_type["alarm_state_action"].supports_normalizer is True
    assert by_type["scheduled_routine"].supported_config_contracts == ("scheduled_routine",)
    assert by_type["scheduled_routine"].supports_normalizer is True
    assert by_type["room_smart_lighting_assist"].supported_config_contracts == (
        "room_smart_lighting_assist",
    )
    assert by_type["room_smart_lighting_assist"].supports_normalizer is False
    assert by_type["room_air_quality_assist"].supported_config_contracts == (
        "room_air_quality_assist",
    )
    assert by_type["room_air_quality_assist"].supports_normalizer is True
    assert by_type["room_cooling_assist"].supported_config_contracts == ("room_cooling_assist",)
    assert by_type["room_cooling_assist"].supports_normalizer is True
    assert by_type["room_signal_assist"].supported_config_contracts == ("room_signal_assist",)
    assert by_type["room_signal_assist"].supports_normalizer is True
    assert descriptors[1].supported_config_contracts == ("context_conditioned_lighting_scene",)
    assert descriptors[1].supports_normalizer is False


def test_presence_reaction_built_and_registered():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "proposal-abc": _presence_cfg(weekday=1, median_arrival_min=480),
                }
            }
        }
    )
    engine._rebuild_configured_reactions()

    assert len(engine._reactions) == 1
    r = engine._reactions[0]
    assert isinstance(r, PresencePatternReaction)
    assert r.reaction_id == "proposal-abc"
    assert "proposal-abc" in engine._configured_reaction_ids


def test_removed_contextual_lighting_reaction_emits_config_error():
    engine = _make_engine(
        options={
            "rooms": [
                {
                    "room_id": "studio",
                    "signals": [
                        {
                            "signal_name": "room_lux",
                            "buckets": [
                                {"label": "dark"},
                                {"label": "dim"},
                                {"label": "ok"},
                                {"label": "bright"},
                            ],
                        }
                    ],
                }
            ],
            "reactions": {
                "configured": {
                    "contextual-1": {
                        "reaction_type": "room_contextual_lighting_assist",
                        "room_id": "studio",
                        "primary_signal_name": "room_lux",
                        "primary_signal_entities": ["sensor.studio_lux"],
                        "primary_bucket": "ok",
                        "primary_bucket_match_mode": "lte",
                        "profiles": {
                            "day_generic": {
                                "entity_steps": [{"entity_id": "light.studio_main", "action": "on"}]
                            }
                        },
                        "rules": [],
                        "default_profile": "day_generic",
                    }
                }
            },
        }
    )

    engine._rebuild_configured_reactions()

    assert engine._reactions == []
    assert "contextual-1" not in engine._configured_reaction_ids
    event = engine._events_domain.queue_event.call_args.args[0]
    assert event.type == "system.config_error"
    assert event.context["reaction_type"] == "room_contextual_lighting_assist"


def test_context_conditioned_lighting_reaction_built_and_registered():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "context-scene-1": {
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "studio",
                        "weekday": 1,
                        "scheduled_min": 1200,
                        "window_half_min": 10,
                        "context_conditions": [
                            {
                                "signal_name": "projector_context",
                                "state_in": ["active"],
                            }
                        ],
                        "entity_steps": [{"entity_id": "light.studio_spot", "action": "on"}],
                    }
                }
            }
        }
    )

    engine._rebuild_configured_reactions()

    assert len(engine._reactions) == 1
    assert isinstance(engine._reactions[0], ContextConditionedLightingReaction)
    assert engine._reactions[0].reaction_id == "context-scene-1"
    assert "context-scene-1" in engine._configured_reaction_ids


def test_scheduled_routine_reaction_built_and_registered():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "routine-1": {
                        "reaction_type": "scheduled_routine",
                        "weekday": 1,
                        "scheduled_min": 1200,
                        "window_half_min": 0,
                        "house_state_in": ["vacation"],
                        "skip_if_anyone_home": True,
                        "routine_kind": "script",
                        "target_entities": ["script.evening_routine"],
                    }
                }
            }
        }
    )

    engine._rebuild_configured_reactions()

    assert len(engine._reactions) == 1
    assert isinstance(engine._reactions[0], ScheduledRoutineReaction)
    assert engine._reactions[0].reaction_id == "routine-1"
    assert engine._reactions[0].diagnostics()["house_state_in"] == ["vacation"]
    assert engine._reactions[0].diagnostics()["skip_if_anyone_home"] is True
    assert "routine-1" in engine._configured_reaction_ids


def test_alarm_state_action_reaction_built_and_registered():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "alarm-away-lights-off": {
                        "reaction_type": "alarm_state_action",
                        "alarm_states": ["armed_away"],
                        "steps": [
                            {
                                "domain": "light",
                                "target": "light.living_room",
                                "action": "light.turn_off",
                                "params": {"entity_id": "light.living_room"},
                            }
                        ],
                    }
                }
            }
        }
    )

    engine._rebuild_configured_reactions()

    assert len(engine._reactions) == 1
    assert isinstance(engine._reactions[0], AlarmStateActionReaction)
    assert engine._reactions[0].reaction_id == "alarm-away-lights-off"
    assert engine._reactions[0].diagnostics()["alarm_states"] == ["armed_away"]
    assert "alarm-away-lights-off" in engine._configured_reaction_ids


def test_normalize_reaction_options_payload_normalizes_scheduled_routine_targets_into_steps():
    options = {
        "reactions": {
            "configured": {
                "routine-1": {
                    "reaction_class": "ScheduledRoutineReaction",
                    "weekday": 5,
                    "scheduled_min": 1320,
                    "routine_kind": "scene",
                    "target_entities": ["scene.movie_time", "**REDACTED**"],
                    "house_state_in": ["vacation", "vacation"],
                    "skip_if_anyone_home": True,
                }
            }
        }
    }

    normalized, changed = normalize_reaction_options_payload(options)

    assert changed is True
    cfg = normalized["reactions"]["configured"]["routine-1"]
    assert cfg["reaction_type"] == "scheduled_routine"
    assert cfg["target_entities"] == ["scene.movie_time"]
    assert cfg["house_state_in"] == ["vacation"]
    assert cfg["skip_if_anyone_home"] is True
    assert cfg["steps"] == [
        {
            "domain": "scene",
            "target": "scene.movie_time",
            "action": "scene.turn_on",
            "params": {"entity_id": "scene.movie_time"},
        }
    ]
    assert (
        present_scheduled_routine_label("routine-1", cfg, {})
        == "Routine Saturday ~22:00 · scene.movie_time"
    )


def test_normalize_reaction_options_payload_normalizes_alarm_state_action_steps():
    options = {
        "reactions": {
            "configured": {
                "alarm-1": {
                    "reaction_type": "alarm_state_action",
                    "alarm_states": ["armed_away", "invalid"],
                    "steps": [
                        {
                            "target": "climate.living_room",
                            "action": "climate.set_hvac_mode",
                            "params": {"hvac_mode": "off"},
                        },
                        {
                            "target": "climate.bad",
                            "action": "climate.turn_off",
                        },
                    ],
                }
            }
        }
    }

    normalized, changed = normalize_reaction_options_payload(options)

    assert changed is True
    cfg = normalized["reactions"]["configured"]["alarm-1"]
    assert cfg == {
        "reaction_type": "alarm_state_action",
        "alarm_states": ["armed_away"],
        "steps": [
            {
                "domain": "climate",
                "target": "climate.living_room",
                "action": "climate.set_hvac_mode",
                "params": {"hvac_mode": "off", "entity_id": "climate.living_room"},
                "recovery_policy": "block",
            }
        ],
        "skip_house_states": [],
        "only_house_states": [],
    }


def test_normalize_reaction_options_payload_preserves_alarm_state_action_envelope():
    options = {
        "reactions": {
            "configured": {
                "alarm-1": {
                    "reaction_type": "alarm_state_action",
                    "enabled": False,
                    "origin": "admin_authored",
                    "author_kind": "admin",
                    "source_proposal_id": "proposal-1",
                    "source_proposal_identity_key": "camera:interna",
                    "created_at": "2026-07-01T10:00:00+00:00",
                    "admin_authored_template_id": "security.camera_privacy_policy",
                    "source_template_id": "security.camera_privacy_policy",
                    "source_request": "template:security.camera_privacy_policy",
                    "camera_privacy_policy": {
                        "camera_source_id": "interna",
                        "privacy_entity": "switch.interna_privacy",
                        "house_filter_mode": "except",
                        "house_states": ["guest"],
                        "privacy_action": "turn_off",
                    },
                    "unknown_editor_field": "drop-me",
                    "alarm_states": ["armed_night"],
                    "steps": [
                        {
                            "target": "switch.interna_privacy",
                            "action": "switch.turn_off",
                        },
                    ],
                }
            },
            "labels": {"alarm-1": "Corridoio privacy"},
            "muted": ["alarm-1"],
        }
    }

    normalized, changed = normalize_reaction_options_payload(options)

    assert changed is True
    cfg = normalized["reactions"]["configured"]["alarm-1"]
    assert cfg["enabled"] is False
    assert cfg["origin"] == "admin_authored"
    assert cfg["author_kind"] == "admin"
    assert cfg["source_proposal_id"] == "proposal-1"
    assert cfg["source_proposal_identity_key"] == "camera:interna"
    assert cfg["created_at"] == "2026-07-01T10:00:00+00:00"
    assert cfg["admin_authored_template_id"] == "security.camera_privacy_policy"
    assert cfg["source_template_id"] == "security.camera_privacy_policy"
    assert cfg["source_request"] == "template:security.camera_privacy_policy"
    assert cfg["camera_privacy_policy"]["camera_source_id"] == "interna"
    assert cfg["steps"] == [
        {
            "domain": "switch",
            "target": "switch.interna_privacy",
            "action": "switch.turn_off",
            "params": {"entity_id": "switch.interna_privacy"},
            "recovery_policy": "allow_when_inputs_stable",
        }
    ]
    assert "unknown_editor_field" not in cfg
    assert normalized["reactions"]["labels"] == {"alarm-1": "Corridoio privacy"}
    assert normalized["reactions"]["muted"] == ["alarm-1"]


def test_disabled_alarm_state_action_stays_disabled_after_options_normalization():
    options = {
        "reactions": {
            "configured": {
                "alarm-1": {
                    "reaction_type": "alarm_state_action",
                    "enabled": False,
                    "alarm_states": ["armed_away"],
                    "steps": [
                        {
                            "domain": "switch",
                            "target": "switch.interna_privacy",
                            "action": "switch.turn_off",
                            "params": {"entity_id": "switch.interna_privacy"},
                        }
                    ],
                }
            }
        }
    }

    normalized, _changed = normalize_reaction_options_payload(options)
    engine = _make_engine(options=normalized)

    engine._rebuild_configured_reactions()

    assert normalized["reactions"]["configured"]["alarm-1"]["enabled"] is False
    assert engine._reactions == []
    assert engine._configured_reaction_ids == set()


def test_reaction_pre_seeded_with_synthetic_arrivals():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "p1": _presence_cfg(weekday=2, median_arrival_min=540, min_arrivals=5),
                }
            }
        }
    )
    engine._rebuild_configured_reactions()

    r = engine._reactions[0]
    # Should have min_arrivals synthetic records for weekday 2 at minute 540
    arrivals = r.arrivals_for_weekday(2)
    assert len(arrivals) >= 5
    assert all(a == 540 for a in arrivals)


def test_unknown_reaction_class_skipped(caplog):
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "p1": {"reaction_class": "UnknownReaction", "weekday": 0},
                }
            }
        }
    )
    import logging

    with caplog.at_level(logging.DEBUG, logger="custom_components.heima.runtime.engine"):
        engine._rebuild_configured_reactions()

    assert engine._reactions == []
    assert engine._configured_reaction_ids == set()


def test_legacy_reaction_class_is_migrated_to_reaction_type():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "p1": {
                        "reaction_class": "PresencePatternReaction",
                        "weekday": 1,
                        "median_arrival_min": 480,
                        "window_half_min": 15,
                        "pre_condition_min": 20,
                        "min_arrivals": 5,
                        "steps": [],
                    },
                }
            }
        }
    )

    engine._migrate_legacy_reaction_types()

    cfg = engine._entry.options["reactions"]["configured"]["p1"]
    assert cfg["reaction_type"] == "presence_preheat"
    assert "reaction_class" not in cfg


def test_normalize_reaction_options_payload_filters_redacted_entity_steps_but_keeps_valid_reaction():
    options = {
        "reactions": {
            "configured": {
                "r1": {
                    "reaction_class": "RoomLightingAssistReaction",
                    "room_id": "studio",
                    "primary_signal_entities": ["sensor.studio_lux"],
                    "primary_bucket": "ok",
                    "primary_signal_name": "room_lux",
                    "entity_steps": [
                        {"entity_id": "light.studio_main", "action": "on"},
                        {"entity_id": "**REDACTED**", "action": "on"},
                    ],
                }
            }
        }
    }

    normalized, changed = normalize_reaction_options_payload(options)

    assert changed is True
    cfg = normalized["reactions"]["configured"]["r1"]
    assert cfg["reaction_type"] == "room_darkness_lighting_assist"
    assert "reaction_class" not in cfg
    assert cfg["entity_steps"] == [{"entity_id": "light.studio_main", "action": "on"}]


def test_migrate_legacy_reaction_types_prunes_fully_redacted_reaction_and_related_metadata():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "bad": {
                        "reaction_class": "RoomLightingAssistReaction",
                        "room_id": "studio",
                        "primary_signal_entities": ["sensor.studio_lux"],
                        "primary_bucket": "ok",
                        "primary_signal_name": "room_lux",
                        "entity_steps": [{"entity_id": "**REDACTED**", "action": "on"}],
                    },
                    "good": {
                        "reaction_class": "PresencePatternReaction",
                        "weekday": 1,
                        "median_arrival_min": 480,
                        "window_half_min": 15,
                        "pre_condition_min": 20,
                        "min_arrivals": 5,
                        "steps": [],
                    },
                },
                "labels": {"bad": "Broken studio lights", "good": "Presence"},
                "muted": ["bad", "good"],
            }
        }
    )

    engine._migrate_legacy_reaction_types()

    reactions = engine._entry.options["reactions"]
    assert "bad" not in reactions["configured"]
    assert "bad" not in reactions["labels"]
    assert "bad" not in reactions["muted"]
    assert reactions["configured"]["good"]["reaction_type"] == "presence_preheat"
    assert "reaction_class" not in reactions["configured"]["good"]


def test_malformed_config_skipped(caplog):
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "bad": {
                        "reaction_class": "PresencePatternReaction",
                        # missing weekday and median_arrival_min
                    },
                }
            }
        }
    )
    import logging

    with caplog.at_level(logging.WARNING, logger="custom_components.heima.runtime.engine"):
        engine._rebuild_configured_reactions()

    assert engine._reactions == []
    assert "bad" not in engine._configured_reaction_ids


def test_rebuild_replaces_previous_configured_reactions():
    """Calling rebuild twice should not accumulate duplicates."""
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "p1": _presence_cfg(weekday=0, median_arrival_min=480),
                }
            }
        }
    )
    engine._rebuild_configured_reactions()
    assert len(engine._reactions) == 1

    engine._rebuild_configured_reactions()
    assert len(engine._reactions) == 1  # not 2


def test_non_configured_reactions_preserved_on_rebuild():
    """Code-registered reactions must survive rebuild."""
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "p1": _presence_cfg(weekday=0, median_arrival_min=480),
                }
            }
        }
    )
    # Manually register a non-configured reaction
    manual = PresencePatternReaction(steps=[], reaction_id="manual_react")
    engine._reactions.append(manual)

    engine._rebuild_configured_reactions()

    ids = {r.reaction_id for r in engine._reactions}
    assert "manual_react" in ids
    assert "p1" in ids


def test_multiple_weekday_proposals_all_registered():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    f"p{d}": _presence_cfg(weekday=d, median_arrival_min=480 + d * 10)
                    for d in range(3)
                }
            }
        }
    )
    engine._rebuild_configured_reactions()
    assert len(engine._reactions) == 3
    assert len(engine._configured_reaction_ids) == 3


def test_disabled_configured_reaction_is_not_rebuilt():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "disabled-lighting": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "enabled": False,
                        "room_id": "living",
                        "weekday": 0,
                        "scheduled_min": 1200,
                        "steps": [{"service": "scene.turn_on", "target": "scene.relax"}],
                    },
                    "enabled-presence": _presence_cfg(weekday=1, median_arrival_min=480),
                }
            }
        }
    )

    engine._rebuild_configured_reactions()

    ids = {reaction.reaction_id for reaction in engine._reactions}
    assert "enabled-presence" in ids
    assert "disabled-lighting" not in ids
    assert "enabled-presence" in engine._configured_reaction_ids
    assert "disabled-lighting" not in engine._configured_reaction_ids


def test_heating_preference_reaction_built_and_registered():
    engine = _make_engine(
        options=_heating_options(
            {
                "hp1": {
                    "reaction_class": "HeatingPreferenceReaction",
                    "house_state": "home",
                    "target_temperature": 21.5,
                }
            }
        )
    )
    engine._rebuild_configured_reactions()

    assert len(engine._reactions) == 1
    reaction = engine._reactions[0]
    assert isinstance(reaction, HeatingPreferenceReaction)
    assert reaction.reaction_id == "hp1"


def test_vacation_presence_simulation_reaction_bootstraps_source_profile_from_recent_lighting_reactions():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_class": "VacationPresenceSimulationReaction",
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "allowed_rooms": ["living"],
                        "allowed_entities": ["light.living_main"],
                    },
                    "light-old": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 0,
                        "scheduled_min": 1140,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-03-30T09:00:00+00:00",
                    },
                    "light-new": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 1,
                        "scheduled_min": 1200,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-03-30T11:00:00+00:00",
                    },
                    "light-other-room": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "kitchen",
                        "weekday": 1,
                        "scheduled_min": 1210,
                        "entity_steps": [{"entity_id": "light.kitchen_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-03-30T12:00:00+00:00",
                    },
                }
            }
        }
    )

    engine._rebuild_configured_reactions()

    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")
    assert isinstance(reaction, VacationPresenceSimulationReaction)
    diagnostics = reaction.diagnostics()
    assert diagnostics["source_profile_ready"] is True
    assert diagnostics["source_reaction_ids"] == ["light-new", "light-old"]
    assert diagnostics["source_rooms"] == ["living"]
    assert diagnostics["blocked_reason"] == "waiting_for_snapshot"


def test_vacation_presence_simulation_reaction_uses_learned_source_profiles_from_config():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_class": "VacationPresenceSimulationReaction",
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "learned_source_profiles": [
                            {
                                "reaction_id": "learned:living:0:1110:on",
                                "room_id": "living",
                                "weekday": 0,
                                "scheduled_min": 1110,
                                "entity_steps": [
                                    {"entity_id": "light.living_main", "action": "on"}
                                ],
                                "action_kind": "on",
                                "updated_at": "2026-04-01T20:00:00+00:00",
                            },
                            {
                                "reaction_id": "learned:living:0:1320:off",
                                "room_id": "living",
                                "weekday": 0,
                                "scheduled_min": 1320,
                                "entity_steps": [
                                    {"entity_id": "light.living_main", "action": "off"}
                                ],
                                "action_kind": "off",
                                "updated_at": "2026-04-01T22:00:00+00:00",
                            },
                        ],
                    },
                }
            }
        }
    )

    engine._rebuild_configured_reactions()

    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")
    assert isinstance(reaction, VacationPresenceSimulationReaction)
    diagnostics = reaction.diagnostics()
    assert diagnostics["source_profile_kind"] == "learned_source_profiles"
    assert diagnostics["source_reaction_ids"] == [
        "learned:living:0:1110:on",
        "learned:living:0:1320:off",
    ]


def test_vacation_presence_simulation_reaction_ignores_scheduled_routine_sources():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "source_profile_kind": "accepted_lighting_reactions",
                    },
                    "routine-1": {
                        "reaction_type": "scheduled_routine",
                        "weekday": 1,
                        "scheduled_min": 1200,
                        "routine_kind": "scene",
                        "target_entities": ["scene.living_evening"],
                        "steps": [
                            {
                                "domain": "scene",
                                "target": "scene.living_evening",
                                "action": "scene.turn_on",
                                "params": {"entity_id": "scene.living_evening"},
                            }
                        ],
                    },
                }
            }
        }
    )

    engine._rebuild_configured_reactions()

    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")
    diagnostics = reaction.diagnostics()
    assert diagnostics["source_profile_ready"] is False
    assert diagnostics["source_reaction_ids"] == []


def test_vacation_presence_simulation_reaction_reports_runtime_block_reason_until_plan_exists():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_class": "VacationPresenceSimulationReaction",
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "requires_dark_outside": True,
                        "skip_if_presence_detected": True,
                    },
                    "light-src": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 1,
                        "scheduled_min": 1200,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                    },
                }
            }
        }
    )
    engine._rebuild_configured_reactions()

    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")
    current = DecisionSnapshot(
        snapshot_id="s1",
        ts="2026-04-04T19:00:00+00:00",
        house_state="vacation",
        anyone_home=False,
        people_count=0,
        occupied_rooms=[],
        lighting_intents={},
        security_state="armed_away",
    )

    assert reaction.evaluate([current]) == []
    diagnostics = reaction.diagnostics()
    assert diagnostics["blocked_reason"] == "sun_unavailable"
    assert diagnostics["operational_state"] == "waiting_for_readiness"


def test_vacation_presence_simulation_reaction_schedules_next_darkness_relative_job():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_class": "VacationPresenceSimulationReaction",
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "simulation_aggressiveness": "medium",
                        "skip_if_presence_detected": True,
                    },
                    "light-src": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1210,
                        "entity_steps": [
                            {"entity_id": "light.living_main", "action": "on", "brightness": 120}
                        ],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T10:00:00+00:00",
                    },
                }
            }
        }
    )
    engine._hass.states.get.side_effect = lambda entity_id: (
        _FakeState(
            "below_horizon",
            {
                "last_setting": "2026-04-04T18:50:00+00:00",
                "next_setting": "2026-04-05T18:51:00+00:00",
            },
        )
        if entity_id == "sun.sun"
        else _FakeState("vacation")
        if entity_id == "sensor.heima_house_state"
        else _FakeState("off")
        if entity_id == "binary_sensor.heima_anyone_home"
        else None
    )
    engine._rebuild_configured_reactions()
    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")

    with patch(
        "custom_components.heima.runtime.reactions.security_presence_simulation.dt_util.now",
        return_value=datetime(2026, 4, 4, 19, 0, 0, tzinfo=timezone.utc),
    ):
        jobs = reaction.scheduled_jobs("entry-1")

    assert len(jobs) == 1
    job = next(iter(jobs.values()))
    assert job.owner == "VacationPresenceSimulationReaction"
    assert "security_presence_simulation:security-presence:" in job.job_id


def test_vacation_presence_simulation_reaction_does_not_schedule_when_not_in_vacation():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_class": "VacationPresenceSimulationReaction",
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "simulation_aggressiveness": "medium",
                        "skip_if_presence_detected": True,
                    },
                    "light-src": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1210,
                        "entity_steps": [
                            {"entity_id": "light.living_main", "action": "on", "brightness": 120}
                        ],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T10:00:00+00:00",
                    },
                }
            }
        }
    )
    engine._hass.states.get.side_effect = lambda entity_id: (
        _FakeState(
            "below_horizon",
            {
                "last_setting": "2026-04-04T18:50:00+00:00",
                "next_setting": "2026-04-05T18:51:00+00:00",
            },
        )
        if entity_id == "sun.sun"
        else _FakeState("home")
        if entity_id == "sensor.heima_house_state"
        else _FakeState("off")
        if entity_id == "binary_sensor.heima_anyone_home"
        else None
    )
    engine._rebuild_configured_reactions()
    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")

    with patch(
        "custom_components.heima.runtime.reactions.security_presence_simulation.dt_util.now",
        return_value=datetime(2026, 4, 4, 19, 0, 0, tzinfo=timezone.utc),
    ):
        jobs = reaction.scheduled_jobs("entry-1")

    assert jobs == {}


def test_vacation_presence_simulation_reaction_does_not_schedule_when_presence_returns():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_class": "VacationPresenceSimulationReaction",
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "simulation_aggressiveness": "medium",
                        "skip_if_presence_detected": True,
                    },
                    "light-src": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1210,
                        "entity_steps": [
                            {"entity_id": "light.living_main", "action": "on", "brightness": 120}
                        ],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T10:00:00+00:00",
                    },
                }
            }
        }
    )
    engine._hass.states.get.side_effect = lambda entity_id: (
        _FakeState(
            "below_horizon",
            {
                "last_setting": "2026-04-04T18:50:00+00:00",
                "next_setting": "2026-04-05T18:51:00+00:00",
            },
        )
        if entity_id == "sun.sun"
        else _FakeState("vacation")
        if entity_id == "sensor.heima_house_state"
        else _FakeState("on")
        if entity_id == "binary_sensor.heima_anyone_home"
        else None
    )
    engine._rebuild_configured_reactions()
    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")

    with patch(
        "custom_components.heima.runtime.reactions.security_presence_simulation.dt_util.now",
        return_value=datetime(2026, 4, 4, 19, 0, 0, tzinfo=timezone.utc),
    ):
        jobs = reaction.scheduled_jobs("entry-1")

    assert jobs == {}


def test_vacation_presence_simulation_reaction_derives_tonight_anchor_from_next_setting_after_sunset():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_class": "VacationPresenceSimulationReaction",
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "simulation_aggressiveness": "medium",
                        "skip_if_presence_detected": True,
                        "allowed_rooms": ["living", "studio"],
                        "allowed_entities": [
                            "light.test_heima_living_main",
                            "light.test_heima_living_spot",
                            "light.test_heima_studio_main",
                        ],
                        "learned_source_profiles": [
                            {
                                "reaction_id": "learned:studio:6:1080:on",
                                "room_id": "studio",
                                "weekday": 6,
                                "scheduled_min": 1080,
                                "entity_steps": [
                                    {"entity_id": "light.test_heima_studio_main", "action": "on"}
                                ],
                                "action_kind": "on",
                                "updated_at": "2026-04-05T18:00:00+00:00",
                            },
                            {
                                "reaction_id": "learned:living:6:1170:on",
                                "room_id": "living",
                                "weekday": 6,
                                "scheduled_min": 1170,
                                "entity_steps": [
                                    {"entity_id": "light.test_heima_living_main", "action": "on"}
                                ],
                                "action_kind": "on",
                                "updated_at": "2026-04-05T19:30:00+00:00",
                            },
                        ],
                        "max_events_per_evening_override": 2,
                        "min_jitter_override_min": 0,
                        "max_jitter_override_min": 0,
                    },
                }
            }
        }
    )
    engine._hass.states.get.side_effect = lambda entity_id: (
        _FakeState(
            "below_horizon",
            {
                "next_dawn": "2026-04-06T04:28:09.207546+00:00",
                "next_dusk": "2026-04-06T18:58:47.226688+00:00",
                "next_rising": "2026-04-06T05:03:51.809861+00:00",
                "next_setting": "2026-04-06T18:22:53.573033+00:00",
            },
        )
        if entity_id == "sun.sun"
        else None
    )
    engine._rebuild_configured_reactions()
    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")

    current = DecisionSnapshot(
        snapshot_id="s1",
        ts="2026-04-05T19:45:00+00:00",
        house_state="vacation",
        anyone_home=False,
        people_count=0,
        occupied_rooms=[],
        lighting_intents={},
        security_state="armed_away",
    )

    with patch(
        "custom_components.heima.runtime.reactions.security_presence_simulation.dt_util.now",
        return_value=datetime(2026, 4, 5, 19, 45, 0, tzinfo=timezone.utc),
    ):
        assert reaction.evaluate([current]) == []
        diagnostics = reaction.diagnostics()

    assert diagnostics["source_profile_kind"] == "learned_source_profiles"
    assert diagnostics["source_profile_ready"] is True
    assert diagnostics["tonight_plan_count"] >= 1
    assert diagnostics["blocked_reason"] == "awaiting_next_planned_activation"
    assert diagnostics["operational_state"] == "ready_tonight"


def test_vacation_presence_simulation_reaction_fires_derived_plan_step_when_due():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_class": "VacationPresenceSimulationReaction",
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "simulation_aggressiveness": "medium",
                        "skip_if_presence_detected": True,
                    },
                    "light-src": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1210,
                        "entity_steps": [
                            {"entity_id": "light.living_main", "action": "on", "brightness": 120}
                        ],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T10:00:00+00:00",
                    },
                }
            }
        }
    )
    engine._hass.states.get.side_effect = lambda entity_id: (
        _FakeState(
            "below_horizon",
            {
                "last_setting": "2026-04-04T18:50:00+00:00",
                "next_setting": "2026-04-05T18:51:00+00:00",
            },
        )
        if entity_id == "sun.sun"
        else None
    )
    engine._rebuild_configured_reactions()
    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")
    current = DecisionSnapshot(
        snapshot_id="s1",
        ts="2026-04-04T19:10:10+00:00",
        house_state="vacation",
        anyone_home=False,
        people_count=0,
        occupied_rooms=[],
        lighting_intents={},
        security_state="armed_away",
    )

    with patch(
        "custom_components.heima.runtime.reactions.security_presence_simulation.dt_util.now",
        return_value=datetime(2026, 4, 4, 19, 10, 10, tzinfo=timezone.utc),
    ):
        steps = reaction.evaluate([current])

    assert len(steps) == 1
    step = steps[0]
    assert step.action == "light.turn_on"
    assert step.params["entity_id"] == "light.living_main"
    assert step.reason == "security_presence_simulation:security-presence:light-src"
    diagnostics = reaction.diagnostics()
    assert diagnostics["last_simulated_activation"] is not None
    assert diagnostics["fire_count"] == 1


def test_vacation_presence_simulation_reaction_excludes_stale_sources_from_tonight_plan():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_class": "VacationPresenceSimulationReaction",
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "simulation_aggressiveness": "medium",
                        "skip_if_presence_detected": True,
                    },
                    "light-stale": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1210,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2025-11-01T10:00:00+00:00",
                    },
                }
            }
        }
    )
    engine._hass.states.get.side_effect = lambda entity_id: (
        _FakeState(
            "below_horizon",
            {
                "last_setting": "2026-04-04T18:50:00+00:00",
                "next_setting": "2026-04-05T18:51:00+00:00",
            },
        )
        if entity_id == "sun.sun"
        else None
    )
    engine._rebuild_configured_reactions()
    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")
    current = DecisionSnapshot(
        snapshot_id="s1",
        ts="2026-04-04T19:10:10+00:00",
        house_state="vacation",
        anyone_home=False,
        people_count=0,
        occupied_rooms=[],
        lighting_intents={},
        security_state="armed_away",
    )

    with patch(
        "custom_components.heima.runtime.reactions.security_presence_simulation.dt_util.now",
        return_value=datetime(2026, 4, 4, 19, 10, 10, tzinfo=timezone.utc),
    ):
        steps = reaction.evaluate([current])

    assert steps == []
    diagnostics = reaction.diagnostics()
    assert diagnostics["recent_source_reaction_count"] == 0
    assert diagnostics["tonight_plan_count"] == 0
    assert diagnostics["blocked_reason"] == "no_suitable_recent_sources"
    assert diagnostics["operational_state"] == "insufficient_evidence"


def test_vacation_presence_simulation_reaction_exposes_tonight_plan_preview():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_class": "VacationPresenceSimulationReaction",
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "simulation_aggressiveness": "high",
                        "skip_if_presence_detected": True,
                    },
                    "light-src-1": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1210,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T10:00:00+00:00",
                    },
                    "light-src-2": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "kitchen",
                        "weekday": 5,
                        "scheduled_min": 1250,
                        "entity_steps": [{"entity_id": "light.kitchen_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T09:00:00+00:00",
                    },
                }
            }
        }
    )
    engine._hass.states.get.side_effect = lambda entity_id: (
        _FakeState(
            "below_horizon",
            {
                "last_setting": "2026-04-04T18:50:00+00:00",
                "next_setting": "2026-04-05T18:51:00+00:00",
            },
        )
        if entity_id == "sun.sun"
        else None
    )
    engine._rebuild_configured_reactions()
    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")

    with patch(
        "custom_components.heima.runtime.reactions.security_presence_simulation.dt_util.now",
        return_value=datetime(2026, 4, 4, 19, 0, 0, tzinfo=timezone.utc),
    ):
        diagnostics = reaction.diagnostics()

    assert diagnostics["recent_source_reaction_count"] == 2
    assert diagnostics["tonight_plan_count"] == 2
    assert len(diagnostics["tonight_plan_preview"]) == 2
    assert diagnostics["tonight_plan_preview"][0]["source_reaction_id"] == "light-src-1"
    assert diagnostics["tonight_plan_preview"][0]["jitter_min"] == 0
    assert isinstance(diagnostics["tonight_plan_preview"][1]["jitter_min"], int)


def test_vacation_presence_simulation_reaction_prefers_same_weekday_recent_sources():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_class": "VacationPresenceSimulationReaction",
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "simulation_aggressiveness": "medium",
                        "min_jitter_override_min": 0,
                        "max_jitter_override_min": 0,
                        "skip_if_presence_detected": True,
                    },
                    "light-same-weekday": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1210,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-03T10:00:00+00:00",
                    },
                    "light-other-weekday": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "kitchen",
                        "weekday": 4,
                        "scheduled_min": 1200,
                        "entity_steps": [{"entity_id": "light.kitchen_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T11:00:00+00:00",
                    },
                    "light-older-other-weekday": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "studio",
                        "weekday": 4,
                        "scheduled_min": 1220,
                        "entity_steps": [{"entity_id": "light.studio_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-02-01T11:00:00+00:00",
                    },
                }
            }
        }
    )
    engine._hass.states.get.side_effect = lambda entity_id: (
        _FakeState(
            "below_horizon",
            {
                "last_setting": "2026-04-04T18:50:00+00:00",
                "next_setting": "2026-04-05T18:51:00+00:00",
            },
        )
        if entity_id == "sun.sun"
        else None
    )
    engine._rebuild_configured_reactions()
    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")

    with patch(
        "custom_components.heima.runtime.reactions.security_presence_simulation.dt_util.now",
        return_value=datetime(2026, 4, 4, 19, 0, 0, tzinfo=timezone.utc),
    ):
        diagnostics = reaction.diagnostics()

    preview = diagnostics["tonight_plan_preview"]
    source_ids = [item["source_reaction_id"] for item in preview]
    assert "light-same-weekday" in source_ids
    assert "light-older-other-weekday" not in source_ids


def test_vacation_presence_simulation_reaction_skips_single_weak_source():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_class": "VacationPresenceSimulationReaction",
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "simulation_aggressiveness": "medium",
                        "skip_if_presence_detected": True,
                    },
                    "light-weak": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 3,
                        "scheduled_min": 1210,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-02-10T10:00:00+00:00",
                    },
                }
            }
        }
    )
    engine._hass.states.get.side_effect = lambda entity_id: (
        _FakeState(
            "below_horizon",
            {
                "last_setting": "2026-04-04T18:50:00+00:00",
                "next_setting": "2026-04-05T18:51:00+00:00",
            },
        )
        if entity_id == "sun.sun"
        else None
    )
    engine._rebuild_configured_reactions()
    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")
    current = DecisionSnapshot(
        snapshot_id="s1",
        ts="2026-04-04T19:10:10+00:00",
        house_state="vacation",
        anyone_home=False,
        people_count=0,
        occupied_rooms=[],
        lighting_intents={},
        security_state="armed_away",
    )

    with patch(
        "custom_components.heima.runtime.reactions.security_presence_simulation.dt_util.now",
        return_value=datetime(2026, 4, 4, 19, 10, 10, tzinfo=timezone.utc),
    ):
        steps = reaction.evaluate([current])

    assert steps == []
    diagnostics = reaction.diagnostics()
    assert diagnostics["blocked_reason"] == "insufficient_source_strength"
    assert diagnostics["operational_state"] == "insufficient_evidence"


def test_vacation_presence_simulation_reaction_prefers_room_closeout_off_event():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_class": "VacationPresenceSimulationReaction",
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "simulation_aggressiveness": "medium",
                        "min_jitter_override_min": 0,
                        "max_jitter_override_min": 0,
                        "skip_if_presence_detected": True,
                    },
                    "light-living-on": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1210,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T10:00:00+00:00",
                    },
                    "light-living-off": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1320,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "off"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T09:00:00+00:00",
                    },
                    "light-kitchen-on": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "kitchen",
                        "weekday": 5,
                        "scheduled_min": 1230,
                        "entity_steps": [{"entity_id": "light.kitchen_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T08:00:00+00:00",
                    },
                }
            }
        }
    )
    engine._hass.states.get.side_effect = lambda entity_id: (
        _FakeState(
            "below_horizon",
            {
                "last_setting": "2026-04-04T18:50:00+00:00",
                "next_setting": "2026-04-05T18:51:00+00:00",
            },
        )
        if entity_id == "sun.sun"
        else None
    )
    engine._rebuild_configured_reactions()
    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")

    with patch(
        "custom_components.heima.runtime.reactions.security_presence_simulation.dt_util.now",
        return_value=datetime(2026, 4, 4, 19, 0, 0, tzinfo=timezone.utc),
    ):
        diagnostics = reaction.diagnostics()

    preview = diagnostics["tonight_plan_preview"]
    assert len(preview) == 2
    assert [item["source_reaction_id"] for item in preview] == [
        "light-living-on",
        "light-living-off",
    ]


def test_vacation_presence_simulation_reaction_prefers_plausible_closeout_duration():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_class": "VacationPresenceSimulationReaction",
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "simulation_aggressiveness": "medium",
                        "min_jitter_override_min": 0,
                        "max_jitter_override_min": 0,
                        "skip_if_presence_detected": True,
                    },
                    "light-living-on": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1210,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T10:00:00+00:00",
                    },
                    "light-living-off-plausible": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1280,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "off"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T09:00:00+00:00",
                    },
                    "light-living-off-late": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1425,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "off"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T08:00:00+00:00",
                    },
                }
            }
        }
    )
    engine._hass.states.get.side_effect = lambda entity_id: (
        _FakeState(
            "below_horizon",
            {
                "last_setting": "2026-04-04T18:50:00+00:00",
                "next_setting": "2026-04-05T18:51:00+00:00",
            },
        )
        if entity_id == "sun.sun"
        else None
    )
    engine._rebuild_configured_reactions()
    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")

    with patch(
        "custom_components.heima.runtime.reactions.security_presence_simulation.dt_util.now",
        return_value=datetime(2026, 4, 4, 19, 0, 0, tzinfo=timezone.utc),
    ):
        diagnostics = reaction.diagnostics()

    preview = diagnostics["tonight_plan_preview"]
    assert len(preview) == 2
    assert [item["source_reaction_id"] for item in preview] == [
        "light-living-on",
        "light-living-off-plausible",
    ]
    assert preview[1]["selection_reason"] == "room_closeout_duration_preferred"


def test_vacation_presence_simulation_reaction_prefers_observed_room_dwell_target():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_class": "VacationPresenceSimulationReaction",
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "simulation_aggressiveness": "medium",
                        "min_jitter_override_min": 0,
                        "max_jitter_override_min": 0,
                        "skip_if_presence_detected": True,
                    },
                    "light-living-on-current": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1210,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T10:00:00+00:00",
                    },
                    "light-living-off-observed-short": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1250,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "off"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T09:30:00+00:00",
                    },
                    "light-living-off-static-mid": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1280,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "off"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T09:00:00+00:00",
                    },
                    "light-living-on-historical-1": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1180,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-03-28T10:00:00+00:00",
                    },
                    "light-living-off-historical-1": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1215,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "off"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-03-28T10:30:00+00:00",
                    },
                    "light-living-on-historical-2": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1190,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-03-21T10:00:00+00:00",
                    },
                    "light-living-off-historical-2": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1228,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "off"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-03-21T10:35:00+00:00",
                    },
                }
            }
        }
    )
    engine._hass.states.get.side_effect = lambda entity_id: (
        _FakeState(
            "below_horizon",
            {
                "last_setting": "2026-04-04T18:50:00+00:00",
                "next_setting": "2026-04-05T18:51:00+00:00",
            },
        )
        if entity_id == "sun.sun"
        else None
    )
    engine._rebuild_configured_reactions()
    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")

    with patch(
        "custom_components.heima.runtime.reactions.security_presence_simulation.dt_util.now",
        return_value=datetime(2026, 4, 4, 19, 0, 0, tzinfo=timezone.utc),
    ):
        diagnostics = reaction.diagnostics()

    preview = diagnostics["tonight_plan_preview"]
    assert len(preview) == 2
    assert [item["source_reaction_id"] for item in preview] == [
        "light-living-on-current",
        "light-living-off-observed-short",
    ]
    assert preview[1]["selection_reason"] == "room_closeout_duration_preferred"


def test_vacation_presence_simulation_reaction_exposes_selected_and_excluded_source_trace():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_class": "VacationPresenceSimulationReaction",
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "simulation_aggressiveness": "medium",
                        "max_events_per_evening_override": 1,
                        "min_jitter_override_min": 0,
                        "max_jitter_override_min": 0,
                        "skip_if_presence_detected": True,
                    },
                    "light-selected": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 6,
                        "scheduled_min": 1210,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T10:00:00+00:00",
                    },
                    "light-excluded": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 6,
                        "scheduled_min": 1230,
                        "entity_steps": [{"entity_id": "light.living_floor", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T09:00:00+00:00",
                    },
                    "light-too-old": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "studio",
                        "weekday": 6,
                        "scheduled_min": 1215,
                        "entity_steps": [{"entity_id": "light.studio_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2025-11-01T09:00:00+00:00",
                    },
                }
            }
        }
    )
    engine._hass.states.get.side_effect = lambda entity_id: (
        _FakeState(
            "below_horizon",
            {
                "last_setting": "2026-04-05T18:50:00+00:00",
                "next_setting": "2026-04-06T18:51:00+00:00",
            },
        )
        if entity_id == "sun.sun"
        else None
    )
    engine._rebuild_configured_reactions()
    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")

    with patch(
        "custom_components.heima.runtime.reactions.security_presence_simulation.dt_util.now",
        return_value=datetime(2026, 4, 5, 19, 0, 0, tzinfo=timezone.utc),
    ):
        diagnostics = reaction.diagnostics()

    selected_trace = diagnostics["selected_source_trace"]
    excluded_trace = diagnostics["excluded_source_trace"]
    assert selected_trace[0]["reaction_id"] == "light-selected"
    assert selected_trace[0]["selection_reason"] == "top_ranked_seed"
    excluded_by_id = {item["reaction_id"]: item for item in excluded_trace}
    assert excluded_by_id["light-excluded"]["exclusion_reason"] == "not_selected_within_budget"
    assert excluded_by_id["light-too-old"]["exclusion_reason"] == "too_old"


def test_vacation_presence_simulation_reaction_enforces_min_gap_between_close_events():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_class": "VacationPresenceSimulationReaction",
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "simulation_aggressiveness": "high",
                        "min_jitter_override_min": 0,
                        "max_jitter_override_min": 0,
                        "skip_if_presence_detected": True,
                    },
                    "light-src-1": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1210,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T10:00:00+00:00",
                    },
                    "light-src-2": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "kitchen",
                        "weekday": 5,
                        "scheduled_min": 1215,
                        "entity_steps": [{"entity_id": "light.kitchen_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T09:00:00+00:00",
                    },
                }
            }
        }
    )
    engine._hass.states.get.side_effect = lambda entity_id: (
        _FakeState(
            "below_horizon",
            {
                "last_setting": "2026-04-04T18:50:00+00:00",
                "next_setting": "2026-04-05T18:51:00+00:00",
            },
        )
        if entity_id == "sun.sun"
        else None
    )
    engine._rebuild_configured_reactions()
    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")

    with patch(
        "custom_components.heima.runtime.reactions.security_presence_simulation.dt_util.now",
        return_value=datetime(2026, 4, 4, 19, 0, 0, tzinfo=timezone.utc),
    ):
        diagnostics = reaction.diagnostics()

    preview = diagnostics["tonight_plan_preview"]
    assert len(preview) == 2
    first_due = datetime.fromisoformat(preview[0]["due_local"])
    second_due = datetime.fromisoformat(preview[1]["due_local"])
    assert int((second_due - first_due).total_seconds() // 60) >= 18


def test_vacation_presence_simulation_reaction_prefers_room_diversity_in_tonight_plan():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_class": "VacationPresenceSimulationReaction",
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "simulation_aggressiveness": "medium",
                        "min_jitter_override_min": 0,
                        "max_jitter_override_min": 0,
                        "skip_if_presence_detected": True,
                    },
                    "light-living-1": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1210,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T10:00:00+00:00",
                    },
                    "light-living-2": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1225,
                        "entity_steps": [{"entity_id": "light.living_floor", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T09:00:00+00:00",
                    },
                    "light-kitchen-1": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "kitchen",
                        "weekday": 5,
                        "scheduled_min": 1240,
                        "entity_steps": [{"entity_id": "light.kitchen_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-04T08:00:00+00:00",
                    },
                }
            }
        }
    )
    engine._hass.states.get.side_effect = lambda entity_id: (
        _FakeState(
            "below_horizon",
            {
                "last_setting": "2026-04-04T18:50:00+00:00",
                "next_setting": "2026-04-05T18:51:00+00:00",
            },
        )
        if entity_id == "sun.sun"
        else None
    )
    engine._rebuild_configured_reactions()
    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")

    with patch(
        "custom_components.heima.runtime.reactions.security_presence_simulation.dt_util.now",
        return_value=datetime(2026, 4, 4, 19, 0, 0, tzinfo=timezone.utc),
    ):
        diagnostics = reaction.diagnostics()

    preview = diagnostics["tonight_plan_preview"]
    assert len(preview) == 2
    assert [item["room_id"] for item in preview] == ["living", "kitchen"]


def test_vacation_presence_simulation_reaction_prefers_same_weekday_temporal_companion():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_class": "VacationPresenceSimulationReaction",
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "simulation_aggressiveness": "medium",
                        "min_jitter_override_min": 0,
                        "max_jitter_override_min": 0,
                        "skip_if_presence_detected": True,
                    },
                    "light-seed-sunday": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "studio",
                        "weekday": 6,
                        "scheduled_min": 1080,
                        "entity_steps": [{"entity_id": "light.studio_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-05T10:00:00+00:00",
                    },
                    "light-companion-sunday": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 6,
                        "scheduled_min": 1170,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-05T09:00:00+00:00",
                    },
                    "light-closer-other-weekday": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1120,
                        "entity_steps": [{"entity_id": "light.living_floor", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-05T11:00:00+00:00",
                    },
                }
            }
        }
    )
    engine._hass.states.get.side_effect = lambda entity_id: (
        _FakeState(
            "below_horizon",
            {
                "last_setting": "2026-04-05T18:50:00+00:00",
                "next_setting": "2026-04-06T18:51:00+00:00",
            },
        )
        if entity_id == "sun.sun"
        else None
    )
    engine._rebuild_configured_reactions()
    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")

    with patch(
        "custom_components.heima.runtime.reactions.security_presence_simulation.dt_util.now",
        return_value=datetime(2026, 4, 5, 19, 0, 0, tzinfo=timezone.utc),
    ):
        diagnostics = reaction.diagnostics()

    preview = diagnostics["tonight_plan_preview"]
    assert len(preview) == 2
    assert [item["source_reaction_id"] for item in preview] == [
        "light-seed-sunday",
        "light-companion-sunday",
    ]
    assert preview[1]["selection_reason"] == "sequence_coherence_preferred"


def test_vacation_presence_simulation_reaction_rejects_backward_same_weekday_companion():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_class": "VacationPresenceSimulationReaction",
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "simulation_aggressiveness": "medium",
                        "min_jitter_override_min": 0,
                        "max_jitter_override_min": 0,
                        "skip_if_presence_detected": True,
                    },
                    "light-seed-sunday": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "studio",
                        "weekday": 6,
                        "scheduled_min": 1080,
                        "entity_steps": [{"entity_id": "light.studio_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-05T10:00:00+00:00",
                    },
                    "light-backward-sunday": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 6,
                        "scheduled_min": 1040,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-03-01T09:30:00+00:00",
                    },
                    "light-forward-other-weekday": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1120,
                        "entity_steps": [{"entity_id": "light.living_floor", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-05T11:00:00+00:00",
                    },
                }
            }
        }
    )
    engine._hass.states.get.side_effect = lambda entity_id: (
        _FakeState(
            "below_horizon",
            {
                "last_setting": "2026-04-05T18:50:00+00:00",
                "next_setting": "2026-04-06T18:51:00+00:00",
            },
        )
        if entity_id == "sun.sun"
        else None
    )
    engine._rebuild_configured_reactions()
    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")

    with patch(
        "custom_components.heima.runtime.reactions.security_presence_simulation.dt_util.now",
        return_value=datetime(2026, 4, 5, 19, 0, 0, tzinfo=timezone.utc),
    ):
        diagnostics = reaction.diagnostics()

    preview = diagnostics["tonight_plan_preview"]
    assert len(preview) == 2
    assert [item["source_reaction_id"] for item in preview] == [
        "light-seed-sunday",
        "light-forward-other-weekday",
    ]
    assert preview[1]["selection_reason"] == "room_diversity_preferred"


def test_vacation_presence_simulation_reaction_prefers_observed_evening_shape():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "security-presence": {
                        "reaction_class": "VacationPresenceSimulationReaction",
                        "reaction_type": "vacation_presence_simulation",
                        "enabled": True,
                        "simulation_aggressiveness": "medium",
                        "min_jitter_override_min": 0,
                        "max_jitter_override_min": 0,
                        "skip_if_presence_detected": True,
                    },
                    "light-seed-sunday": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "studio",
                        "weekday": 6,
                        "scheduled_min": 1080,
                        "entity_steps": [{"entity_id": "light.studio_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-05T10:00:00+00:00",
                    },
                    "light-far-sunday": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 6,
                        "scheduled_min": 1320,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-05T09:00:00+00:00",
                    },
                    "light-shaped-other-weekday": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 5,
                        "scheduled_min": 1170,
                        "entity_steps": [{"entity_id": "light.living_floor", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2026-04-05T11:00:00+00:00",
                    },
                    "light-historical-shape-1a": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "studio",
                        "weekday": 6,
                        "scheduled_min": 1080,
                        "entity_steps": [{"entity_id": "light.studio_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2025-12-29T10:00:00+00:00",
                    },
                    "light-historical-shape-1b": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 6,
                        "scheduled_min": 1175,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2025-12-29T10:20:00+00:00",
                    },
                    "light-historical-shape-2a": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "studio",
                        "weekday": 6,
                        "scheduled_min": 1070,
                        "entity_steps": [{"entity_id": "light.studio_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2025-12-22T10:00:00+00:00",
                    },
                    "light-historical-shape-2b": {
                        "reaction_class": "ContextConditionedLightingReaction",
                        "reaction_type": "context_conditioned_lighting_scene",
                        "room_id": "living",
                        "weekday": 6,
                        "scheduled_min": 1160,
                        "entity_steps": [{"entity_id": "light.living_main", "action": "on"}],
                        "source_template_id": "lighting.scene_schedule.basic",
                        "updated_at": "2025-12-22T10:15:00+00:00",
                    },
                }
            }
        }
    )
    engine._hass.states.get.side_effect = lambda entity_id: (
        _FakeState(
            "below_horizon",
            {
                "last_setting": "2026-04-05T18:50:00+00:00",
                "next_setting": "2026-04-06T18:51:00+00:00",
            },
        )
        if entity_id == "sun.sun"
        else None
    )
    engine._rebuild_configured_reactions()
    reaction = next(r for r in engine._reactions if r.reaction_id == "security-presence")

    with patch(
        "custom_components.heima.runtime.reactions.security_presence_simulation.dt_util.now",
        return_value=datetime(2026, 4, 5, 19, 0, 0, tzinfo=timezone.utc),
    ):
        diagnostics = reaction.diagnostics()

    preview = diagnostics["tonight_plan_preview"]
    assert len(preview) == 2
    assert [item["source_reaction_id"] for item in preview] == [
        "light-seed-sunday",
        "light-shaped-other-weekday",
    ]
    assert preview[1]["selection_reason"] == "evening_shape_preferred"


def test_heating_eco_reaction_built_and_registered():
    engine = _make_engine(
        options=_heating_options(
            {
                "he1": {
                    "reaction_class": "HeatingEcoReaction",
                    "eco_target_temperature": 16.0,
                }
            }
        )
    )
    engine._rebuild_configured_reactions()

    assert len(engine._reactions) == 1
    reaction = engine._reactions[0]
    assert isinstance(reaction, HeatingEcoReaction)
    assert reaction.reaction_id == "he1"


def test_room_signal_assist_reaction_built_and_registered():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "sa1": {
                        "reaction_type": "room_signal_assist",
                        "reaction_class": "RoomSignalAssistReaction",
                        "room_id": "bathroom",
                        "trigger_signal_entities": ["sensor.bathroom_humidity"],
                        "primary_signal_entities": ["sensor.bathroom_humidity"],
                        "primary_signal_name": "room_humidity",
                        "primary_bucket": "high",
                        "temperature_signal_entities": ["sensor.bathroom_temperature"],
                        "corroboration_signal_entities": ["sensor.bathroom_temperature"],
                        "corroboration_signal_name": "room_temperature",
                        "corroboration_bucket": "warm",
                        "correlation_window_s": 600,
                        "followup_window_s": 900,
                        "steps": [
                            {
                                "domain": "script",
                                "target": "script.fan_on",
                                "action": "script.turn_on",
                            }
                        ],
                    }
                }
            }
        }
    )
    engine._rebuild_configured_reactions()

    assert len(engine._reactions) == 1
    reaction = engine._reactions[0]
    assert isinstance(reaction, RoomSignalAssistReaction)
    assert reaction.reaction_id == "sa1"


def test_room_signal_assist_reaction_requires_primary_bucket_for_canonical_types():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "sa1": {
                        "reaction_type": "room_signal_assist",
                        "reaction_class": "RoomSignalAssistReaction",
                        "room_id": "bathroom",
                        "primary_signal_entities": ["sensor.bathroom_humidity"],
                        "primary_signal_name": "room_humidity",
                        "corroboration_signal_entities": ["sensor.bathroom_temperature"],
                        "corroboration_signal_name": "temperature",
                        "correlation_window_s": 600,
                        "followup_window_s": 900,
                        "steps": [
                            {
                                "domain": "script",
                                "target": "script.fan_on",
                                "action": "script.turn_on",
                            }
                        ],
                    }
                }
            }
        }
    )

    engine._rebuild_configured_reactions()

    assert engine._reactions == []


def test_room_signal_assist_reaction_builds_generic_signal_config():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "sa2": {
                        "reaction_type": "room_cooling_assist",
                        "reaction_class": "RoomSignalAssistReaction",
                        "room_id": "studio",
                        "primary_signal_entities": ["sensor.studio_temperature"],
                        "primary_signal_name": "room_temperature",
                        "corroboration_signal_entities": ["sensor.studio_humidity"],
                        "corroboration_signal_name": "room_humidity",
                        "steps": [
                            {
                                "domain": "script",
                                "target": "script.cool_room",
                                "action": "script.turn_on",
                            }
                        ],
                    }
                }
            }
        }
    )

    engine._rebuild_configured_reactions()

    assert len(engine._reactions) == 1
    reaction = engine._reactions[0]
    assert isinstance(reaction, RoomSignalAssistReaction)
    assert reaction.reaction_id == "sa2"


def test_room_signal_assist_and_room_cooling_use_separate_builders():
    registry = create_builtin_reaction_plugin_registry()

    assert registry.builder_for("room_signal_assist") is build_room_signal_assist_reaction
    assert registry.builder_for("room_air_quality_assist") is build_room_signal_assist_reaction
    assert registry.builder_for("room_cooling_assist") is build_room_cooling_assist_reaction


def test_room_signal_and_cooling_builders_reject_wrong_contract():
    engine = _make_engine()

    canonical_cfg = {
        "reaction_type": "room_signal_assist",
        "room_id": "bathroom",
        "primary_signal_entities": ["sensor.bathroom_humidity"],
        "primary_signal_name": "room_humidity",
        "primary_bucket": "high",
        "corroboration_signal_entities": ["sensor.bathroom_temperature"],
        "corroboration_signal_name": "room_temperature",
        "corroboration_bucket": "warm",
        "steps": [],
    }
    cooling_cfg = {
        "reaction_type": "room_cooling_assist",
        "room_id": "studio",
        "primary_signal_entities": ["sensor.studio_temperature"],
        "primary_signal_name": "room_temperature",
        "corroboration_signal_entities": ["sensor.studio_humidity"],
        "corroboration_signal_name": "room_humidity",
        "steps": [],
    }

    assert build_room_signal_assist_reaction(engine, "rx1", cooling_cfg) is None
    assert build_room_cooling_assist_reaction(engine, "rx2", canonical_cfg) is None


def test_room_signal_assist_reaction_normalizer_prefers_generic_fields_over_legacy_aliases():
    normalized = normalize_room_signal_assist_config(
        {
            "trigger_signal_entities": ["sensor.legacy_humidity"],
            "primary_signal_entities": ["sensor.generic_temperature"],
            "humidity_rise_threshold": 8.0,
            "primary_rise_threshold": 1.5,
            "primary_threshold": 2.0,
            "primary_threshold_mode": "above",
            "temperature_signal_entities": ["sensor.legacy_temperature"],
            "corroboration_signal_entities": ["sensor.generic_humidity"],
            "temperature_rise_threshold": 0.8,
            "corroboration_rise_threshold": 5.0,
            "corroboration_threshold": 6.0,
            "corroboration_threshold_mode": "drop",
            "primary_signal_name": "temperature",
            "corroboration_signal_name": "humidity",
        }
    )

    assert normalized["primary_signal_entities"] == ["sensor.generic_temperature"]
    assert normalized["primary_rise_threshold"] == 1.5
    assert normalized["primary_threshold"] == 2.0
    assert normalized["primary_threshold_mode"] == "above"
    assert normalized["corroboration_signal_entities"] == ["sensor.generic_humidity"]
    assert normalized["corroboration_rise_threshold"] == 5.0
    assert normalized["corroboration_threshold"] == 6.0
    assert normalized["corroboration_threshold_mode"] == "drop"


def test_removed_room_lighting_assist_reaction_emits_config_error():
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "la1": {
                        "reaction_class": "RoomLightingAssistReaction",
                        "room_id": "living",
                        "primary_signal_entities": ["sensor.living_room_lux"],
                        "primary_bucket": "dim",
                        "primary_signal_name": "room_lux",
                        "entity_steps": [
                            {
                                "entity_id": "light.living_main",
                                "action": "on",
                                "brightness": 144,
                                "color_temp_kelvin": 2900,
                                "rgb_color": None,
                            }
                        ],
                    }
                }
            }
        }
    )

    engine._rebuild_configured_reactions()

    assert engine._reactions == []
    assert "la1" not in engine._configured_reaction_ids
    event = engine._events_domain.queue_event.call_args.args[0]
    assert event.type == "system.config_error"
    assert event.context["reaction_type"] == "room_darkness_lighting_assist"


def test_room_smart_lighting_assist_reaction_built_and_registered():
    engine = _make_engine(
        options={
            "rooms": [
                {
                    "room_id": "living",
                    "signals": [
                        {
                            "signal_name": "room_lux",
                            "buckets": [
                                {"label": "dark"},
                                {"label": "dim"},
                                {"label": "bright"},
                            ],
                        }
                    ],
                }
            ],
            "reactions": {
                "configured": {
                    "sla1": {
                        "reaction_type": "room_smart_lighting_assist",
                        "room_id": "living",
                        "indoor_lux_signal": "room_lux",
                        "lux_on_buckets": ["dark", "dim"],
                        "entity_steps": [
                            {
                                "entity_id": "light.living_main",
                                "action": "on",
                                "brightness": 144,
                                "color_temp_kelvin": 2900,
                            }
                        ],
                    }
                }
            },
        }
    )

    engine._rebuild_configured_reactions()

    assert len(engine._reactions) == 1
    reaction = engine._reactions[0]
    assert isinstance(reaction, RoomSmartLightingAssistReaction)
    assert reaction.reaction_id == "sla1"


def test_rebuild_clears_removed_proposals():
    """If a proposal is removed from options, its reaction should be removed."""
    engine = _make_engine(
        options={
            "reactions": {
                "configured": {
                    "p1": _presence_cfg(weekday=0, median_arrival_min=480),
                    "p2": _presence_cfg(weekday=1, median_arrival_min=500),
                }
            }
        }
    )
    engine._rebuild_configured_reactions()
    assert len(engine._reactions) == 2

    # Remove p2 from options
    engine._entry.options = {
        "reactions": {
            "configured": {
                "p1": _presence_cfg(weekday=0, median_arrival_min=480),
            }
        }
    }
    engine._rebuild_configured_reactions()
    assert len(engine._reactions) == 1
    assert engine._reactions[0].reaction_id == "p1"
