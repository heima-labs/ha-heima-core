"""Backend form presentation derived from editable definition types and core registries."""

from collections.abc import Mapping
from dataclasses import MISSING, Field, dataclass, fields, is_dataclass
from types import UnionType
from typing import (
    Literal,
    TypeAliasType,
    Union,
    cast,
    get_args,
    get_origin,
    get_type_hints,
)

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_value_contract import FactValueContract
from ..contracts.location import Location
from ..contracts.timing import Window
from . import reaction_guard_capabilities
from .actuator_staging import (
    INITIAL_CORE_CHANNEL_BINDINGS,
    ActuatorChannel,
    ActuatorDefaults,
)
from .attribute_rows import ATTRIBUTE_ROWS
from .core_formula_bootstrap import build_core_formula_registry
from .declared_context_staging import DeclaredContextCalendarSource, GuestStayDefaults
from .formula_registry import RegisteredFormula
from .fusion_staging import FactRef, FormulaStrategy, FusionRule, WeightedQuorumStrategy
from .layer2_definition_json import _KINDS, _kind
from .layer2_suggestion_prefill import _ENVIRONMENTAL_SLOTS
from .layer6_recipient_staging import NotificationRecipient
from .room_staging import Room
from .sensor_staging import WEATHER_GUARD_SLOTS, SensorDefinition, qualifying_weather_sensor
from .topology_staging import Opening
from .zone_staging import Zone, ZoneRoleBinding

type FieldWidget = Literal[
    "choice",
    "ha_picker",
    "text",
    "number",
    "boolean",
    "duration",
    "object",
    "list",
    "map",
    "variant",
]


@dataclass(frozen=True)
class HAPickerFilter:
    registry: Literal["entity", "area", "device", "person"]
    domains: tuple[str, ...] = ()
    device_classes: tuple[str, ...] = ()


@dataclass(frozen=True)
class FusionRequirement:
    strategy_id: str
    parameters: Mapping[str, object]
    input_slots: tuple[str, ...]


@dataclass(frozen=True)
class ProducerRequirement:
    fact_type: str | None
    value_contract: FactValueContract | Mapping[str, object]
    location_kinds: frozenset[str]
    slot: str | None
    device_classes: tuple[str, ...] = ()
    fusion: FusionRequirement | None = None


@dataclass(frozen=True)
class FieldPresentation:
    field_path: str
    widget: FieldWidget
    choices: tuple[str, ...] | None = None
    choice_values: tuple[Mapping[str, object], ...] | None = None
    item_fields: tuple["FieldPresentation", ...] | None = None
    picker: HAPickerFilter | None = None
    default: object | None = None
    advanced: bool = False
    required_decision: bool = False
    length: int | None = None
    variants: tuple["VariantPresentation", ...] | None = None
    reference: Literal["room", "zone", "opening", "state_producer"] | None = None
    requirement: ProducerRequirement | None = None


@dataclass(frozen=True)
class VariantPresentation:
    variant: str
    match: Mapping[str, str]
    widget: FieldWidget
    item_fields: tuple[FieldPresentation, ...] | None
    default: object | None


@dataclass(frozen=True)
class PurposeTemplate:
    template_id: str
    object_kind: str
    picker: HAPickerFilter
    question: str | None
    slot: str | None


@dataclass(frozen=True)
class FormSchema:
    object_kind: str
    fields: tuple[FieldPresentation, ...]
    templates: tuple[PurposeTemplate, ...] = ()


@dataclass(frozen=True)
class SchemaReferences:
    room_ids: tuple[str, ...] = ()
    zone_ids: tuple[str, ...] = ()
    opening_ids: tuple[str, ...] = ()
    fact_types: tuple[str, ...] = ()
    fact_refs: tuple[FactRef, ...] = ()
    formulas: tuple[RegisteredFormula, ...] | None = None
    fusion_producers: tuple[tuple[FusionRule, FactValueContract], ...] = ()
    notify_services: tuple[str, ...] = ()
    state_producers: tuple[tuple[FactRef, FactValueContract], ...] = ()
    sensor_producers: tuple[SensorDefinition, ...] = ()


@dataclass(frozen=True)
class _GuardCapability:
    capability_id: str
    version: Literal["1"]


@dataclass(frozen=True)
class _GuardCanonicalBinding:
    fact_type: str
    where: Location


@dataclass(frozen=True)
class _OpeningSecurityCanonicalBinding:
    occupancy: _GuardCanonicalBinding
    alarm_mode: _GuardCanonicalBinding | None


@dataclass(frozen=True)
class _GuardBinding:
    capability: _GuardCapability
    canonical_binding: _GuardCanonicalBinding | _OpeningSecurityCanonicalBinding


@dataclass(frozen=True)
class _GuardProfile:
    guard_profile_id: str
    subject: Location
    bindings: tuple[_GuardBinding, ...]


_PICKERS = {
    "entity_id": HAPickerFilter("entity"),
    "ha_area_id": HAPickerFilter("area"),
    "device_id": HAPickerFilter("device"),
    "ha_person_id": HAPickerFilter("person"),
}
_ADVANCED = frozenset(
    {
        "room_id",
        "sensor_id",
        "actuator_id",
        "fusion_id",
        "display_name",
        "reliability",
        "recovery_observation",
        "power_recovery_policy",
        "hold_scope",
        "correlation_group",
        "unit_contract",
        "device_id",
        "ha_user_id",
    }
)


def _unpack(annotation: object) -> object:
    while isinstance(annotation, TypeAliasType):
        annotation = annotation.__value__
    return annotation


def _members(annotation: object) -> tuple[object, ...]:
    annotation = _unpack(annotation)
    if get_origin(annotation) in (UnionType, Union):
        return get_args(annotation)
    return (annotation,)


def _default(annotation: object, *, name: str = "") -> object:
    annotation = _unpack(annotation)
    if name == "physical_evidence_vacancy":
        return "required"
    if annotation is Location:
        return {"scope": "casa", "room_id": None, "zone_id": None, "room_ids": None}
    if annotation is Window:
        return {"seconds": None}
    origin = get_origin(annotation)
    if origin in (tuple, list, frozenset):
        return []
    if origin in (dict, Mapping):
        return {} if get_args(annotation)[0] is str else []
    if isinstance(annotation, type) and is_dataclass(annotation):
        return {
            field.name: (
                _default(get_type_hints(annotation)[field.name], name=field.name)
                if field.default is MISSING and field.default_factory is MISSING
                else _declared_default(field)
            )
            for field in fields(annotation)
        }
    return None


def plain(value: object) -> object:
    if is_dataclass(value) and not isinstance(value, type):
        return {field.name: plain(getattr(value, field.name)) for field in fields(value)}
    if isinstance(value, Mapping):
        return {key: plain(item) for key, item in value.items()}
    if isinstance(value, frozenset):
        return [plain(item) for item in sorted(value)]
    if isinstance(value, (tuple, list)):
        return [plain(item) for item in value]
    return value


def _declared_default(field: Field[object]) -> object:
    if field.default is not MISSING:
        return plain(field.default)
    if field.default_factory is not MISSING:
        return plain(field.default_factory())
    return None


def _object_fields(cls: type, refs: SchemaReferences) -> tuple[FieldPresentation, ...]:
    hints = get_type_hints(cls)
    result = []
    for field in fields(cls):
        path = "/" + field.name
        if (cls, field.name) in {
            (Room, "room_id"),
            (Opening, "opening_id"),
            (Zone, "zone_id"),
            (_GuardProfile, "guard_profile_id"),
        }:
            presentation = FieldPresentation(path, "text", required_decision=True)
        elif cls is Opening and field.name == "other_side":
            presentation = FieldPresentation(
                path,
                "choice",
                ("outside", *refs.room_ids),
                default="outside",
                advanced=True,
                reference="room",
            )
        else:
            presentation = _field(
                path,
                hints[field.name],
                refs,
                default=_declared_default(field),
                has_default=field.default is not MISSING or field.default_factory is not MISSING,
            )
        result.append(presentation)
    return tuple(result)


def _guard_binding_variants(refs: SchemaReferences) -> tuple[VariantPresentation, ...]:
    fusion_requirement = FusionRequirement(
        reaction_guard_capabilities.AMBIENT_DARK_STRATEGY_ID,
        reaction_guard_capabilities.AMBIENT_DARK_PARAMETERS,
        reaction_guard_capabilities.AMBIENT_DARK_INPUT_SLOTS,
    )
    requirement = ProducerRequirement(
        None,
        FactValueContract("boolean"),
        reaction_guard_capabilities.AMBIENT_DARK_LOCATION_KINDS,
        None,
        fusion=fusion_requirement,
    )
    choices = tuple(
        sorted(
            {
                rule.produces
                for rule, contract in refs.fusion_producers
                if contract == requirement.value_contract
                and rule.where.scope in requirement.location_kinds
                and isinstance(rule.strategy, FormulaStrategy)
                and rule.strategy.formula_id == fusion_requirement.strategy_id
                and isinstance(rule.strategy.configuration, Mapping)
                and all(
                    rule.strategy.configuration.get(key) == value
                    for key, value in fusion_requirement.parameters.items()
                )
            }
        )
    )
    quiet_requirement = ProducerRequirement(
        reaction_guard_capabilities.QUIET_HOURS_FACT_TYPE,
        reaction_guard_capabilities.QUIET_HOURS_CONTRACT,
        frozenset({"casa"}),
        None,
    )
    quiet_choices = tuple(
        sorted(
            {
                ref.fact_type
                for ref, contract in refs.state_producers
                if ref.fact_type == quiet_requirement.fact_type
                and ref.where == reaction_guard_capabilities.QUIET_HOURS_WHERE
                and contract == quiet_requirement.value_contract
            }
        )
    )
    weather_readings = {
        capability_id: tuple(
            sorted(
                (
                    sensor
                    for sensor in refs.sensor_producers
                    if qualifying_weather_sensor(sensor, capability_id)
                ),
                key=lambda sensor: sensor.fact_type,
            )
        )
        for capability_id in WEATHER_GUARD_SLOTS
    }
    occupancy = reaction_guard_capabilities.OCCUPANCY_BINDING
    result = []
    for capability_id in reaction_guard_capabilities.ROUTINE_PERMITTED_CAPABILITIES:
        if capability_id == "occupancy":
            result.append(
                VariantPresentation(
                    capability_id,
                    {"/capability/capability_id": capability_id},
                    "object",
                    (),
                    {
                        "capability": {
                            "capability_id": occupancy["capability_id"],
                            "version": occupancy["version"],
                        },
                        "canonical_binding": {
                            "fact_type": occupancy["fact_type"],
                            "where": occupancy["where"],
                        },
                    },
                )
            )
        elif capability_id == "ambient_dark":
            result.append(
                VariantPresentation(
                    capability_id,
                    {"/capability/capability_id": capability_id},
                    "object",
                    (
                        FieldPresentation(
                            "/capability",
                            "object",
                            item_fields=_object_fields(_GuardCapability, refs),
                        ),
                        FieldPresentation(
                            "/canonical_binding",
                            "object",
                            item_fields=(
                                FieldPresentation(
                                    "/fact_type",
                                    "choice",
                                    choices,
                                    required_decision=True,
                                    reference="state_producer",
                                    requirement=requirement,
                                ),
                                _field(
                                    "/where",
                                    Location,
                                    refs,
                                    default=None,
                                    has_default=False,
                                ),
                            ),
                        ),
                    ),
                    {
                        "capability": {
                            "capability_id": capability_id,
                            "version": reaction_guard_capabilities.AMBIENT_DARK_BINDING_VERSION,
                        },
                        "canonical_binding": {
                            "fact_type": None,
                            "where": _default(Location),
                        },
                    },
                )
            )
        elif capability_id == "opening_security":
            alarm = next(
                (
                    sensor
                    for sensor in refs.sensor_producers
                    if sensor.fact_type == "security.alarm_mode"
                    and sensor.where == Location("casa")
                ),
                None,
            )
            casa = _default(Location)
            result.append(
                VariantPresentation(
                    capability_id,
                    {"/capability/capability_id": capability_id},
                    "object",
                    (),
                    {
                        "capability": {"capability_id": capability_id, "version": "1"},
                        "canonical_binding": {
                            "occupancy": {"fact_type": "occupancy", "where": casa},
                            "alarm_mode": {"fact_type": "security.alarm_mode", "where": casa}
                            if alarm is not None
                            else None,
                        },
                    },
                )
            )
        elif capability_id == "quiet_hours.v1":
            result.append(
                VariantPresentation(
                    capability_id,
                    {"/capability/capability_id": capability_id},
                    "object",
                    (
                        FieldPresentation(
                            "/canonical_binding/fact_type",
                            "choice",
                            quiet_choices,
                            reference="state_producer",
                            requirement=quiet_requirement,
                        ),
                    ),
                    {
                        "capability": {"capability_id": capability_id, "version": "1"},
                        "canonical_binding": {
                            "fact_type": reaction_guard_capabilities.QUIET_HOURS_FACT_TYPE,
                            "where": _default(Location),
                        },
                    },
                )
            )
        elif capability_id in WEATHER_GUARD_SLOTS:
            hazard_fact_type = reaction_guard_capabilities.WEATHER_HAZARD_FACT_TYPES[capability_id]
            reading_requirement = ProducerRequirement(
                None,
                {"kind": "numeric"},
                frozenset({"casa"}),
                capability_id,
                device_classes=(WEATHER_GUARD_SLOTS[capability_id],),
            )
            hazard_requirement = ProducerRequirement(
                hazard_fact_type,
                FactValueContract("boolean"),
                frozenset({"casa"}),
                None,
                fusion=FusionRequirement(
                    reaction_guard_capabilities.AMBIENT_DARK_STRATEGY_ID,
                    {"direction": "above"},
                    (capability_id,),
                ),
            )
            casa = _default(Location)
            readings = weather_readings[capability_id]
            reading_default = {
                "kind": "reading",
                "fact_type": None,
                "where": casa,
                "unit": None,
                "limit": None,
            }
            hazard_default = {
                "kind": "hazard_state",
                "fact_type": hazard_fact_type,
                "where": casa,
            }
            result.append(
                VariantPresentation(
                    capability_id,
                    {"/capability/capability_id": capability_id},
                    "object",
                    (
                        FieldPresentation(
                            "/canonical_binding",
                            "variant",
                            variants=(
                                VariantPresentation(
                                    "reading",
                                    {"/kind": "reading"},
                                    "object",
                                    (
                                        FieldPresentation(
                                            "/fact_type",
                                            "choice",
                                            choices=tuple(sensor.fact_type for sensor in readings),
                                            required_decision=True,
                                            reference="state_producer",
                                            requirement=reading_requirement,
                                        ),
                                        FieldPresentation(
                                            "/limit", "number", required_decision=True
                                        ),
                                    ),
                                    reading_default,
                                ),
                                VariantPresentation(
                                    "hazard_state",
                                    {"/kind": "hazard_state"},
                                    "object",
                                    (
                                        FieldPresentation(
                                            "/fact_type",
                                            "choice",
                                            choices=(hazard_fact_type,)
                                            if any(
                                                ref.fact_type == hazard_fact_type
                                                for ref, contract in refs.state_producers
                                                if ref.where == Location("casa")
                                                if contract == FactValueContract("boolean")
                                            )
                                            else (),
                                            reference="state_producer",
                                            requirement=hazard_requirement,
                                        ),
                                    ),
                                    hazard_default,
                                ),
                            ),
                        ),
                    ),
                    {
                        "capability": {"capability_id": capability_id, "version": "1"},
                        "canonical_binding": reading_default,
                    },
                )
            )
    return tuple(result)


def _location_variants(refs: SchemaReferences) -> tuple[VariantPresentation, ...]:
    result = []
    for scope, member in (
        ("casa", None),
        ("room", "room_id"),
        ("zone", "zone_id"),
        ("rooms", "room_ids"),
    ):
        defaults: dict[str, object] = {
            "scope": scope,
            "room_id": None,
            "zone_id": None,
            "room_ids": None,
        }
        item_fields = [FieldPresentation("/scope", "choice", (scope,), default=scope)]
        if member is not None:
            annotation = str if member != "room_ids" else frozenset[str]
            if member == "room_ids":
                defaults[member] = []
            item_fields.append(
                _field("/" + member, annotation, refs, default=None, has_default=False)
            )
        result.append(
            VariantPresentation(scope, {"scope": scope}, "object", tuple(item_fields), defaults)
        )
    return tuple(result)


def _strategy_variants(refs: SchemaReferences) -> tuple[VariantPresentation, ...]:
    from .fusion_staging import DirectStrategy, PrecedenceStrategy, UnanimityStrategy

    result = []
    for cls in (
        DirectStrategy,
        UnanimityStrategy,
        WeightedQuorumStrategy,
        PrecedenceStrategy,
    ):
        kind = _kind(cls)
        defaults = _default(cls)
        assert isinstance(defaults, dict)
        result.append(
            VariantPresentation(
                kind,
                {"kind": kind},
                "object",
                _object_fields(cls, refs),
                {"kind": kind, **defaults},
            )
        )
    registrations = (
        tuple(build_core_formula_registry().freeze().values())
        if refs.formulas is None
        else refs.formulas
    )
    for registration in registrations:
        formula_id = registration.formula_id
        config_type = registration.configuration_type
        config_fields = None if config_type is None else _object_fields(config_type, refs)
        configuration = None if config_type is None else _default(config_type)
        result.append(
            VariantPresentation(
                formula_id,
                {"kind": "formula_strategy", "formula_id": formula_id},
                "object",
                (
                    FieldPresentation("/formula_id", "choice", (formula_id,), default=formula_id),
                    FieldPresentation(
                        "/configuration",
                        "object",
                        item_fields=config_fields,
                        default=configuration,
                    ),
                )
                if config_type is not None
                else (
                    FieldPresentation("/formula_id", "choice", (formula_id,), default=formula_id),
                ),
                {
                    "kind": "formula_strategy",
                    "formula_id": formula_id,
                    "configuration": configuration,
                },
            )
        )
    return tuple(result)


def _variant(annotation: object, refs: SchemaReferences) -> tuple[VariantPresentation, ...]:
    members = _members(annotation)
    if FormulaStrategy in members:
        return _strategy_variants(refs)
    tagged = sum(isinstance(member, type) and is_dataclass(member) for member in members) >= 2
    result = []
    for member in members:
        if member is type(None):
            result.append(VariantPresentation("null", {}, "text", None, None))
            continue
        member = _unpack(member)
        if member is Window:
            if tagged:
                result.append(
                    VariantPresentation(
                        "window",
                        {"kind": "window"},
                        "duration",
                        None,
                        {"kind": "window", "seconds": None},
                    )
                )
            else:
                result.append(VariantPresentation("value", {}, "duration", None, {"seconds": None}))
        elif isinstance(member, type) and is_dataclass(member):
            kind = _kind(member)
            default = _default(member)
            assert isinstance(default, dict)
            match = {"kind": kind} if tagged or kind == "no_default" else {}
            variant = kind if tagged or kind == "no_default" else "value"
            value = {"kind": kind, **default} if match else default
            result.append(
                VariantPresentation(variant, match, "object", _object_fields(member, refs), value)
            )
        elif get_origin(member) in (tuple, list, frozenset):
            item_args = get_args(member)
            fixed = (
                get_origin(member) is tuple and len(item_args) > 1 and item_args[-1] is not Ellipsis
            )
            result.append(
                VariantPresentation(
                    "value",
                    {},
                    "list",
                    (_field("", item_args[0], refs, default=None, has_default=False),),
                    [None] * len(item_args) if fixed else [],
                )
            )
        elif member in (str, bool, int, float):
            widget: FieldWidget = (
                "text" if member is str else "boolean" if member is bool else "number"
            )
            scalar_name = "string" if member is str else "boolean" if member is bool else "number"
            scalar_default: object = "" if member is str else False if member is bool else 0
            result.append(
                VariantPresentation(
                    scalar_name if len(members) - (type(None) in members) > 1 else "value",
                    {},
                    widget,
                    None,
                    scalar_default,
                )
            )
        else:
            raise TypeError(f"Unmapped variant member: {member!r}")
    return tuple(result)


def _classification(
    name: str, *, has_default: bool, nullable: bool, default: object
) -> tuple[object, bool, bool]:
    advanced = has_default or nullable or name in _ADVANCED
    if name == "physical_evidence_admission":
        advanced = False
    required = not has_default and not nullable
    if name == "physical_evidence_vacancy" and default is None:
        default, advanced, required = "required", True, False
    if name == "reliability" and default is None:
        default, advanced, required = 1.0, True, False
    if name == "recovery_observation" and default is None:
        default, advanced, required = "none", True, False
    if required:
        advanced = False
    return default, advanced, required


def _field(
    path: str,
    annotation: object,
    refs: SchemaReferences,
    *,
    default: object,
    has_default: bool,
) -> FieldPresentation:
    name = path.rsplit("/", 1)[-1]
    annotation = _unpack(annotation)
    members = _members(annotation)
    non_null = tuple(member for member in members if member is not type(None))
    nullable = len(non_null) != len(members)
    default, advanced, required = _classification(
        name, has_default=has_default, nullable=nullable, default=default
    )
    if name in _PICKERS:
        return FieldPresentation(
            path,
            "ha_picker",
            picker=_PICKERS[name],
            default=default,
            advanced=advanced,
            required_decision=required,
        )
    if name == "service" and path == "/service":
        return FieldPresentation(
            path,
            "choice",
            refs.notify_services,
            default=default,
            advanced=advanced,
            required_decision=required,
        )
    if name == "capability_id" and annotation is str:
        return FieldPresentation(
            path,
            "choice",
            reaction_guard_capabilities.ROUTINE_PERMITTED_CAPABILITIES,
            default=default,
            advanced=advanced,
            required_decision=required,
        )
    reference_values: dict[
        str,
        tuple[tuple[str, ...], Literal["room", "zone", "opening", "state_producer"]],
    ] = {
        "room_id": (refs.room_ids, "room"),
        "zone_id": (refs.zone_ids, "zone"),
        "opening_id": (refs.opening_ids, "opening"),
        "related_opening_id": (refs.opening_ids, "opening"),
    }
    if name in reference_values and non_null == (str,):
        return FieldPresentation(
            path,
            "choice",
            reference_values[name][0],
            default=default,
            advanced=advanced,
            required_decision=required,
            reference=reference_values[name][1],
        )
    if annotation is FactRef:
        values = tuple(cast(dict[str, object], plain(ref)) for ref in refs.fact_refs)
        return FieldPresentation(
            path,
            "choice",
            choices=tuple(canonical_json_bytes(value).decode("utf-8") for value in values),
            choice_values=tuple(
                {
                    "/fact_type": value["fact_type"],
                    "/where": value["where"],
                    "/previous_cycle": value["previous_cycle"],
                }
                for value in values
            ),
            default=default,
            advanced=advanced,
            required_decision=required,
            reference="state_producer",
        )
    if annotation is Location:
        return FieldPresentation(
            path,
            "variant",
            default=default,
            advanced=advanced,
            required_decision=required,
            variants=_location_variants(refs),
        )
    if len(non_null) > 1 or (
        nullable
        and non_null
        and (
            non_null[0] is Window
            or (isinstance(non_null[0], type) and is_dataclass(non_null[0]))
            or get_origin(non_null[0]) in (tuple, list, frozenset)
        )
    ):
        fixed_length = 2 if name == "numeric_bounds" else None
        return FieldPresentation(
            path,
            "variant",
            default=default,
            advanced=advanced,
            required_decision=required,
            length=fixed_length,
            variants=_variant(annotation, refs),
        )
    if len(non_null) == 1:
        annotation = _unpack(non_null[0])
    origin = get_origin(annotation)
    if origin is Literal:
        return FieldPresentation(
            path,
            "choice",
            tuple(str(item) for item in get_args(annotation)),
            default=default,
            advanced=advanced,
            required_decision=required,
        )
    if annotation is Window:
        return FieldPresentation(
            path,
            "duration",
            default=default,
            advanced=advanced,
            required_decision=required,
        )
    if origin in (tuple, list, frozenset):
        if default is None:
            default = []
        args = get_args(annotation)
        length = (
            len(args) if origin is tuple and len(args) > 1 and args[-1] is not Ellipsis else None
        )
        item = args[0]
        if annotation == tuple[float, float]:
            item = float
        item_fields: tuple[FieldPresentation, ...]
        if item is _GuardBinding:
            item_fields = (
                FieldPresentation("", "variant", variants=_guard_binding_variants(refs)),
            )
        elif name in ("room_ids", "guest_room_ids"):
            item_fields = (
                FieldPresentation(
                    "",
                    "choice",
                    refs.room_ids,
                    required_decision=True,
                    reference="room",
                ),
            )
        elif name == "calendar_entity_ids":
            item_fields = (
                FieldPresentation("", "ha_picker", picker=HAPickerFilter("entity", ("calendar",))),
            )
        elif item is ActuatorChannel:
            item_fields = (
                _channel_choice(""),
                _field(
                    "/hold_scope",
                    get_type_hints(ActuatorChannel)["hold_scope"],
                    refs,
                    default="channel",
                    has_default=True,
                ),
            )
        elif item is FactRef:
            item_fields = (_field("", FactRef, refs, default=None, has_default=False),)
        elif (
            isinstance(item, type) and is_dataclass(item) and item not in (FactRef, ActuatorChannel)
        ):
            item_fields = _object_fields(item, refs)
        else:
            item_fields = (_field("", item, refs, default=None, has_default=False),)
        return FieldPresentation(
            path,
            "list",
            item_fields=item_fields,
            default=default,
            advanced=advanced,
            required_decision=required,
            length=length,
        )
    if origin in (dict, Mapping):
        key, value = get_args(annotation)
        if key is str:
            return FieldPresentation(
                path,
                "map",
                item_fields=(_field("", value, refs, default=None, has_default=False),),
                default=default,
                advanced=advanced,
                required_decision=required,
            )
        return FieldPresentation(
            path,
            "list",
            item_fields=(
                _field("/key", key, refs, default=None, has_default=False),
                _field("/value", value, refs, default=None, has_default=False),
            ),
            default=default if default is not None else [],
            advanced=advanced,
            required_decision=required,
        )
    if isinstance(annotation, type) and is_dataclass(annotation):
        if annotation is ActuatorChannel:
            return _channel_choice(path)
        return FieldPresentation(
            path,
            "object",
            item_fields=_object_fields(annotation, refs),
            default=default,
            advanced=advanced,
            required_decision=required,
        )
    if annotation in (str, int, float, bool):
        widget: FieldWidget = (
            "text" if annotation is str else "boolean" if annotation is bool else "number"
        )
        return FieldPresentation(
            path, widget, default=default, advanced=advanced, required_decision=required
        )
    raise TypeError(f"Unmapped definition type at {path}: {annotation!r}")


def _channel_choice(path: str) -> FieldPresentation:
    bindings = INITIAL_CORE_CHANNEL_BINDINGS
    ids = [item.actuation_adapter_id for item in bindings]
    return FieldPresentation(
        path,
        "choice",
        tuple(ids),
        tuple(
            {
                "/channel_kind": row.channel_kind,
                "/observable_state_contract_id": row.observable_state_contract_id,
                "/actuation_adapter_id": row.actuation_adapter_id,
                "/controlled_channel": row.channel_kind,
            }
            for row in bindings
        ),
    )


def form_schema(kind: str, refs: SchemaReferences | None = None) -> FormSchema:
    """Derive one schema; unsupported owner kinds have no editable definition type yet."""
    if refs is None:
        refs = SchemaReferences()
    roots = {
        **_KINDS,
        "zone": Zone,
        "zone_role_binding": ZoneRoleBinding,
        "guard_profile": _GuardProfile,
        "recipient": NotificationRecipient,
        "declared_context_source": DeclaredContextCalendarSource,
        "guest_stay_defaults": GuestStayDefaults,
        "actuator_defaults": ActuatorDefaults,
    }
    cls = roots[kind]
    templates: tuple[PurposeTemplate, ...] = ()
    if kind == "sensor":
        slots = sorted({slot for slot, _ in _ENVIRONMENTAL_SLOTS.values()})
        templates = (
            PurposeTemplate(
                "layer2.occupancy_evidence",
                "sensor",
                HAPickerFilter("entity", ("binary_sensor",), ("motion", "occupancy", "presence")),
                None,
                None,
            ),
            PurposeTemplate(
                "layer2.boolean_state",
                "sensor",
                HAPickerFilter("entity", ("binary_sensor", "input_boolean", "schedule")),
                None,
                None,
            ),
            *(
                PurposeTemplate(
                    f"layer2.environmental.{slot}",
                    "sensor",
                    HAPickerFilter(
                        "entity",
                        ("sensor",),
                        tuple(
                            sorted(
                                cls
                                for cls, (mapped, _) in _ENVIRONMENTAL_SLOTS.items()
                                if mapped == slot
                            )
                        ),
                    ),
                    None,
                    slot,
                )
                for slot in slots
            ),
            *(
                PurposeTemplate(
                    row.template_id,
                    "sensor",
                    HAPickerFilter("entity", (row.domain,)),
                    None,
                    row.slot,
                )
                for row in ATTRIBUTE_ROWS.values()
            ),
        )
    elif kind == "actuator":
        templates = tuple(
            PurposeTemplate(
                f"layer2.channel.{row.actuation_adapter_id}",
                "actuator",
                HAPickerFilter("entity", tuple(sorted(row.ha_domains))),
                row.suggestion_question,
                None,
            )
            for row in INITIAL_CORE_CHANNEL_BINDINGS
        )
    return FormSchema(kind, _object_fields(cls, refs), templates)
