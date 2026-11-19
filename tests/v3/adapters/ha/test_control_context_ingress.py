"""Layer 0 §5.1.1 CA4-171/173: Heima's own HA contexts and the call_service self-check."""

from datetime import UTC, datetime, timedelta
from functools import partial
from itertools import count
from types import SimpleNamespace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha import control_context_ingress
from custom_components.heima.v3.adapters.ha.active_cycle import HAActiveCycle
from custom_components.heima.v3.adapters.ha.control_context_ingress import (
    HEIMA_CONTEXT_RETENTION_SECONDS,
    HAControlContextIngress,
)
from custom_components.heima.v3.adapters.ha.light_apply_service import (
    HALightApplyService,
)
from custom_components.heima.v3.contracts.fact_sources import UserActor
from custom_components.heima.v3.runtime.manual_origin_classifier import (
    classify_manual_origin,
)
from custom_components.heima.v3.runtime.person_staging import Person, stage_persons
from tests.v3.support.no_bus_control import NoBusControlIngress, call_service_event


class _Loop:
    def __init__(self) -> None:
        self.now = 1000.0

    def time(self) -> float:
        return self.now


def _ingress():
    ids = count()
    loop = _Loop()
    return HAControlContextIngress(loop, lambda: SimpleNamespace(id=f"ctx-{next(ids)}")), loop


def _event(context, data=None, seconds=0):
    return call_service_event(context, data, _BASE + timedelta(seconds=seconds))


def _fire(ingress, context_id):
    ingress.on_call_service(_event(SimpleNamespace(id=context_id)))


_BASE = datetime(2026, 11, 3, tzinfo=UTC)


def _call(
    ingress,
    context_id,
    seconds,
    service="turn_on",
    *,
    user_id=None,
    parent_id=None,
    domain="light",
    entity_id="light.lamp",
    service_data=None,
):
    data = {"entity_id": entity_id} if service_data is None else service_data
    ingress.on_call_service(
        _event(
            SimpleNamespace(id=context_id, user_id=user_id, parent_id=parent_id),
            {"domain": domain, "service": service, "service_data": data},
            seconds,
        )
    )


def _configured_ingress(monkeypatch, power="off"):
    _ha_core(monkeypatch)
    ingress, _ = _ingress()
    ingress.start(
        SimpleNamespace(
            states=SimpleNamespace(get=lambda _entity_id: SimpleNamespace(state=power)),
            bus=SimpleNamespace(async_listen=lambda _name, _handler: lambda: None),
        )
    )
    ingress.configure_entities(frozenset({"light.lamp"}))
    return ingress


def test_first_context_call_is_retained_even_when_it_targets_no_actuator(monkeypatch):
    ingress = _configured_ingress(monkeypatch)
    _call(
        ingress,
        "script-context",
        0,
        "turn_on",
        user_id="resident",
        domain="script",
        entity_id="script.demo",
    )
    _call(ingress, "script-context", 2, "turn_on", user_id="resident")
    context, pending = ingress.edge_evidence(
        SimpleNamespace(id="script-context", user_id="resident", parent_id=None),
        "light.lamp",
        (_BASE + timedelta(seconds=3)).timestamp(),
    )
    assert context.has_calls and context.first_call.domain == "script"
    assert len(pending) == 1 and not pending[0].first_of_context
    result = classify_manual_origin(
        heima=False,
        ingress_enabled=True,
        entity_id="light.lamp",
        new_power="on",
        edge_at=(_BASE + timedelta(seconds=3)).timestamp(),
        context=context,
        pending=pending,
    )
    assert result.origin.origin == "external_automation"


def test_projected_queue_orders_opposite_calls_and_consumption(monkeypatch):
    ingress = _configured_ingress(monkeypatch)
    _call(ingress, "user", 0, "turn_on")
    _call(ingress, "automation", 5, "turn_off")
    fresh = SimpleNamespace(id="device", user_id=None, parent_id=None)
    at = (_BASE + timedelta(seconds=8)).timestamp()
    context, pending = ingress.edge_evidence(fresh, "light.lamp", at)
    assert [dict(call.expected_powers)["light.lamp"] for call in pending] == [
        "on",
        "off",
    ]
    first = classify_manual_origin(
        heima=False,
        ingress_enabled=True,
        entity_id="light.lamp",
        new_power="on",
        edge_at=at,
        context=context,
        pending=pending,
    )
    ingress.consume(first.consumed_call_id, "light.lamp", "on")
    context, pending = ingress.edge_evidence(fresh, "light.lamp", at + 2)
    assert [dict(call.expected_powers)["light.lamp"] for call in pending] == ["off"]
    second = classify_manual_origin(
        heima=False,
        ingress_enabled=True,
        entity_id="light.lamp",
        new_power="off",
        edge_at=at + 2,
        context=context,
        pending=pending,
    )
    assert second.origin.origin == "external_integration"


def test_double_toggle_and_ambiguous_projection(monkeypatch):
    ingress = _configured_ingress(monkeypatch)
    _call(ingress, "toggle-1", 0, "toggle")
    _call(ingress, "toggle-2", 1, "toggle")
    context, pending = ingress.edge_evidence(
        None, "light.lamp", (_BASE + timedelta(seconds=2)).timestamp()
    )
    assert [dict(call.expected_powers)["light.lamp"] for call in pending] == [
        "on",
        "off",
    ]
    assert context.actor_class == "no_user"
    unavailable = _configured_ingress(monkeypatch, power="unavailable")
    _call(unavailable, "toggle", 0, "toggle")
    _, pending = unavailable.edge_evidence(
        None, "light.lamp", (_BASE + timedelta(seconds=2)).timestamp()
    )
    assert dict(pending[0].expected_powers)["light.lamp"] is None


@pytest.mark.parametrize(
    ("initial", "service", "expected"),
    [("off", "turn_on", "on"), ("on", "turn_off", "off"), ("off", "toggle", "on")],
)
def test_switch_service_projection_uses_switch_power_semantics(
    monkeypatch, initial, service, expected
):
    ingress = _configured_ingress(monkeypatch)
    ingress.configure_entities(frozenset({"switch.lamp"}))
    ingress._states = SimpleNamespace(get=lambda _entity_id: SimpleNamespace(state=initial))
    _call(
        ingress,
        "switch-call",
        0,
        service,
        domain="switch",
        entity_id="switch.lamp",
        service_data={"entity_id": "switch.lamp", "brightness": 0},
    )
    _, pending = ingress.edge_evidence(
        None, "switch.lamp", (_BASE + timedelta(seconds=1)).timestamp()
    )
    assert dict(pending[0].expected_powers)["switch.lamp"] == expected


@pytest.mark.parametrize(
    ("power", "service", "extra", "queued"),
    [
        ("on", "turn_on", {"brightness": 0}, ["off"]),
        ("on", "turn_on", {"brightness_pct": 0}, ["off"]),
        ("on", "turn_on", {"white": 0}, []),  # CA4-174 names brightness only: expects on
        ("on", "turn_on", {"brightness": 1}, []),  # no-op on a lit light
        ("off", "turn_on", {"brightness_pct": 40}, ["on"]),
        ("off", "turn_on", {"brightness_step": 20}, ["on"]),
        ("on", "turn_on", {"brightness_step_pct": -100}, []),
        ("off", "toggle", {"brightness": 0}, []),  # HA turns it on at zero: stays off
        ("on", "toggle", {}, ["off"]),
        ("off", "turn_off", {"brightness": 0}, []),
    ],
)
def test_projection_follows_ha_core_zero_brightness(monkeypatch, power, service, extra, queued):
    """CA4-174 / D-I5-4: zero `brightness` or `brightness_pct` expects off; else `turn_on` is on."""
    ingress = _configured_ingress(monkeypatch, power=power)
    _call(ingress, "user", 0, service, service_data={"entity_id": "light.lamp", **extra})
    _, pending = ingress.edge_evidence(None, "light.lamp", _BASE.timestamp() + 1)
    assert [dict(call.expected_powers)["light.lamp"] for call in pending] == queued


def test_homeassistant_turn_on_zero_brightness_projects_light_off(monkeypatch):
    ingress = _configured_ingress(monkeypatch, power="on")
    _call(
        ingress,
        "user",
        0,
        "turn_on",
        domain="homeassistant",
        service_data={"entity_id": "light.lamp", "brightness": 0},
    )
    _, pending = ingress.edge_evidence(None, "light.lamp", _BASE.timestamp() + 1)
    assert [dict(call.expected_powers)["light.lamp"] for call in pending] == ["off"]


def test_homeassistant_turn_on_zero_brightness_projects_switch_on(monkeypatch):
    ingress = _configured_ingress(monkeypatch, power="off")
    ingress.configure_entities(frozenset({"switch.lamp"}))
    ingress._states = SimpleNamespace(get=lambda _entity_id: SimpleNamespace(state="off"))
    _call(
        ingress,
        "user",
        0,
        "turn_on",
        domain="homeassistant",
        entity_id="switch.lamp",
        service_data={"entity_id": "switch.lamp", "brightness": 0},
    )
    _, pending = ingress.edge_evidence(None, "switch.lamp", _BASE.timestamp() + 1)
    assert [dict(call.expected_powers)["switch.lamp"] for call in pending] == ["on"]


def test_multi_target_toggle_projects_each_entity_independently(monkeypatch):
    ingress = _configured_ingress(monkeypatch)
    ingress.configure_entities(frozenset({"light.lamp", "light.other"}))
    ingress._states = SimpleNamespace(
        get=lambda entity_id: SimpleNamespace(state="off" if entity_id == "light.lamp" else "on")
    )
    _call(
        ingress,
        "dashboard",
        0,
        "toggle",
        service_data={"entity_id": ["light.lamp", "light.other"]},
    )
    at = (_BASE + timedelta(seconds=1)).timestamp()
    _, lamp = ingress.edge_evidence(None, "light.lamp", at)
    _, other = ingress.edge_evidence(None, "light.other", at)
    assert dict(lamp[0].expected_powers) == {"light.lamp": "on", "light.other": "off"}
    assert dict(other[0].expected_powers) == {"light.lamp": "on", "light.other": "off"}
    ingress.consume(lamp[0].call_id, "light.lamp", "on")
    _, lamp_after = ingress.edge_evidence(None, "light.lamp", at)
    _, other_after = ingress.edge_evidence(None, "light.other", at)
    assert lamp_after == ()
    assert len(other_after) == 1
    assert other_after[0].consumed_entities == frozenset({"light.lamp"})


def test_only_supported_domain_and_service_enter_entity_queue(monkeypatch):
    ingress = _configured_ingress(monkeypatch)
    _call(ingress, "script", 0, domain="script")
    _call(ingress, "reload", 1, service="reload")
    _call(ingress, "homeassistant", 2, domain="homeassistant")
    at = (_BASE + timedelta(seconds=3)).timestamp()
    assert ingress.edge_evidence(None, "light.lamp", at)[1][0].context_id == "homeassistant"
    script_context, _ = ingress.edge_evidence(
        SimpleNamespace(id="script", user_id=None, parent_id=None), "light.lamp", at
    )
    assert script_context.first_call.domain == "script"


def test_edge_context_retains_only_parent_and_user_presence_without_a_call(monkeypatch):
    ingress = _configured_ingress(monkeypatch)
    at = (_BASE + timedelta(seconds=1)).timestamp()
    context, pending = ingress.edge_evidence(
        SimpleNamespace(id="fresh", user_id="ha-user", parent_id="root"),
        "light.lamp",
        at,
    )
    assert context.has_parent and context.actor_class == "user"
    assert context.first_call is None and pending == ()


def test_heima_call_queues_without_external_first_call_memory(monkeypatch):
    ingress = _configured_ingress(monkeypatch)
    heima = ingress.mint_heima_context()
    _call(ingress, heima.id, 0, "turn_on")
    at = (_BASE + timedelta(seconds=30)).timestamp()
    context, pending = ingress.edge_evidence(
        SimpleNamespace(id=heima.id, user_id=None, parent_id=None), "light.lamp", at
    )
    assert not context.has_calls
    assert len(pending) == 1 and pending[0].heima
    assert pending[0].expected_powers["light.lamp"] == "on"
    ingress.consume_matching_heima(heima.id, "light.lamp", "on", at)
    _, pending = ingress.edge_evidence(None, "light.lamp", at)
    assert pending == ()


def test_heima_call_after_pending_timeout_is_claimed_by_rule_three(monkeypatch):
    ingress = _configured_ingress(monkeypatch)
    heima = ingress.mint_heima_context()
    _call(ingress, heima.id, 0)
    fresh = SimpleNamespace(id="fresh", user_id=None, parent_id=None)
    at = (_BASE + timedelta(seconds=30)).timestamp()
    context, pending = ingress.edge_evidence(fresh, "light.lamp", at)
    result = classify_manual_origin(
        heima=False,
        ingress_enabled=True,
        entity_id="light.lamp",
        new_power="on",
        edge_at=at,
        context=context,
        pending=pending,
    )
    assert result.origin.origin == "heima" and result.consumed_call_id == pending[0].call_id
    assert result.user_actor is None
    context, pending = ingress.edge_evidence(fresh, "light.lamp", at + 101)
    assert pending == ()
    physical = classify_manual_origin(
        heima=False,
        ingress_enabled=True,
        entity_id="light.lamp",
        new_power="on",
        edge_at=at + 101,
        context=context,
        pending=pending,
    )
    assert physical.origin.proof == "approved_physical_control"


def test_heima_opposite_call_uses_user_projection(monkeypatch):
    ingress = _configured_ingress(monkeypatch)
    _call(ingress, "user", 0, "turn_on")
    heima = ingress.mint_heima_context()
    _call(ingress, heima.id, 2, "turn_off")
    _, pending = ingress.edge_evidence(
        None, "light.lamp", (_BASE + timedelta(seconds=3)).timestamp()
    )
    assert [(call.heima, call.expected_powers["light.lamp"]) for call in pending] == [
        (False, "on"),
        (True, "off"),
    ]


def test_rule_one_consumes_only_consistent_heima_call_at_zero_and_120_seconds(
    monkeypatch,
):
    ingress = _configured_ingress(monkeypatch)
    heima = ingress.mint_heima_context()
    _call(ingress, heima.id, 0)
    at = _BASE.timestamp()
    ingress.consume_matching_heima(heima.id, "light.lamp", "off", at)
    assert len(ingress.edge_evidence(None, "light.lamp", at)[1]) == 1
    ingress.consume_matching_heima(heima.id, "light.lamp", "on", at)
    assert ingress.edge_evidence(None, "light.lamp", at)[1] == ()
    later = ingress.mint_heima_context()
    _call(ingress, later.id, 1)
    ingress.consume_matching_heima(later.id, "light.lamp", "on", at + 121.001)
    assert ingress.edge_evidence(None, "light.lamp", at + 121.001)[1] == ()


def test_rule_one_prefers_its_context_when_heima_calls_agree(monkeypatch):
    ingress = _configured_ingress(monkeypatch)
    first = ingress.mint_heima_context()
    _call(ingress, first.id, 0, "turn_on")
    middle = ingress.mint_heima_context()
    _call(ingress, middle.id, 1, "turn_off")
    last = ingress.mint_heima_context()
    _call(ingress, last.id, 2, "turn_on")
    at = (_BASE + timedelta(seconds=3)).timestamp()
    ingress.consume_matching_heima(last.id, "light.lamp", "on", at)
    _, pending = ingress.edge_evidence(None, "light.lamp", at)
    assert [(call.context_id, call.expected_powers["light.lamp"]) for call in pending] == [
        (first.id, "on"),
        (middle.id, "off"),
    ]


def test_pending_apply_match_consumes_oldest_heima_not_external_call(monkeypatch):
    ingress = _configured_ingress(monkeypatch)
    _call(ingress, "external", 0, "turn_on")
    off = ingress.mint_heima_context()
    _call(ingress, off.id, 1, "turn_off")
    on = ingress.mint_heima_context()
    _call(ingress, on.id, 2, "turn_on")
    at = (_BASE + timedelta(seconds=3)).timestamp()
    ingress.consume_matching_heima("fresh-context", "light.lamp", "on", at)
    _, pending = ingress.edge_evidence(None, "light.lamp", at)
    assert [(call.context_id, call.heima) for call in pending] == [
        ("external", False),
        (off.id, True),
    ]


def test_call_expires_after_120_seconds_and_context_is_forgotten(monkeypatch):
    ingress = _configured_ingress(monkeypatch)
    _call(ingress, "old", 0)
    context = SimpleNamespace(id="old", user_id=None, parent_id=None)
    at = (_BASE + timedelta(seconds=120)).timestamp()
    retained_context, _ = ingress.edge_evidence(context, "light.lamp", at)
    assert retained_context.has_calls is True
    expired_context, pending = ingress.edge_evidence(context, "light.lamp", at + 0.001)
    assert not expired_context.has_calls and pending == ()


def test_expiry_erases_temporary_user_id_and_old_call_id(monkeypatch):
    ingress = _configured_ingress(monkeypatch)
    _call(ingress, "old", 0, user_id="ha-user")
    assert len(ingress._pending_users) == 1
    ingress.edge_evidence(None, "light.lamp", (_BASE + timedelta(seconds=121)).timestamp())
    assert ingress._pending_users == {}
    assert ingress._calls == {}


@pytest.mark.asyncio
async def test_actor_lookup_derives_person_admin_and_drops_user_id(monkeypatch):
    ingress = _configured_ingress(monkeypatch)
    _call(ingress, "dashboard", 0, user_id="ha-user")

    async def get_user(user_id):
        assert user_id == "ha-user"
        return SimpleNamespace(system_generated=False, is_admin=True)

    persons = stage_persons(
        (Person("person-1", "resident", "ha-user"),),
        ha_person_ids=frozenset({"person-1"}),
        ha_user_ids=frozenset({"ha-user"}),
    )
    await ingress.resolve_actors(
        SimpleNamespace(auth=SimpleNamespace(async_get_user=get_user)), persons
    )
    context, pending = ingress.edge_evidence(
        SimpleNamespace(id="dashboard", user_id="ha-user", parent_id=None),
        "light.lamp",
        (_BASE + timedelta(seconds=1)).timestamp(),
    )
    assert context.first_call.user_actor.household_role == "resident"
    assert context.first_call.user_actor.ha_admin
    assert pending[0].actor_class == "user"
    assert ingress._pending_users == {}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("parent_id", "expected"), [(None, "manual"), ("script", "external_automation")]
)
async def test_adapter_call_facts_prove_direct_user_only_without_parent(
    monkeypatch, parent_id, expected
):
    ingress = _configured_ingress(monkeypatch)
    _call(ingress, "dashboard", 0, user_id="ha-user", parent_id=parent_id)

    async def get_user(_user_id):
        return SimpleNamespace(system_generated=False, is_admin=False)

    persons = stage_persons(
        (Person("resident", "resident", "ha-user"),),
        ha_person_ids=frozenset({"resident"}),
        ha_user_ids=frozenset({"ha-user"}),
    )
    await ingress.resolve_actors(
        SimpleNamespace(auth=SimpleNamespace(async_get_user=get_user)), persons
    )
    at = (_BASE + timedelta(seconds=1)).timestamp()
    context, pending = ingress.edge_evidence(
        SimpleNamespace(id="dashboard", user_id="ha-user", parent_id=parent_id),
        "light.lamp",
        at,
    )
    first = context.first_call
    assert first is not None
    assert (
        first.domain,
        first.service,
        first.explicit_targets,
        first.first_of_context,
        first.has_parent,
    ) == ("light", "turn_on", frozenset({"light.lamp"}), True, parent_id is not None)
    result = classify_manual_origin(
        heima=False,
        ingress_enabled=True,
        entity_id="light.lamp",
        new_power="on",
        edge_at=at,
        context=context,
        pending=pending,
    )
    assert result.origin.origin == expected
    assert result.user_actor == (UserActor("resident", False) if expected == "manual" else None)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("role", "system_generated", "expected_class", "expected_role"),
    [
        ("guest", False, "user", "guest"),
        (None, False, "user", "none"),
        ("resident", True, "system_user", None),
    ],
)
async def test_actor_class_matrix(
    monkeypatch, role, system_generated, expected_class, expected_role
):
    ingress = _configured_ingress(monkeypatch)
    _call(ingress, "account", 0, user_id="ha-user")

    async def get_user(_user_id):
        return SimpleNamespace(system_generated=system_generated, is_admin=False)

    people = () if role is None else (Person("person-1", role, "ha-user"),)
    persons = stage_persons(
        people,
        ha_person_ids=frozenset({"person-1"}) if people else frozenset(),
        ha_user_ids=frozenset({"ha-user"}),
    )
    await ingress.resolve_actors(
        SimpleNamespace(auth=SimpleNamespace(async_get_user=get_user)), persons
    )
    _, pending = ingress.edge_evidence(
        None, "light.lamp", (_BASE + timedelta(seconds=1)).timestamp()
    )
    assert pending[0].actor_class == expected_class
    assert (
        pending[0].user_actor.household_role if pending[0].user_actor else None
    ) == expected_role
    assert ingress._pending_users == {}


def test_targeted_call_requests_next_cycle_for_actor_resolution(monkeypatch):
    ingress = _configured_ingress(monkeypatch)
    requests = []
    ingress.configure_entities(frozenset({"light.lamp"}), lambda: requests.append(True))
    _call(ingress, "dashboard", 0, user_id="ha-user")
    assert requests == [True]
    assert len(ingress._pending_users) == 1


def test_observed_heima_call_passes_and_keeps_ingress_enabled():
    ingress, _ = _ingress()
    context = ingress.mint_heima_context()
    _fire(ingress, context.id)
    assert ingress.check_heima_call(context.id) == "observed"
    assert ingress.enabled


def test_missing_call_service_disables_once_per_process():
    ingress, _ = _ingress()
    first = ingress.mint_heima_context()
    _fire(ingress, "someone-else")
    assert ingress.check_heima_call(first.id) == "not_observed"
    assert not ingress.enabled
    second = ingress.mint_heima_context()
    assert ingress.check_heima_call(second.id) == "unchecked"
    third = ingress.mint_heima_context()
    _fire(ingress, third.id)
    assert ingress.check_heima_call(third.id) == "observed"
    assert not ingress.enabled


def test_first_failure_reference_survives_later_calls_and_owner_replacement():
    ingress, _ = _ingress()
    assert ingress.failure is None
    ingress.note_failure("first-step", "2026-11-03T00:00:00+00:00")
    ingress.note_failure("later-step", "2026-11-03T00:00:01+00:00")
    assert ingress.failure == ("first-step", "2026-11-03T00:00:00+00:00")


def test_failed_call_proves_nothing_and_leaves_ingress_enabled():
    ingress, _ = _ingress()
    context = ingress.mint_heima_context()
    ingress.forget_heima_call(context.id)
    assert ingress.enabled
    with pytest.raises(KeyError):
        ingress.check_heima_call(context.id)


@pytest.mark.parametrize(
    ("elapsed", "is_heima"),
    [
        (0.0, True),
        (HEIMA_CONTEXT_RETENTION_SECONDS, True),
        (HEIMA_CONTEXT_RETENTION_SECONDS + 0.001, False),
    ],
)
def test_heima_context_is_retained_for_the_longest_table_window(elapsed, is_heima):
    ingress, loop = _ingress()
    context = ingress.mint_heima_context()
    loop.now += elapsed
    assert ingress.is_heima_context(context.id) is is_heima


def test_expiry_keeps_newer_contexts_and_rejects_non_string_ids():
    ingress, loop = _ingress()
    old = ingress.mint_heima_context()
    loop.now += HEIMA_CONTEXT_RETENTION_SECONDS
    new = ingress.mint_heima_context()
    loop.now += 1
    assert not ingress.is_heima_context(old.id)
    assert ingress.is_heima_context(new.id)
    assert not ingress.is_heima_context(None)
    assert not ingress.is_heima_context("ctx-unknown")


@given(st.lists(st.integers(min_value=1, max_value=60), min_size=3, max_size=20))
def test_expired_heima_contexts_never_reappear_after_later_mints(increments):
    ingress, loop = _ingress()
    first = ingress.mint_heima_context()
    loop.now += HEIMA_CONTEXT_RETENTION_SECONDS + 0.001
    assert not ingress.is_heima_context(first.id)
    for increment in increments:
        loop.now += increment
        ingress.mint_heima_context()
        assert not ingress.is_heima_context(first.id)


def _ha_callback(handler):
    # HA core marks the handler itself; a bound method rejects the attribute.
    setattr(handler, "_hass_callback", True)  # noqa: B010
    return handler


def _ha_core(monkeypatch):
    def import_module(name):
        assert name == "homeassistant.core"
        return SimpleNamespace(
            callback=_ha_callback,
            Context=lambda: SimpleNamespace(id="ha-context"),
        )

    monkeypatch.setattr(control_context_ingress, "import_module", import_module)


def test_for_hass_uses_the_loop_clock_and_ha_contexts(monkeypatch):
    _ha_core(monkeypatch)
    loop = _Loop()
    ingress = HAControlContextIngress.for_hass(SimpleNamespace(loop=loop))
    assert ingress.mint_heima_context().id == "ha-context"
    loop.now += HEIMA_CONTEXT_RETENTION_SECONDS + 1
    assert not ingress.is_heima_context("ha-context")


def test_foreign_or_contextless_events_leave_no_state():
    """Memory stays bounded to Heima's own pending calls."""
    ingress, _ = _ingress()
    _fire(ingress, "foreign")
    assert ingress._awaiting == {}


@pytest.mark.parametrize(
    "data",
    [
        {"service": "turn_on", "service_data": {"entity_id": "light.lamp"}},
        {"domain": "light", "service_data": {"entity_id": "light.lamp"}},
        {"domain": 1, "service": "turn_on", "service_data": {"entity_id": "light.lamp"}},
        {"domain": "light", "service": None, "service_data": {"entity_id": "light.lamp"}},
    ],
)
def test_malformed_foreign_call_service_payload_is_ignored(monkeypatch, data):
    """Any integration can fire `call_service`; a payload without str domain/service is no call."""
    ingress = _configured_ingress(monkeypatch)
    ingress.on_call_service(
        _event(SimpleNamespace(id="forged", user_id=None, parent_id=None), data)
    )
    assert ingress._calls == {}


def test_listener_subscribes_to_call_service_and_close_is_idempotent(monkeypatch):
    _ha_core(monkeypatch)
    subscribed = []
    unsubscribed = []

    def listen(event_type, handler):
        subscribed.append((event_type, handler))
        return lambda: unsubscribed.append(event_type)

    ingress, _ = _ingress()
    ingress.close()
    ingress.start(
        SimpleNamespace(bus=SimpleNamespace(async_listen=listen), states=SimpleNamespace())
    )
    assert [event for event, _ in subscribed] == ["call_service"]
    handler = subscribed[0][1]
    while isinstance(handler, partial):  # HA core decides the job type on the unwrapped target
        handler = handler.func
    assert handler._hass_callback
    context = ingress.mint_heima_context()
    subscribed[0][1](_event(context))
    assert ingress.check_heima_call(context.id) == "observed"
    ingress.close()
    ingress.close()
    assert unsubscribed == ["call_service"]


class _Services:
    def __init__(self, ingress=None, *, fire=True, fail=False):
        self.calls = []
        self._ingress = ingress
        self._fire = fire
        self._fail = fail

    async def async_call(self, domain, service, data, *, blocking, return_response, **kw):
        self.calls.append((domain, service, data, kw))
        if self._fire and self._ingress is not None:
            self._ingress.on_call_service(
                _event(kw["context"], {"domain": domain, "service": service, "service_data": data})
            )
        if self._fail:
            raise RuntimeError("service failed")


_STEP = SimpleNamespace(expected_power=True, entity_id="light.lamp", service="light.turn_on")


class _ExactServices:
    """Records the full HA call shape, including the blocking flags."""

    def __init__(self):
        self.calls = []

    async def async_call(self, domain, service, data, **kw):
        self.calls.append((domain, service, data, kw))


@pytest.mark.asyncio
@pytest.mark.parametrize(("power", "service"), [(True, "turn_on"), (False, "turn_off")])
@pytest.mark.parametrize("with_control", [True, False])
async def test_light_call_shape_with_and_without_control(power, service, with_control):
    ingress, _ = _ingress()
    services = _ExactServices()
    apply = HALightApplyService(services, ingress if with_control else None)
    step = SimpleNamespace(expected_power=power, entity_id="light.lamp", service=f"light.{service}")
    check = await apply.apply(step)
    ((domain, called, data, kw),) = services.calls
    assert (domain, called, data) == ("light", service, {"entity_id": "light.lamp"})
    assert (kw["blocking"], kw["return_response"]) == (True, False)
    if with_control:
        assert check == "not_observed"
        assert ingress.is_heima_context(kw["context"].id)
    else:
        assert check == "unchecked"
        assert "context" not in kw
        assert ingress.enabled


@pytest.mark.asyncio
async def test_light_call_runs_under_its_own_heima_context():
    ingress, _ = _ingress()
    services = _Services(ingress)
    assert await HALightApplyService(services, ingress).apply(_STEP) == "observed"
    (domain, service, data, kw) = services.calls[0]
    assert (domain, service, data) == ("light", "turn_on", {"entity_id": "light.lamp"})
    assert ingress.is_heima_context(kw["context"].id)


@pytest.mark.asyncio
async def test_light_call_reports_unobserved_completion():
    ingress, _ = _ingress()
    service = HALightApplyService(_Services(ingress, fire=False), ingress)
    assert await service.apply(_STEP) == "not_observed"
    assert not ingress.enabled


@pytest.mark.asyncio
async def test_failed_light_call_reraises_without_disabling_ingress():
    ingress, _ = _ingress()
    service = HALightApplyService(_Services(ingress, fire=False, fail=True), ingress)
    services = service._services
    with pytest.raises(RuntimeError, match="service failed"):
        await service.apply(_STEP)
    assert ingress.enabled
    context_id = services.calls[0][3]["context"].id
    assert ingress.is_heima_context(context_id)
    with pytest.raises(KeyError):
        ingress.check_heima_call(context_id)


@pytest.mark.parametrize(
    ("control", "heima_context", "pending_match", "origin"),
    [
        (True, True, False, "heima"),
        (True, False, False, "manual"),  # rule 5: device context, no call
        (True, False, True, "heima"),
        (False, True, False, "unknown"),
    ],
)
def test_rule_one_mcdc_heima_context_or_pending_match(
    control, heima_context, pending_match, origin
):
    """Each condition alone flips rule 1; without the ingress no context is Heima's."""
    ingress, _ = _ingress()
    minted = ingress.mint_heima_context()
    expected = []
    owner = SimpleNamespace(
        _control=ingress if control else NoBusControlIngress(),
        _actuator_entities={"lamp": "light.lamp"},
        _apply=SimpleNamespace(
            expects=lambda key, facets: expected.append((key, facets)) or pending_match
        ),
    )
    state = SimpleNamespace(
        state="on",
        context=SimpleNamespace(id=minted.id if heima_context else "device"),
        last_changed=_BASE,
    )
    observation = SimpleNamespace(
        actuator_id="lamp",
        controlled_channel="on_off",
        observed_facets=(("power", "true"),),
    )
    result, user_actor = HAActiveCycle._classify_origin(owner, state, observation)
    proof = "approved_physical_control" if origin == "manual" else "none"
    assert (result.origin, result.proof) == (origin, proof)
    assert user_actor is None
    if not (control and heima_context):
        assert expected == [(("lamp", "on_off"), (("power", "true"),))]


def test_state_without_context_is_physical_after_rule_one():
    ingress, _ = _ingress()
    owner = SimpleNamespace(
        _control=ingress,
        _actuator_entities={"lamp": "light.lamp"},
        _apply=SimpleNamespace(expects=lambda key, facets: False),
    )
    observation = SimpleNamespace(
        actuator_id="lamp", controlled_channel="on_off", observed_facets=()
    )
    state = SimpleNamespace(state="on", last_changed=_BASE)
    assert (
        HAActiveCycle._classify_origin(owner, state, observation)[0].proof
        == "approved_physical_control"
    )


def test_rule_two_consumes_its_context_queued_call_for_the_entity(monkeypatch):
    """CA4-174: the call explaining a rule-2 edge leaves the queue, unblocking rule 5."""
    ingress = _configured_ingress(monkeypatch)
    _call(ingress, "script-context", 0, domain="script", entity_id="script.demo")
    _call(ingress, "script-context", 1)
    edge_at = (_BASE + timedelta(seconds=2)).timestamp()
    script = SimpleNamespace(id="script-context", user_id=None, parent_id=None)
    context, pending = ingress.edge_evidence(script, "light.lamp", edge_at)
    decision = classify_manual_origin(
        heima=False,
        ingress_enabled=True,
        entity_id="light.lamp",
        new_power="on",
        edge_at=edge_at,
        context=context,
        pending=pending,
    )
    assert decision.origin.origin == "external_integration"
    ingress.consume(decision.consumed_call_id, "light.lamp", "on")
    assert ingress.edge_evidence(None, "light.lamp", edge_at)[1] == ()


def test_only_first_calls_and_registered_target_calls_are_retained(monkeypatch):
    ingress = _configured_ingress(monkeypatch)
    _call(ingress, "script-context", 0, domain="script", entity_id="script.demo")
    _call(ingress, "script-context", 1, entity_id="light.unregistered")
    _call(ingress, "script-context", 2)
    assert [call.service for call in ingress._calls.values()] == ["turn_on", "turn_on"]
    assert [call.domain for call in ingress._calls.values()] == ["script", "light"]


def test_identity_lookup_is_queued_only_for_user_calls_targeting_an_actuator(monkeypatch):
    """CA4-175: the temporary HA user id exists only where rule 2/3 can need an actor."""
    ingress = _configured_ingress(monkeypatch)
    _call(ingress, "device", 0)
    _call(ingress, "script-context", 1, user_id="ha-user", domain="script", entity_id="script.demo")
    assert ingress._pending_users == {}


def test_missing_ha_state_queues_an_ambiguous_call(monkeypatch):
    ingress = _configured_ingress(monkeypatch)
    ingress._states = SimpleNamespace(get=lambda _entity_id: None)
    _call(ingress, "dashboard", 0, "toggle")
    _, pending = ingress.edge_evidence(
        None, "light.lamp", (_BASE + timedelta(seconds=1)).timestamp()
    )
    assert pending[0].expected_powers["light.lamp"] is None


def test_no_op_target_does_not_stop_queueing_the_other_targets(monkeypatch):
    ingress = _configured_ingress(monkeypatch)
    powers = {"light.a": "on", "light.b": "off"}
    ingress._states = SimpleNamespace(
        get=lambda entity_id: SimpleNamespace(state=powers[entity_id])
    )
    ingress.configure_entities(frozenset(powers))
    _call(ingress, "dashboard", 0, service_data={"entity_id": ["light.a", "light.b"]})
    at = (_BASE + timedelta(seconds=1)).timestamp()
    assert ingress.edge_evidence(None, "light.a", at)[1] == ()
    assert dict(ingress.edge_evidence(None, "light.b", at)[1][0].expected_powers) == {
        "light.b": "on"
    }


def test_consumption_marks_the_entity_and_keeps_other_contexts_queued(monkeypatch):
    ingress = _configured_ingress(monkeypatch)
    _call(ingress, "other", 0)
    _call(ingress, "script-context", 1, domain="script", entity_id="script.demo")
    at = (_BASE + timedelta(seconds=2)).timestamp()
    script = SimpleNamespace(id="script-context", user_id=None, parent_id=None)
    first = ingress.edge_evidence(script, "light.lamp", at)[0].first_call
    ingress.consume(first.call_id, "light.lamp", "on")
    context, pending = ingress.edge_evidence(script, "light.lamp", at)
    assert context.first_call.consumed_entities == frozenset({"light.lamp"})
    assert [call.context_id for call in pending] == ["other"]


@pytest.mark.asyncio
async def test_actor_lookup_skips_expired_missing_and_system_users_but_resolves_the_rest(
    monkeypatch,
):
    """A call expiring during the lookup, or a non-person user, never stops later lookups."""
    ingress = _configured_ingress(monkeypatch)
    for seconds, user_id in enumerate(("expiring", "missing", "system", "resident")):
        _call(ingress, f"ctx-{user_id}", seconds, user_id=user_id)
    users = {
        "missing": None,
        "system": SimpleNamespace(system_generated=True, is_admin=True),
        "resident": SimpleNamespace(system_generated=False, is_admin=False),
    }

    async def get_user(user_id):
        if user_id == "expiring":
            _call(ingress, "late", 120.5, domain="script", entity_id="script.demo")
            return SimpleNamespace(system_generated=False, is_admin=True)
        return users[user_id]

    persons = stage_persons((), ha_person_ids=frozenset(), ha_user_ids=frozenset())
    await ingress.resolve_actors(
        SimpleNamespace(auth=SimpleNamespace(async_get_user=get_user)), persons
    )
    actors = {
        call.context_id: (call.actor_class, call.user_actor) for call in ingress._calls.values()
    }
    assert "ctx-expiring" not in actors
    assert actors["ctx-missing"] == actors["ctx-system"] == ("system_user", None)
    assert actors["ctx-resident"] == ("user", UserActor("none", False))
    assert ingress._pending_users == {}


def test_reconfiguration_keeps_queues_of_still_registered_entities(monkeypatch):
    ingress = _configured_ingress(monkeypatch)
    _call(ingress, "dashboard", 0)
    ingress.configure_entities(frozenset({"light.lamp", "light.new"}))
    at = (_BASE + timedelta(seconds=1)).timestamp()
    assert [call.context_id for call in ingress.edge_evidence(None, "light.lamp", at)[1]] == [
        "dashboard"
    ]


def test_non_list_entity_id_payload_has_no_explicit_target(monkeypatch):
    """`entity_id` is a string or a list in HA; anything else targets nothing explicitly."""
    ingress = _configured_ingress(monkeypatch)
    _call(ingress, "dashboard", 0, service_data={"entity_id": None})
    assert [call.explicit_targets for call in ingress._calls.values()] == [frozenset()]
