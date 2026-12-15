"""Editable Layer-5 definitions projected from the unchanged runtime archive."""

from typing import cast

from .staging_error import StagingFailure

_PROFILE_FIELDS = frozenset({"guard_profile_id", "subject", "bindings"})
_REACTION_FIELDS = frozenset(
    {
        "reaction_id",
        "reaction_descriptor_id",
        "reaction_descriptor_version",
        "relation_profile",
        "subject",
        "canonical_descriptor_configuration",
        "display_name",
        "group_label",
    }
)
_CONFIG_FIELDS = frozenset(
    {
        "trigger",
        "canonical_envelope",
        "bundle",
        "guard_profile_id",
        "timing_path_id",
        "maximum_delay_seconds",
    }
)


def _record(value: object, expected: frozenset[str], path: str) -> dict[str, object]:
    if type(value) is not dict:
        raise StagingFailure("invalid_type", path or None, "Definition needs an object")
    row = cast(dict[str, object], value)
    missing = sorted(expected - row.keys())
    extra = sorted(row.keys() - expected)
    if missing:
        raise StagingFailure("required", f"{path}/{missing[0]}", "Definition field is required")
    if extra:
        raise StagingFailure("invalid_value", f"{path}/{extra[0]}", "Unexpected definition field")
    return row


_LOCATION_FIELDS = frozenset({"scope", "room_id", "zone_id", "room_ids"})


def _public_location(value: object) -> dict[str, object]:
    """Project an archived Location onto the complete `Location` field object (CA4-193)."""
    row = cast(dict[str, object], value)
    return {
        "scope": row["scope"],
        "room_id": row.get("room_id"),
        "zone_id": row.get("zone_id"),
        "room_ids": None,
    }


def _archive_location(value: object, path: str) -> dict[str, object]:
    """Decode the complete `Location` field object into the archive's single-key form."""
    row = _record(value, _LOCATION_FIELDS, path)
    if row["room_ids"] is not None:
        raise StagingFailure(
            "unsupported",
            f"{path}/room_ids",
            "Layer-5 Location names one place, not a room set",
        )
    if row["scope"] == "zone":
        if row["room_id"] is not None:
            raise StagingFailure("invalid_value", f"{path}/room_id", "Zone Location has no Room")
        return {"scope": row["scope"], "zone_id": row["zone_id"]}
    if row["zone_id"] is not None:
        raise StagingFailure("invalid_value", f"{path}/zone_id", "Location names no Zone")
    return {"scope": row["scope"], "room_id": row["room_id"]}


def _binding_from_archive(binding: dict[str, object]) -> dict[str, object]:
    if binding["capability_id"] == "opening_security":
        opening_binding = {
            "occupancy": {
                "fact_type": "occupancy",
                "where": _public_location(cast(dict[str, object], binding["occupancy"])["where"]),
            },
            "alarm_mode": (
                {
                    "fact_type": "security.alarm_mode",
                    "where": _public_location(
                        cast(dict[str, object], binding["alarm_mode"])["where"]
                    ),
                }
                if binding["alarm_mode"] is not None
                else None
            ),
        }
        return {
            "capability": {"capability_id": "opening_security", "version": binding["version"]},
            "canonical_binding": opening_binding,
        }
    canonical: dict[str, object] = {
        "fact_type": binding["fact_type"],
        "where": _public_location(binding["where"]),
    }
    canonical.update({key: binding[key] for key in ("kind", "unit", "limit") if key in binding})
    return {
        "capability": {
            "capability_id": binding["capability_id"],
            "version": binding["version"],
        },
        "canonical_binding": canonical,
    }


def _public_trigger(value: object) -> object:
    row = cast(dict[str, object], value)  # archived routine trigger: always a state transition
    return {**row, "where": _public_location(row["where"])}


def encode_layer5_definition(kind: str, item: dict[str, object]) -> dict[str, object]:
    """Return the Layer-8 edit image of one archived Layer-5 object."""
    if kind == "guard_profile":
        definition = cast(dict[str, object], item["definition"])
        return {
            "guard_profile_id": item["guard_profile_id"],
            "subject": _public_location(definition["subject"]),
            "bindings": [
                _binding_from_archive(cast(dict[str, object], binding))
                for binding in cast(list[object], definition["bindings"])
            ],
        }
    config = cast(dict[str, object], item["configuration"])
    return {
        "reaction_id": item["reaction_id"],
        "reaction_descriptor_id": config["reaction_descriptor_id"],
        "reaction_descriptor_version": config["reaction_descriptor_version"],
        "relation_profile": None,
        "subject": _public_location(config["subject"]),
        "canonical_descriptor_configuration": {
            key: _public_trigger(value) if key == "trigger" else value
            for key, value in config.items()
            if key not in ("reaction_descriptor_id", "reaction_descriptor_version", "subject")
        },
        "display_name": item.get("display_name"),
        "group_label": item.get("group_label"),
    }


def decode_layer5_definition(
    kind: str, value: object, object_id: str, *, defer_reaction_validation: bool = False
) -> dict[str, object]:
    """Validate the complete public definition and return the legacy archive input."""
    if kind == "guard_profile":
        row = _record(value, _PROFILE_FIELDS, "")
        if row["guard_profile_id"] != object_id:
            raise StagingFailure("conflict", "/guard_profile_id", "Definition id differs from edit")
        if type(row["bindings"]) is not list:
            raise StagingFailure("invalid_type", "/bindings", "Bindings need an array")
        bindings: list[dict[str, object]] = []
        for index, binding in enumerate(cast(list[object], row["bindings"])):
            path = f"/bindings/{index}"
            entry = _record(binding, frozenset({"capability", "canonical_binding"}), path)
            capability = _record(
                entry["capability"],
                frozenset({"capability_id", "version"}),
                path + "/capability",
            )
            binding_kind = capability["capability_id"]
            canonical = entry["canonical_binding"]
            if binding_kind == "opening_security":
                fixed = _record(
                    canonical, frozenset({"occupancy", "alarm_mode"}), path + "/canonical_binding"
                )
                refs: dict[str, object] = {}
                for name in ("occupancy", "alarm_mode"):
                    raw = fixed[name]
                    if name == "alarm_mode" and raw is None:
                        refs[name] = None
                        continue
                    ref = _record(
                        raw, frozenset({"fact_type", "where"}), path + f"/canonical_binding/{name}"
                    )
                    refs[name] = {
                        "fact_type": ref["fact_type"],
                        "where": _archive_location(
                            ref["where"], path + f"/canonical_binding/{name}/where"
                        ),
                    }
                bindings.append({**capability, **refs})
                continue
            weather = binding_kind in ("wind", "precipitation")
            extra = frozenset({"kind"}) if weather else frozenset()
            if weather:
                if type(canonical) is dict:
                    if canonical.get("kind") == "reading":
                        extra |= {"unit", "limit"}
            fact = _record(
                entry["canonical_binding"],
                frozenset({"fact_type", "where"}) | extra,
                path + "/canonical_binding",
            )
            where = _archive_location(fact["where"], path + "/canonical_binding/where")
            bindings.append({**capability, **fact, "where": where})
        return {
            "subject": _archive_location(row["subject"], "/subject"),
            "bindings": bindings,
        }
    row = _record(value, _REACTION_FIELDS, "")
    if not defer_reaction_validation:
        if row["reaction_id"] != object_id:
            raise StagingFailure("conflict", "/reaction_id", "Definition id differs from edit")
        if row["relation_profile"] is not None:
            raise StagingFailure(
                "unsupported",
                "/relation_profile",
                "Direct routine has no relation profile",
            )
    config = row["canonical_descriptor_configuration"]
    if type(config) is not dict:
        raise StagingFailure(
            "invalid_type",
            "/canonical_descriptor_configuration",
            "Descriptor configuration needs an object",
        )
    config_row = cast(dict[str, object], config)
    fields = _CONFIG_FIELDS | (
        frozenset({"minimum_delay_seconds", "seed_delay_seconds"})
        if config_row.get("timing_path_id") is not None
        else frozenset()
    )
    _record(config_row, fields, "/canonical_descriptor_configuration")
    trigger = config_row["trigger"]
    if type(trigger) is dict and "where" in trigger:
        config_row = {
            **config_row,
            "trigger": {
                **cast(dict[str, object], trigger),
                "where": _archive_location(
                    trigger["where"],
                    "/canonical_descriptor_configuration/trigger/where",
                ),
            },
        }
    return {
        "reaction_descriptor_id": row["reaction_descriptor_id"],
        "reaction_descriptor_version": row["reaction_descriptor_version"],
        "subject": _archive_location(row["subject"], "/subject"),
        **config_row,
        "display_name": row["display_name"],
        "group_label": row["group_label"],
    }
