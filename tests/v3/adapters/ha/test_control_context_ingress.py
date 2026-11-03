"""Layer 0 §5.1.1 CA4-171/173: Heima's own HA contexts and the call_service self-check."""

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
from tests.v3.support.no_bus_control import NoBusControlIngress


class _Loop:
    def __init__(self) -> None:
        self.now = 1000.0

    def time(self) -> float:
        return self.now


def _ingress():
    ids = count()
    loop = _Loop()
    return HAControlContextIngress(loop, lambda: SimpleNamespace(id=f"ctx-{next(ids)}")), loop


def _fire(ingress, context_id):
    ingress.on_call_service(SimpleNamespace(context=SimpleNamespace(id=context_id)))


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


def _ha_core(monkeypatch):
    def import_module(name):
        assert name == "homeassistant.core"
        return SimpleNamespace(
            callback=lambda handler: handler,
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
    ingress.on_call_service(SimpleNamespace())
    ingress.on_call_service(SimpleNamespace(context=SimpleNamespace()))
    assert ingress._awaiting == {}


def test_listener_subscribes_to_call_service_and_close_is_idempotent(monkeypatch):
    _ha_core(monkeypatch)
    subscribed = []
    unsubscribed = []

    def listen(event_type, handler):
        subscribed.append((event_type, handler))
        return lambda: unsubscribed.append(event_type)

    ingress, _ = _ingress()
    ingress.close()
    ingress.start(SimpleNamespace(bus=SimpleNamespace(async_listen=listen)))
    assert [event for event, _ in subscribed] == ["call_service"]
    context = ingress.mint_heima_context()
    subscribed[0][1](SimpleNamespace(context=context))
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
            self._ingress.on_call_service(SimpleNamespace(context=kw["context"]))
        if self._fail:
            raise RuntimeError("service failed")


_STEP = SimpleNamespace(expected_power=True, entity_id="light.lamp")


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
    step = SimpleNamespace(expected_power=power, entity_id="light.lamp")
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
        (True, False, False, "unknown"),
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
        _apply=SimpleNamespace(
            expects=lambda key, facets: expected.append((key, facets)) or pending_match
        ),
    )
    state = SimpleNamespace(context=SimpleNamespace(id=minted.id if heima_context else "device"))
    observation = SimpleNamespace(
        actuator_id="lamp", controlled_channel="on_off", observed_facets=(("power", "true"),)
    )
    result = HAActiveCycle._classify_origin(owner, state, observation)
    assert (result.origin, result.proof) == (origin, "none")
    if not (control and heima_context):
        assert expected == [(("lamp", "on_off"), (("power", "true"),))]


def test_rule_one_tolerates_a_state_without_context():
    ingress, _ = _ingress()
    owner = SimpleNamespace(
        _control=ingress, _apply=SimpleNamespace(expects=lambda key, facets: False)
    )
    observation = SimpleNamespace(
        actuator_id="lamp", controlled_channel="on_off", observed_facets=()
    )
    assert HAActiveCycle._classify_origin(owner, object(), observation).origin == "unknown"
