"""Coordinator for Heima runtime."""

# mypy: ignore-errors

from __future__ import annotations

import logging
from collections.abc import Callable
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .actuators import (
    ActuatorCache,
    apply_actuator_delete,
    apply_actuator_upsert,
    is_opening_referenced_by_actuator,
)
from .const import (
    DEFAULT_ACTIVITY_BINDINGS,
    DOMAIN,
    OPT_ACTIVITY_BINDINGS,
    OPT_PEOPLE_ANON,
    OPT_PEOPLE_DEBUG_ALIASES,
    OPT_PEOPLE_NAMED,
    OPT_REACTIONS,
    OPT_ROOMS,
    OPT_SECURITY,
    OPTION_ACTIVITY_BOOTSTRAP_MODE,
    SIGNAL_DISCOVERY_ANALYZER_ID,
    SIGNAL_DISCOVERY_REACTION_TYPE,
)
from .discovery import DiscoveryReport, discover_binding_candidates
from .models import HeimaRuntimeState
from .reconciliation import reconcile_ha_backed_options
from .room_sources import room_occupancy_source_entity_ids, room_signal_entity_id
from .room_topology import (
    TopologyGraphCache,
    apply_room_connection_delete,
    apply_room_connection_upsert,
    apply_room_opening_delete,
    apply_room_opening_upsert,
    apply_room_topology_fields,
)
from .runtime.analyzers import (
    ANOMALY_RULE_CATALOG,
    ActivityAnalyzer,
    AnomalyAnalyzer,
    create_builtin_learning_plugin_registry,
)
from .runtime.analyzers.base import ReactionProposal
from .runtime.behaviors import (
    ActuationRecorderBehavior,
    EventCanonicalizer,
    EventRecorderBehavior,
    HeatingRecorderBehavior,
    LightingRecorderBehavior,
)
from .runtime.checkpoint_store import RuntimeCheckpointStore
from .runtime.context_builder import ContextBuilder
from .runtime.contracts import EventSeverity
from .runtime.engine import HeimaEngine
from .runtime.event_store import EventStore
from .runtime.finding_router import FindingRouter
from .runtime.inference import (
    ACTIVITY_PROPOSAL_TYPE,
    ActivityInferenceModule,
    ApprovalActor,
    ApprovalDecision,
    ApprovalRecord,
    ApprovalStore,
    HeatingPreferenceModule,
    HouseSnapshot,
    HouseStateInferenceModule,
    LearnedHouseStateCandidate,
    LearnedRoomContextCandidate,
    LightingPatternModule,
    OccupancyInferenceModule,
    RoomContextModule,
    RoomStateCorrelationModule,
    SnapshotStore,
    WeekdayStateModule,
)
from .runtime.inference.approval_store import (
    HOUSE_STATE_PROPOSAL_TYPE,
    activity_context_key,
    activity_context_snapshot,
)
from .runtime.outcome_tracker import OutcomeTracker
from .runtime.plugin_contracts import AnomalySignal
from .runtime.proposal_engine import ActivityProposal, ProposalBatchActionResult, ProposalEngine
from .runtime.proposal_lifecycle_store import ProposalLifecycleStore
from .runtime.room_context import RoomDeviceContextBuilder
from .runtime.runtime_confirmation import (
    RuntimeActionRequest,
    RuntimeRequestStatus,
    resolve_execution_policy_config,
)
from .runtime.runtime_confirmation_controller import RuntimeConfirmationController
from .runtime.scheduler import RuntimeScheduler
from .runtime.semantic_policies import BUILTIN_SEMANTIC_RULES
from .runtime.signal_discovery import (
    HAEntityDescriptor,
    SignalDiscoveryAudit,
    SignalOptionsPatch,
    SignalSuggestion,
    apply_signal_options_patch,
)
from .validation import ValidationIssue, ValidationReport, build_validation_report

_LOGGER = logging.getLogger(__name__)
_PROPOSAL_RUN_INTERVAL_S = 6 * 60 * 60
_ANALYZE_INTERVAL_S = 6 * 60 * 60
_PERIODIC_FALLBACK_S = 300
_DEBOUNCE_BY_CLASS: dict[str, float] = {
    "presence": 5.0,
    "room_occupancy": 1.0,
    "motion": 3.0,
    "door_window": 2.0,
    "power_threshold": 5.0,
    "calendar": 0.0,
    "override": 0.0,
    "weather": 10.0,
    "outdoor_lux": 60.0,
}

PROMOTION_ACTION_APPROVE_AUTO_APPLY = "heima.promotion.approve_auto_apply"
PROMOTION_ACTION_DISMISS_NOT_NOW = "heima.promotion.dismiss_not_now"
PROMOTION_ACTION_DISABLE_FUTURE_PROMPTS = "heima.promotion.disable_future_prompts"
_ENVIRONMENTAL_ENTITY_TOKENS = (
    "lux",
    "illuminance",
    "temperature",
    "temp",
    "humidity",
    "co2",
    "co_2",
    "carbon_dioxide",
)


def _execution_policy_profiles_from_reactions(reactions: dict[str, Any] | None) -> dict[str, Any]:
    profiles = dict(reactions or {}).get("execution_policy_profiles")
    return dict(profiles) if isinstance(profiles, dict) else {}


def _set_reaction_execution_policy_mode(
    cfg: dict[str, Any],
    *,
    mode: str,
    now: str,
) -> dict[str, Any]:
    if str(cfg.get("execution_policy_ref") or "").strip():
        override = cfg.get("execution_policy_override")
        override = dict(override) if isinstance(override, dict) else {}
        override["mode"] = mode
        override["promoted_from_confirmation"] = True
        override["promoted_at"] = now
        cfg["execution_policy_override"] = override
        return cfg

    execution_policy = cfg.get("execution_policy")
    execution_policy = dict(execution_policy) if isinstance(execution_policy, dict) else {}
    execution_policy["mode"] = mode
    execution_policy["promoted_from_confirmation"] = True
    execution_policy["promoted_at"] = now
    cfg["execution_policy"] = execution_policy
    return cfg


def _set_reaction_promotion_disabled(cfg: dict[str, Any], *, now: str) -> dict[str, Any]:
    target_key = (
        "execution_policy_override"
        if str(cfg.get("execution_policy_ref") or "").strip()
        else "execution_policy"
    )
    execution_policy = cfg.get(target_key)
    execution_policy = dict(execution_policy) if isinstance(execution_policy, dict) else {}
    promotion = execution_policy.get("promotion")
    promotion = dict(promotion) if isinstance(promotion, dict) else {}
    promotion["enabled"] = False
    promotion["disabled_reason"] = "admin_declined_permanently"
    promotion["disabled_at"] = now
    execution_policy["promotion"] = promotion
    cfg[target_key] = execution_policy
    return cfg


def _learning_module_threshold_kwargs(
    learning_config: dict[str, Any],
    module_id: str,
    *,
    confidence_threshold: bool = True,
) -> dict[str, Any]:
    """Return valid constructor threshold overrides for one learning module."""
    kwargs: dict[str, Any] = {}
    min_support = _positive_int_option(learning_config.get(f"{module_id}_min_support"))
    if min_support is not None:
        kwargs["min_support"] = min_support
    if module_id == "house_state_inference":
        rich_min_support = _positive_int_option(
            learning_config.get("house_state_inference_rich_min_support")
        )
        if rich_min_support is not None:
            kwargs["rich_min_support"] = rich_min_support
        minimal_min_support = _positive_int_option(
            learning_config.get("house_state_inference_minimal_min_support")
        )
        if minimal_min_support is not None:
            kwargs["minimal_min_support"] = minimal_min_support
    if confidence_threshold:
        threshold = _unit_float_option(learning_config.get(f"{module_id}_confidence_threshold"))
        if threshold is not None:
            kwargs["confidence_threshold"] = threshold
    return kwargs


def _positive_int_option(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed_float = float(value)
    except (TypeError, ValueError):
        return None
    if not parsed_float.is_integer():
        return None
    parsed = int(parsed_float)
    return parsed if parsed >= 1 else None


def _bool_option(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        token = value.strip().lower()
        if token in {"1", "true", "yes", "on", "enable", "enabled"}:
            return True
        if token in {"0", "false", "no", "off", "disable", "disabled", ""}:
            return False
    if isinstance(value, int | float):
        return value != 0
    return False


def _unit_float_option(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if 0.0 <= parsed <= 1.0 else None


class HeimaCoordinator(DataUpdateCoordinator[HeimaRuntimeState]):
    """Owns the Heima runtime engine instance."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass=hass,
            logger=_LOGGER,
            name=DOMAIN,
            update_interval=None,  # push-based
        )
        self.entry = entry
        self.engine = HeimaEngine(hass, entry)
        for plugin in self.engine.builtin_domain_plugins():
            self.engine.register_plugin(plugin)
        self.engine.finalize_dag()
        for check in self.engine.builtin_invariant_checks():
            self.engine.register_invariant_check(check)
        self._event_store = EventStore(hass)
        self._context_builder = ContextBuilder(hass, self._get_learning_config(entry))
        self.engine.set_context_builder(self._context_builder)
        self._outcome_tracker = OutcomeTracker()
        self.engine.set_outcome_tracker(self._outcome_tracker)
        self._event_recorder = EventRecorderBehavior(hass, self._event_store, self._context_builder)
        self.engine.register_behavior(self._event_recorder)
        self.engine.set_event_recorder(self._event_recorder)
        self.engine.register_behavior(
            HeatingRecorderBehavior(hass, self._event_store, self._context_builder)
        )
        self._lighting_recorder = LightingRecorderBehavior(
            hass,
            self._event_store,
            self._context_builder,
            entry,
            lambda: self.engine.lighting_recent_apply_state,
        )
        self.engine.register_behavior(self._lighting_recorder)
        self.engine.register_behavior(
            ActuationRecorderBehavior(
                hass,
                self._event_store,
                self._context_builder,
                entry,
            )
        )
        self.engine.register_behavior(
            EventCanonicalizer(
                hass,
                self._event_store,
                self._context_builder,
                entry,
            )
        )
        self._house_snapshot_store = SnapshotStore(hass)
        self._runtime_checkpoint_store = RuntimeCheckpointStore(hass)
        self.engine.set_runtime_checkpoint_store(self._runtime_checkpoint_store)
        self._learning_plugin_registry = self._build_learning_plugin_registry(entry)
        self._proposal_lifecycle_store = ProposalLifecycleStore(hass)
        self._proposal_engine = ProposalEngine(
            hass,
            self._event_store,
            learning_plugin_registry=self._learning_plugin_registry,
            configured_reactions_provider=lambda: dict(
                (((entry.options or {}).get("reactions") or {}).get("configured") or {})
            ),
            sensor_writer=self._write_proposals_sensor,
            lifecycle_store=self._proposal_lifecycle_store,
        )
        self.engine.set_proposal_engine(self._proposal_engine)
        for plugin in self._learning_plugin_registry.analyzers():
            self._proposal_engine.register_analyzer(plugin)
        learning_config = dict(entry.options.get("learning", {}))
        activity_bootstrap_mode = _bool_option(
            learning_config.get(OPTION_ACTIVITY_BOOTSTRAP_MODE, False)
        )
        self._activity_analyzer = ActivityAnalyzer(
            self._house_snapshot_store,
            bootstrap_mode=activity_bootstrap_mode,
        )
        self._proposal_engine.register_analyzer(self._activity_analyzer)
        self._signal_discovery_audit = SignalDiscoveryAudit()
        self._pending_signal_suggestions: list[SignalSuggestion] = []
        self._anomaly_analyzer = AnomalyAnalyzer(
            options_provider=lambda: dict(self.entry.options or {}),
            inference_diagnostics_provider=self._house_state_inference_diagnostics,
        )
        self._finding_router = FindingRouter(
            proposal_engine=self._proposal_engine,
            anomaly_handler=self._async_handle_anomaly_finding,
        )
        self._approval_store = ApprovalStore(hass)
        self._room_context_builder = RoomDeviceContextBuilder(hass, self.engine._normalizer)
        self.engine.set_room_context_builder(self._room_context_builder)
        self._room_topology_cache = TopologyGraphCache()
        self.engine.set_room_topology_cache(self._room_topology_cache)
        self._actuator_cache = ActuatorCache()
        self.engine.set_actuator_cache(self._actuator_cache)
        self._weekday_module = WeekdayStateModule(
            **_learning_module_threshold_kwargs(
                learning_config,
                WeekdayStateModule.module_id,
            )
        )
        self._heating_module = HeatingPreferenceModule(
            **_learning_module_threshold_kwargs(
                learning_config,
                HeatingPreferenceModule.module_id,
            )
        )
        self._house_state_module = HouseStateInferenceModule(
            **_learning_module_threshold_kwargs(
                learning_config,
                HouseStateInferenceModule.module_id,
            )
        )
        activity_module_kwargs = _learning_module_threshold_kwargs(
            learning_config,
            ActivityInferenceModule.module_id,
        )
        self._activity_module = ActivityInferenceModule(
            **activity_module_kwargs,
            explicit_min_support="min_support" in activity_module_kwargs,
            bootstrap_mode=activity_bootstrap_mode,
        )
        self._lighting_pattern_module = LightingPatternModule(
            **_learning_module_threshold_kwargs(
                learning_config,
                LightingPatternModule.module_id,
            )
        )
        self._room_state_correlation_module = RoomStateCorrelationModule(
            **_learning_module_threshold_kwargs(
                learning_config,
                RoomStateCorrelationModule.module_id,
            )
        )
        self._room_context_module = RoomContextModule(
            **_learning_module_threshold_kwargs(
                learning_config,
                RoomContextModule.module_id,
            )
        )
        self._occupancy_inference_module = OccupancyInferenceModule(
            **_learning_module_threshold_kwargs(
                learning_config,
                OccupancyInferenceModule.module_id,
            )
        )
        self._sync_occupancy_inference_rooms()
        self.engine.set_snapshot_store(self._house_snapshot_store)
        self.engine.register_learning_module(self._weekday_module)
        self.engine.register_learning_module(self._heating_module)
        self.engine.register_learning_module(self._house_state_module)
        self.engine.register_learning_module(self._activity_module)
        self.engine.register_learning_module(self._lighting_pattern_module)
        self.engine.register_learning_module(self._room_state_correlation_module)
        self.engine.register_learning_module(self._room_context_module)
        self.engine.register_learning_module(self._occupancy_inference_module)
        self._unsub_analyze_tick = None
        self._unsub_proposal_tick = None
        self._unsub_periodic_fallback = None
        self._unsub_state_changed = None
        self._unsub_signal_discovery_registry = None
        self._unsub_room_context_registry = None
        self._unsub_signal_discovery_audit = None
        self._debounce_handles: dict[str, Callable[[], None]] = {}
        self._pending_eval_reasons: dict[str, str] = {}
        self._eval_pending = False
        self._eval_running = False
        self._power_threshold_last_values: dict[str, float] = {}
        self._last_anomaly: dict[str, Any] | None = None
        self._last_invariant_violation: dict[str, Any] | None = None
        self._last_diagnostics: dict[str, Any] = {}
        self._notified_installer_alert_keys: set[str] = set()
        self._notified_house_state_proposal_keys: set[str] = set()
        self._notified_activity_proposal_keys: set[str] = set()
        self.last_options_snapshot: dict = dict(entry.options)
        self._scheduler = RuntimeScheduler(
            hass,
            entry_id=entry.entry_id,
            on_job_due=self._async_handle_scheduled_job,
        )
        self._runtime_confirmation = RuntimeConfirmationController(
            hass,
            apply_handler=self.engine.async_apply_runtime_confirmation_request,
            event_pipeline=self.engine.event_pipeline,
            notifications_config_provider=lambda: self.engine.notifications_config,
            outcome_handler=self._record_runtime_confirmation_outcome,
        )
        self.engine.set_runtime_confirmation_request_handler(
            self._runtime_confirmation.async_create_request
        )
        self._ha_backed_reconciliation_summary: dict[str, object] = {}
        self.data = HeimaRuntimeState(
            health_ok=True,
            health_reason="booting",
            house_state="unknown",
            house_state_reason="",
            last_decision="",
            last_action="",
        )

    @property
    def scheduler(self) -> RuntimeScheduler:
        return self._scheduler

    @property
    def proposal_engine(self) -> ProposalEngine:
        return self._proposal_engine

    @property
    def learning_plugin_registry(self):
        return self._learning_plugin_registry

    @property
    def finding_router(self) -> FindingRouter:
        return self._finding_router

    async def _async_update_data(self) -> HeimaRuntimeState:
        """Return current runtime state for coordinator refreshes.

        Heima is push-driven: state updates are produced by explicit runtime calls.
        """
        return self.data

    async def async_initialize(self) -> None:
        """Initialize runtime and publish base state."""
        summary, changed = await self._async_reconcile_ha_backed_objects()
        await self._event_store.async_load()
        await self._house_snapshot_store.async_load()
        await self._runtime_checkpoint_store.async_load()
        self.engine.restore_runtime_from_checkpoint()
        await self._approval_store.async_load()
        self._sync_house_state_approval_state()
        self._sync_activity_approval_state()
        await self._proposal_engine.async_initialize()
        await self.engine.async_initialize()
        await self._runtime_confirmation.async_initialize()
        if changed:
            await self.engine.async_reload_options(
                self.entry, changed_keys={"people_named", "rooms"}
            )
        await self._proposal_engine.async_run()
        await self._async_run_signal_discovery_audit()
        await self._async_evaluate_semantic_policies()
        await self._async_evaluate_signal_discovery()
        await self._async_apply_accepted_signal_patches()
        await self._async_notify_pending_activity_proposals()
        self._write_event_store_sensor()
        self._sync_health_sensor()
        self._schedule_proposal_tick()
        self._schedule_analyze_tick()
        self._subscribe_state_changes()
        self._subscribe_signal_discovery_registry_updates()
        self._subscribe_room_context_registry_updates()
        self._schedule_periodic_fallback()
        self._sync_scheduler()
        self.data = HeimaRuntimeState(
            health_ok=self.engine.health.ok,
            health_reason=self.engine.health.reason,
            house_state=self.engine.snapshot.house_state,
            house_state_reason=self.engine.state.get_sensor("heima_house_state_reason") or "",
            last_decision="initialized",
            last_action="",
        )
        if changed:
            await self._async_emit_reconciliation_events(summary)
        await self.async_refresh()

    def _get_learning_config(self, entry: ConfigEntry) -> dict:
        return {
            "learning": dict(entry.options.get("learning", {})),
            "rooms": list(entry.options.get("rooms", [])),
        }

    def _build_learning_plugin_registry(self, entry: ConfigEntry):
        learning = dict(entry.options.get("learning", {}))
        raw_families = learning.get("enabled_plugin_families")
        enabled_families = (
            {str(item).strip() for item in raw_families if str(item).strip()}
            if isinstance(raw_families, list)
            else None
        )
        return create_builtin_learning_plugin_registry(
            enabled_families=enabled_families,
            learning_config=learning,
        )

    async def _async_handle_anomaly_finding(self, signal: AnomalySignal) -> None:
        await self.engine.async_emit_external_event(
            event_type=f"anomaly.{signal.anomaly_type}",
            key=f"anomaly.{signal.anomaly_type}",
            severity=signal.severity,
            title="Learning anomaly",
            message=signal.description,
            context={
                "anomaly_type": signal.anomaly_type,
                "confidence": signal.confidence,
                **dict(signal.context),
            },
        )
        await self._async_handle_last_installer_alert()
        self._sync_health_sensor()

    async def async_reload_options(self, *, changed_keys: set[str] | None = None) -> None:
        """Reload options and refresh state."""
        await self.engine.async_reload_options(self.entry, changed_keys=changed_keys)
        self._context_builder.update_config(self._get_learning_config(self.entry))
        self._sync_occupancy_inference_rooms()
        self._learning_plugin_registry = self._build_learning_plugin_registry(self.entry)
        self._proposal_engine.set_learning_plugin_registry(self._learning_plugin_registry)
        self._proposal_engine.set_analyzers(list(self._learning_plugin_registry.analyzers()))
        await self._async_evaluate_semantic_policies()
        await self._async_run_signal_discovery_audit()
        await self._async_evaluate_signal_discovery()
        await self._async_apply_accepted_signal_patches()
        self._resubscribe_state_changes()
        self._sync_scheduler()
        self.data = HeimaRuntimeState(
            health_ok=self.engine.health.ok,
            health_reason=self.engine.health.reason,
            house_state=self.engine.snapshot.house_state,
            house_state_reason=self.engine.state.get_sensor("heima_house_state_reason") or "",
            last_decision="options_reloaded",
            last_action="",
        )
        await self.async_refresh()

    @property
    def ha_backed_reconciliation_summary(self) -> dict[str, object]:
        return dict(self._ha_backed_reconciliation_summary)

    async def async_discover_entities(self) -> DiscoveryReport:
        """Return installer-reviewable HA entity discovery suggestions."""
        entity_registry = er.async_get(self.hass)
        device_registry = dr.async_get(self.hass)
        area_registry = ar.async_get(self.hass)
        entity_entries = list(getattr(entity_registry, "entities", {}).values())
        state_by_entity = {
            str(getattr(state, "entity_id", "") or ""): state
            for state in self._safe_all_states()
            if str(getattr(state, "entity_id", "") or "")
        }
        return discover_binding_candidates(
            entity_entries=entity_entries,
            device_entries=dict(getattr(device_registry, "devices", {}) or {}),
            area_entries={
                str(getattr(area, "id", "") or ""): area
                for area in getattr(area_registry, "async_list_areas", lambda: [])()
                if str(getattr(area, "id", "") or "")
            },
            state_by_entity=state_by_entity,
        )

    async def async_run_signal_discovery(self) -> list[SignalSuggestion]:
        """Run signal discovery audit immediately and submit any new suggestions."""
        await self._async_run_signal_discovery_audit()
        await self._async_evaluate_signal_discovery()
        return list(self._pending_signal_suggestions)

    async def async_request_evaluation(self, reason: str) -> None:
        """Request an evaluation cycle."""
        snapshot = await self.engine.async_evaluate(reason=reason)
        self.data = HeimaRuntimeState(
            health_ok=self.engine.health.ok,
            health_reason=self.engine.health.reason,
            house_state=snapshot.house_state,
            house_state_reason=self.engine.state.get_sensor("heima_house_state_reason") or "",
            last_decision=f"evaluation_requested:{reason}",
            last_action="",
        )
        self._sync_scheduler()
        await self._async_handle_last_installer_alert()
        self._sync_health_sensor()
        await self.async_refresh()

    async def async_emit_event(
        self,
        *,
        event_type: str,
        key: str,
        severity: EventSeverity,
        title: str,
        message: str,
        context: dict | None = None,
        reason: str = "service:notify_event",
    ) -> bool:
        """Emit an event through the engine pipeline and refresh coordinator state."""
        emitted = await self.engine.async_emit_external_event(
            event_type=event_type,
            key=key,
            severity=severity,
            title=title,
            message=message,
            context=context or {},
        )
        self.data = HeimaRuntimeState(
            health_ok=self.engine.health.ok,
            health_reason=self.engine.health.reason,
            house_state=self.engine.snapshot.house_state,
            house_state_reason=self.engine.state.get_sensor("heima_house_state_reason") or "",
            last_decision=f"{reason}:{'emitted' if emitted else 'suppressed'}",
            last_action="event_emitted" if emitted else "event_suppressed",
        )
        await self._async_handle_last_installer_alert()
        self._sync_health_sensor()
        await self.async_refresh()
        return emitted

    async def async_set_house_state_override(self, *, mode: str, enabled: bool) -> str:
        """Set or clear the runtime-only final house-state override."""
        action, previous, current = self.engine.set_house_state_override(
            mode=mode,
            enabled=enabled,
            source="service:heima.set_mode",
        )
        await self.engine.async_emit_external_event(
            event_type="system.house_state_override_changed",
            key=(
                "system.house_state_override_changed:"
                f"{previous or 'none'}->{current or 'none'}:{action}"
            ),
            severity="info",
            title="House-state override changed",
            message=(
                f"House-state override {action}: {previous or 'none'} -> {current or 'none'}."
            ),
            context={
                "previous": previous,
                "current": current,
                "source": "service:heima.set_mode",
                "action": action,
            },
        )
        snapshot = await self.engine.async_evaluate(reason=f"service:set_mode:{mode}:{enabled}")
        self.data = HeimaRuntimeState(
            health_ok=self.engine.health.ok,
            health_reason=self.engine.health.reason,
            house_state=snapshot.house_state,
            house_state_reason=self.engine.state.get_sensor("heima_house_state_reason") or "",
            last_decision=f"evaluation_requested:service:set_mode:{mode}:{enabled}",
            last_action=f"house_state_override:{action}",
        )
        self._sync_scheduler()
        await self._async_handle_last_installer_alert()
        self._sync_health_sensor()
        await self.async_refresh()
        return action

    async def async_reset_learning_data(self) -> None:
        """Reset learning event/proposal stores and refresh runtime sensors."""
        await self._event_store.async_clear()
        await self._event_store.async_flush()
        await self._house_snapshot_store.async_clear()
        await self._house_snapshot_store.async_flush()
        await self._proposal_engine.async_clear()
        await self._proposal_lifecycle_store.async_clear()
        await self._approval_store.async_clear()
        await self._approval_store.async_flush()
        self._sync_house_state_approval_state()
        self._sync_activity_approval_state()
        if hasattr(self, "_notified_house_state_proposal_keys"):
            self._notified_house_state_proposal_keys.clear()
        if hasattr(self, "_notified_activity_proposal_keys"):
            self._notified_activity_proposal_keys.clear()
        self.engine.reset_learning_state()
        self._write_event_store_sensor()
        self._last_diagnostics = {}
        self._sync_health_sensor()
        await self.async_refresh()

    async def async_run_learning_now(self) -> None:
        """Run learning analyzers immediately and refresh exposed state."""
        await self._async_analyze_inference_modules()
        await self._proposal_engine.async_run()
        await self._async_notify_pending_activity_proposals()
        self._write_event_store_sensor()
        self._sync_health_sensor()
        await self.async_refresh()

    async def async_review_proposal(
        self,
        proposal_id: str,
        decision: ApprovalDecision,
        approved_by: ApprovalActor,
    ) -> bool:
        """Review one proposal by dispatching on the proposal's own type."""
        proposal = self._proposal_engine.proposal_by_id(proposal_id)
        proposal_type = _proposal_review_type(proposal)
        if proposal_type == HOUSE_STATE_PROPOSAL_TYPE:
            return await self.async_review_house_state_proposal(
                proposal_id,
                decision=decision,
                approved_by=approved_by,
            )
        if proposal_type == ACTIVITY_PROPOSAL_TYPE:
            return await self.async_review_activity_proposal(
                proposal_id,
                decision=decision,
                approved_by=approved_by,
            )
        if proposal_type == SIGNAL_DISCOVERY_REACTION_TYPE:
            return await self.async_review_signal_discovery_proposal(
                proposal_id,
                decision=decision,
            )
        return False

    async def async_review_house_state_proposal(
        self,
        proposal_id: str,
        decision: ApprovalDecision,
        approved_by: ApprovalActor,
    ) -> bool:
        """Review a proposal and persist house-state approval decisions when applicable."""
        proposal = self._proposal_engine.proposal_by_id(proposal_id)
        if proposal is None:
            return False

        record = None
        if proposal.reaction_type == HOUSE_STATE_PROPOSAL_TYPE:
            record = _approval_record_from_house_state_proposal(
                proposal,
                decision=decision,
                approved_by=approved_by,
            )
            if record is None:
                return False

        if decision == "approved":
            updated = await self._proposal_engine.async_accept_proposal(proposal_id)
        elif decision == "rejected":
            updated = await self._proposal_engine.async_reject_proposal(proposal_id)
        else:
            return False
        if not updated:
            return False

        if record is not None:
            await self._approval_store.async_record(record)
            await self._approval_store.async_flush()
            self._sync_house_state_approval_state()
            if proposal.identity_key:
                self._notified_house_state_proposal_keys.discard(proposal.identity_key)

        return True

    async def async_review_house_state_proposal_batch(
        self,
        proposal_ids: list[str] | tuple[str, ...],
        *,
        decision: ApprovalDecision,
        approved_by: ApprovalActor,
        dismiss_similar: bool = False,
    ) -> ProposalBatchActionResult:
        """Review multiple house-state proposal representatives as one explicit action."""

        proposals_before = {
            str(proposal_id): self._proposal_engine.proposal_by_id(str(proposal_id))
            for proposal_id in proposal_ids
            if str(proposal_id or "").strip()
        }
        if decision == "approved":
            result = await self._proposal_engine.async_accept_proposals(list(proposals_before))
        elif decision == "rejected" and dismiss_similar:
            result = await self._proposal_engine.async_dismiss_similar_proposals(
                list(proposals_before)
            )
            for proposal_id in result.applied_ids:
                proposals_before.setdefault(
                    proposal_id, self._proposal_engine.proposal_by_id(proposal_id)
                )
        elif decision == "rejected":
            result = await self._proposal_engine.async_reject_proposals(list(proposals_before))
        else:
            return ProposalBatchActionResult(
                action="review_house_state_batch",
                requested_ids=tuple(proposals_before),
                applied_ids=(),
                ineligible_ids=tuple(proposals_before),
            )

        recorded = False
        for proposal_id in result.applied_ids:
            proposal = proposals_before.get(proposal_id)
            if proposal is None:
                proposal = self._proposal_engine.proposal_by_id(proposal_id)
            if not isinstance(proposal, ReactionProposal):
                continue
            if proposal.reaction_type != HOUSE_STATE_PROPOSAL_TYPE:
                continue
            record = _approval_record_from_house_state_proposal(
                proposal,
                decision=decision,
                approved_by=approved_by,
            )
            if record is None:
                continue
            await self._approval_store.async_record(record)
            recorded = True
            if proposal.identity_key:
                self._notified_house_state_proposal_keys.discard(proposal.identity_key)

        if recorded:
            await self._approval_store.async_flush()
            self._sync_house_state_approval_state()

        return result

    async def async_review_activity_proposal(
        self,
        proposal_id: str,
        decision: ApprovalDecision,
        approved_by: ApprovalActor,
    ) -> bool:
        """Review a composite activity proposal and persist its approval decision."""
        proposal = self._proposal_engine.proposal_by_id(proposal_id)
        if not isinstance(proposal, ActivityProposal):
            return False
        if proposal.proposal_type != ACTIVITY_PROPOSAL_TYPE:
            return False

        record = _approval_record_from_activity_proposal(
            proposal,
            decision=decision,
            approved_by=approved_by,
        )
        if record is None:
            return False

        if decision == "approved":
            updated = await self._proposal_engine.async_accept_proposal(proposal_id)
        elif decision == "rejected":
            updated = await self._proposal_engine.async_reject_proposal(proposal_id)
        else:
            return False
        if not updated:
            return False

        await self._approval_store.async_record(record)
        await self._approval_store.async_flush()
        self._sync_activity_approval_state()
        if proposal.identity_key:
            self._notified_activity_proposal_keys.discard(proposal.identity_key)
        return True

    async def async_review_signal_discovery_proposal(
        self,
        proposal_id: str,
        decision: ApprovalDecision,
    ) -> bool:
        """Review a signal discovery proposal without mutating reaction config."""
        proposal = self._proposal_engine.proposal_by_id(proposal_id)
        if not isinstance(proposal, ReactionProposal):
            return False
        if proposal.analyzer_id != SIGNAL_DISCOVERY_ANALYZER_ID:
            return False

        if decision == "approved":
            updated = await self._proposal_engine.async_accept_proposal(proposal_id)
        elif decision == "rejected":
            updated = await self._proposal_engine.async_reject_proposal(proposal_id)
        else:
            return False
        if not updated:
            return False

        if proposal.identity_key:
            self._notified_installer_alert_keys.discard(proposal.identity_key)
        return True

    async def async_upsert_configured_reactions(
        self,
        configured_updates: dict[str, dict],
        *,
        label_updates: dict[str, str] | None = None,
    ) -> None:
        """Merge configured reactions into entry options for live-test harnesses."""
        options = dict(self.entry.options)
        reactions = dict(options.get("reactions", {}))
        configured = dict(reactions.get("configured", {}))
        labels = dict(reactions.get("labels", {}))

        for reaction_id, cfg in configured_updates.items():
            if not isinstance(cfg, dict):
                continue
            configured[str(reaction_id)] = dict(cfg)
        for reaction_id, label in (label_updates or {}).items():
            text = str(label).strip()
            if text:
                labels[str(reaction_id)] = text

        reactions["configured"] = configured
        reactions["labels"] = labels
        options["reactions"] = reactions
        self.hass.config_entries.async_update_entry(self.entry, options=options)

    async def async_review_runtime_promotion(
        self,
        reaction_id: str,
        action: str,
    ) -> bool:
        """Apply an HA-admin-gated runtime promotion decision."""
        target_id = str(reaction_id or "").strip()
        action_id = str(action or "").strip()
        if action_id not in {
            PROMOTION_ACTION_APPROVE_AUTO_APPLY,
            PROMOTION_ACTION_DISMISS_NOT_NOW,
            PROMOTION_ACTION_DISABLE_FUTURE_PROMPTS,
        }:
            return False

        options = deepcopy(dict(self.entry.options))
        reactions = dict(options.get("reactions", {}))
        configured = dict(reactions.get("configured", {}))
        cfg = dict(configured.get(target_id, {}))
        if not cfg:
            return False
        reviews = dict(reactions.get("promotion_reviews", {}))
        review = dict(reviews.get(target_id, {}))
        if str(review.get("status") or "") != "pending_admin_review":
            return False

        now = datetime.now(UTC).isoformat()
        if action_id == PROMOTION_ACTION_APPROVE_AUTO_APPLY:
            cfg = _set_reaction_execution_policy_mode(cfg, mode="auto_apply", now=now)
            configured[target_id] = cfg
            review["status"] = "approved"
            review["approved_at"] = now
            review["target_mode"] = "auto_apply"
        elif action_id == PROMOTION_ACTION_DISMISS_NOT_NOW:
            dismiss_count = int(review.get("promotion_dismiss_count") or 0) + 1
            review["status"] = "dismissed_not_now"
            review["promotion_dismiss_count"] = dismiss_count
            review["last_promotion_dismissed_at"] = now
            review["reminder_due"] = False
            review.pop("next_reminder_after", None)
        else:
            cfg = _set_reaction_promotion_disabled(cfg, now=now)
            configured[target_id] = cfg
            review["status"] = "disabled_future_prompts"
            review["disabled_at"] = now
            review["target_mode"] = "auto_apply"

        reviews[target_id] = review
        reactions["configured"] = configured
        reactions["promotion_reviews"] = reviews
        options["reactions"] = reactions
        self.hass.config_entries.async_update_entry(self.entry, options=options)
        return True

    def _apply_options_mutation(
        self,
        new_options: dict[str, Any] | None,
        issues: tuple[Any, ...],
    ) -> tuple[bool, tuple[dict[str, Any], ...]]:
        """Persist a topology/actuator mutation, or report the blocking issues that rejected it."""
        if new_options is None:
            return False, tuple(issue.as_dict() for issue in issues)
        self.hass.config_entries.async_update_entry(self.entry, options=new_options)
        return True, ()

    async def async_set_room_topology_fields(
        self,
        *,
        room_id: str,
        room_type: str | None = None,
        floor: int | None = None,
    ) -> tuple[bool, tuple[dict[str, Any], ...]]:
        """Set topology fields (room_type/floor) on an existing room, admin-editor entry point."""
        new_options, issues = apply_room_topology_fields(
            dict(getattr(self.entry, "options", {}) or {}),
            room_id=room_id,
            room_type=room_type,
            floor=floor,
        )
        return self._apply_options_mutation(new_options, issues)

    async def async_upsert_room_opening(
        self,
        *,
        opening_id: str | None,
        room_id: str,
        opening_type: str,
        orientation: str | None = None,
        entity_id: str | None = None,
    ) -> tuple[bool, tuple[dict[str, Any], ...]]:
        """Create or replace one Opening, admin-editor entry point."""
        new_options, issues = apply_room_opening_upsert(
            dict(getattr(self.entry, "options", {}) or {}),
            opening_id=opening_id,
            room_id=room_id,
            type=opening_type,
            orientation=orientation,
            entity_id=entity_id,
        )
        return self._apply_options_mutation(new_options, issues)

    async def async_delete_room_opening(
        self,
        *,
        opening_id: str,
    ) -> tuple[bool, tuple[dict[str, Any], ...]]:
        """Delete one Opening, admin-editor entry point.

        Blocked if a Connection still references it (via `validate_topology`, `room_topology.py`'s
        own concern) or if an Actuator does (checked here: `actuators.py` stays unaware of
        `room_topology.py`, so this referential-integrity check can only live at this layer,
        the same way it's stated in `docs/specs/core/actuator_registry_spec.md`).
        """
        options = dict(getattr(self.entry, "options", {}) or {})
        normalized_opening_id = str(opening_id or "").strip()
        if normalized_opening_id and is_opening_referenced_by_actuator(
            options, normalized_opening_id
        ):
            return False, (
                ValidationIssue(
                    key=f"topology.opening.{normalized_opening_id}.referenced_by_actuator",
                    severity="error",
                    title="Opening is referenced by an Actuator",
                    description=(
                        f"Opening '{normalized_opening_id}' is referenced by an Actuator and "
                        "cannot be deleted."
                    ),
                    capability="room_topology",
                ).as_dict(),
            )
        new_options, issues = apply_room_opening_delete(
            options,
            opening_id=opening_id,
        )
        return self._apply_options_mutation(new_options, issues)

    async def async_upsert_room_connection(
        self,
        *,
        connection_id: str | None,
        opening_id: str,
        room_b: str,
        access_type: str | None = None,
        connection_type_override: str | None = None,
    ) -> tuple[bool, tuple[dict[str, Any], ...]]:
        """Create or replace one Connection, admin-editor entry point."""
        new_options, issues = apply_room_connection_upsert(
            dict(getattr(self.entry, "options", {}) or {}),
            connection_id=connection_id,
            opening_id=opening_id,
            room_b=room_b,
            access_type=access_type,
            connection_type_override=connection_type_override,
        )
        return self._apply_options_mutation(new_options, issues)

    async def async_delete_room_connection(
        self,
        *,
        connection_id: str,
    ) -> tuple[bool, tuple[dict[str, Any], ...]]:
        """Delete one Connection, admin-editor entry point."""
        new_options, issues = apply_room_connection_delete(
            dict(getattr(self.entry, "options", {}) or {}),
            connection_id=connection_id,
        )
        return self._apply_options_mutation(new_options, issues)

    async def async_upsert_actuator(
        self,
        *,
        actuator_id: str | None,
        entity_id: str,
        room_id: str,
        opening_id: str | None = None,
        display_name: str | None = None,
    ) -> tuple[bool, tuple[dict[str, Any], ...]]:
        """Create or replace one Actuator, admin-editor entry point."""
        new_options, issues = apply_actuator_upsert(
            dict(getattr(self.entry, "options", {}) or {}),
            actuator_id=actuator_id,
            entity_id=entity_id,
            room_id=room_id,
            opening_id=opening_id,
            display_name=display_name,
        )
        return self._apply_options_mutation(new_options, issues)

    async def async_delete_actuator(
        self,
        *,
        actuator_id: str,
    ) -> tuple[bool, tuple[dict[str, Any], ...]]:
        """Delete one Actuator, admin-editor entry point."""
        new_options, issues = apply_actuator_delete(
            dict(getattr(self.entry, "options", {}) or {}),
            actuator_id=actuator_id,
        )
        return self._apply_options_mutation(new_options, issues)

    async def async_reset_runtime_confirmation_promotion_state(self, reaction_id: str) -> bool:
        """Clear persisted runtime confirmation stats and promotion review state."""
        target_id = str(reaction_id or "").strip()
        if not target_id:
            return False

        options = deepcopy(dict(self.entry.options))
        reactions = dict(options.get("reactions", {}))
        changed = False

        stats_by_reaction = dict(reactions.get("confirmation_stats", {}))
        if target_id in stats_by_reaction:
            stats_by_reaction.pop(target_id, None)
            reactions["confirmation_stats"] = stats_by_reaction
            changed = True

        reviews = dict(reactions.get("promotion_reviews", {}))
        if target_id in reviews:
            reviews.pop(target_id, None)
            reactions["promotion_reviews"] = reviews
            changed = True

        if not changed:
            return False

        options["reactions"] = reactions
        self.hass.config_entries.async_update_entry(self.entry, options=options)
        return True

    def _record_runtime_confirmation_outcome(
        self,
        request: RuntimeActionRequest,
        status: RuntimeRequestStatus,
    ) -> None:
        """Persist runtime confirmation counters and promotion review state."""
        reaction_id = str(request.reaction_id or "").strip()
        if not reaction_id:
            return

        options = deepcopy(dict(self.entry.options))
        reactions = dict(options.get("reactions", {}))
        configured = dict(reactions.get("configured", {}))
        reaction_cfg = dict(configured.get(reaction_id, {}))
        if not reaction_cfg:
            return

        stats_by_reaction = dict(reactions.get("confirmation_stats", {}))
        stats = dict(stats_by_reaction.get(reaction_id, {}))
        now = datetime.now(UTC).isoformat()
        outcome = "requested" if status == "pending" else str(status)
        if outcome not in {
            "requested",
            "approved",
            "dismissed",
            "timeout_skipped",
            "timeout_applied",
            "failed",
        }:
            return

        stats[outcome] = int(stats.get(outcome, 0)) + 1
        if outcome == "requested":
            stats.setdefault("first_requested_at", now)
            stats["last_requested_at"] = now
        else:
            stats[f"last_{outcome}_at"] = now
        if outcome == "approved":
            approved_dates = [
                str(item) for item in list(stats.get("approved_dates") or []) if str(item).strip()
            ]
            approved_date = now.split("T", 1)[0]
            if approved_date not in approved_dates:
                approved_dates.append(approved_date)
            stats["approved_dates"] = approved_dates
        if outcome in {"approved", "dismissed"}:
            explicit_events = [
                item for item in list(stats.get("explicit_events") or []) if isinstance(item, dict)
            ]
            explicit_events.append({"outcome": outcome, "ts": now})
            stats["explicit_events"] = explicit_events[-200:]

        stats_by_reaction[reaction_id] = stats
        reactions["confirmation_stats"] = stats_by_reaction
        reactions["promotion_reviews"] = self._updated_runtime_promotion_reviews(
            reactions=dict(reactions),
            reaction_id=reaction_id,
            reaction_cfg=reaction_cfg,
            stats=stats,
            outcome=outcome,
            now=now,
        )
        options["reactions"] = reactions
        self.hass.config_entries.async_update_entry(self.entry, options=options)

    def _updated_runtime_promotion_reviews(
        self,
        *,
        reactions: dict[str, Any],
        reaction_id: str,
        reaction_cfg: dict[str, Any],
        stats: dict[str, Any],
        outcome: str,
        now: str,
    ) -> dict[str, Any]:
        reviews = dict(reactions.get("promotion_reviews", {}))
        current = dict(reviews.get(reaction_id, {}))
        status = str(current.get("status") or "none")
        if outcome not in {"approved", "dismissed"}:
            return reviews

        eligible, reason = self._runtime_promotion_eligible(
            reaction_cfg=reaction_cfg,
            review=current,
            reactions=reactions,
            stats=stats,
        )
        if eligible:
            if status not in {"approved", "disabled_future_prompts", "pending_admin_review"}:
                reviews[reaction_id] = self._runtime_promotion_review_with_reminder_state(
                    {
                        "reaction_id": reaction_id,
                        "status": "pending_admin_review",
                        "first_prompted_at": now,
                        "last_prompted_at": now,
                        "notification_count": 0,
                        "target_mode": "auto_apply",
                        "failure_reason": None,
                    },
                    reaction_cfg=reaction_cfg,
                    reactions=reactions,
                    now=now,
                )
            elif status == "pending_admin_review":
                current.setdefault("first_prompted_at", now)
                current["target_mode"] = "auto_apply"
                current["failure_reason"] = None
                reviews[reaction_id] = self._runtime_promotion_review_with_reminder_state(
                    current,
                    reaction_cfg=reaction_cfg,
                    reactions=reactions,
                    now=now,
                )
            return reviews

        if status == "pending_admin_review":
            current["status"] = "revoked"
            current["revoked_at"] = now
            current["failure_reason"] = reason
            reviews[reaction_id] = current
        return reviews

    def _runtime_promotion_review_with_reminder_state(
        self,
        review: dict[str, Any],
        *,
        reaction_cfg: dict[str, Any],
        reactions: dict[str, Any] | None = None,
        now: str,
    ) -> dict[str, Any]:
        resolved = resolve_execution_policy_config(
            reaction_cfg,
            _execution_policy_profiles_from_reactions(reactions),
        )
        promotion = dict(resolved.policy.promotion)
        reminder_interval_days = max(1, int(promotion.get("reminder_interval_days", 7)))
        current_time = self._parse_runtime_confirmation_ts(now) or datetime.now(UTC)
        last_prompted = self._parse_runtime_confirmation_ts(review.get("last_prompted_at"))
        if last_prompted is None:
            last_prompted = current_time
            review["last_prompted_at"] = last_prompted.isoformat()
        next_reminder = last_prompted + timedelta(days=reminder_interval_days)
        review["next_reminder_after"] = next_reminder.isoformat()
        review["reminder_due"] = current_time >= next_reminder
        return review

    def _runtime_promotion_eligible(
        self,
        *,
        reaction_cfg: dict[str, Any],
        review: dict[str, Any] | None = None,
        reactions: dict[str, Any] | None = None,
        stats: dict[str, Any],
    ) -> tuple[bool, str]:
        resolved = resolve_execution_policy_config(
            reaction_cfg,
            _execution_policy_profiles_from_reactions(reactions),
        )
        if not resolved.valid:
            return False, "unresolved_execution_policy_ref"
        if resolved.policy.mode != "ask_residents":
            return False, "not_ask_residents"
        promotion = dict(resolved.policy.promotion)
        if promotion.get("enabled", True) is False:
            return False, "promotion_disabled"

        approved = int(stats.get("approved", 0))
        dismissed = int(stats.get("dismissed", 0))
        samples = approved + dismissed
        min_samples = int(promotion.get("min_samples", 5))
        if samples < min_samples:
            return False, "insufficient_samples"

        min_approval_rate = float(promotion.get("min_approval_rate", 0.8))
        approval_rate = approved / samples if samples else 0.0
        if approval_rate < min_approval_rate:
            return False, "approval_rate_below_threshold"

        approved_dates = {
            str(item).strip() for item in list(stats.get("approved_dates") or []) if str(item)
        }
        min_distinct_days = int(promotion.get("min_distinct_days", 3))
        if len(approved_dates) < min_distinct_days:
            return False, "insufficient_distinct_days"

        cooldown_ok, cooldown_reason = self._runtime_promotion_cooldown_satisfied(
            promotion=promotion,
            review=dict(review or {}),
            stats=stats,
        )
        if not cooldown_ok:
            return False, cooldown_reason

        return True, ""

    def _runtime_promotion_cooldown_satisfied(
        self,
        *,
        promotion: dict[str, Any],
        review: dict[str, Any],
        stats: dict[str, Any],
    ) -> tuple[bool, str]:
        if str(review.get("status") or "") != "dismissed_not_now":
            return True, ""

        dismissed_at = self._parse_runtime_confirmation_ts(
            review.get("last_promotion_dismissed_at") or review.get("last_dismissed_at")
        )
        if dismissed_at is None:
            return False, "missing_promotion_dismissal_timestamp"

        dismiss_count = max(
            1,
            int(
                review.get("promotion_dismiss_count")
                or review.get("dismiss_count")
                or review.get("dismissal_count")
                or 1
            ),
        )
        schedule = self._runtime_promotion_cooldown_schedule(promotion)
        cooldown_days = schedule[min(dismiss_count - 1, len(schedule) - 1)]
        now = datetime.now(UTC)
        if now < dismissed_at + timedelta(days=cooldown_days):
            return False, "promotion_cooldown_active"

        explicit_events = [
            item for item in list(stats.get("explicit_events") or []) if isinstance(item, dict)
        ]
        after_dismissal = [
            item
            for item in explicit_events
            if self._runtime_confirmation_event_after(item, dismissed_at)
        ]
        approvals = sum(1 for item in after_dismissal if item.get("outcome") == "approved")
        dismissals = sum(1 for item in after_dismissal if item.get("outcome") == "dismissed")
        min_new_approvals = int(promotion.get("min_new_approvals_after_dismissal", 3))
        if approvals < min_new_approvals:
            return False, "insufficient_new_approvals_after_dismissal"
        explicit_after = approvals + dismissals
        approval_rate = approvals / explicit_after if explicit_after else 0.0
        min_approval_rate = float(promotion.get("min_approval_rate", 0.8))
        if approval_rate < min_approval_rate:
            return False, "post_dismissal_approval_rate_below_threshold"
        return True, ""

    @staticmethod
    def _runtime_promotion_cooldown_schedule(promotion: dict[str, Any]) -> list[int]:
        raw = promotion.get("cooldown_schedule_days")
        if isinstance(raw, list | tuple):
            values = []
            for item in raw:
                try:
                    days = int(item)
                except (TypeError, ValueError):
                    continue
                if days > 0:
                    values.append(days)
            if values:
                return values
        return [14, 30, 60, 90, 180]

    @staticmethod
    def _runtime_confirmation_event_after(item: dict[str, Any], threshold: datetime) -> bool:
        parsed = HeimaCoordinator._parse_runtime_confirmation_ts(item.get("ts"))
        return parsed is not None and parsed > threshold

    @staticmethod
    def _parse_runtime_confirmation_ts(value: Any) -> datetime | None:
        text = str(value or "").strip()
        if not text:
            return None
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        return parsed.astimezone(UTC)

    async def async_configure_anomaly_rule(
        self,
        *,
        rule_id: str,
        enabled: bool | None = None,
        severity: str | None = None,
        thresholds: dict[str, Any] | None = None,
    ) -> None:
        """Merge anomaly rule configuration into entry options without reloading."""
        normalized_rule_id = str(rule_id or "").strip()
        if normalized_rule_id not in ANOMALY_RULE_CATALOG:
            raise ServiceValidationError(f"Unknown anomaly rule_id '{normalized_rule_id}'")
        if severity is not None and severity not in {"info", "warning", "critical"}:
            raise ServiceValidationError(f"Unsupported anomaly severity '{severity}'")
        if thresholds is not None and not isinstance(thresholds, dict):
            raise ServiceValidationError("Anomaly rule thresholds must be a dict")

        options = deepcopy(dict(self.entry.options))
        anomaly = (
            dict(options.get("anomaly", {})) if isinstance(options.get("anomaly"), dict) else {}
        )
        raw_rules = anomaly.get("rules", {})
        rules = dict(raw_rules) if isinstance(raw_rules, dict) else {}
        raw_rule = rules.get(normalized_rule_id, {})
        rule_cfg = dict(raw_rule) if isinstance(raw_rule, dict) else {}

        if enabled is not None:
            rule_cfg["enabled"] = bool(enabled)
        if severity is not None:
            rule_cfg["severity"] = severity
        if thresholds is not None:
            current_thresholds = rule_cfg.get("thresholds", {})
            merged_thresholds = (
                dict(current_thresholds) if isinstance(current_thresholds, dict) else {}
            )
            merged_thresholds.update(dict(thresholds))
            rule_cfg["thresholds"] = merged_thresholds

        rules[normalized_rule_id] = rule_cfg
        anomaly["rules"] = rules
        options["anomaly"] = anomaly
        self.hass.config_entries.async_update_entry(self.entry, options=options)

    async def async_seed_lighting_events(
        self,
        *,
        entity_id: str,
        room_id: str,
        action: str = "on",
        weekday: int,
        minute: int,
        brightness: int | None = None,
        color_temp_kelvin: int | None = None,
        count: int = 6,
    ) -> int:
        """Inject synthetic lighting events backfilled across 2 ISO weeks (for testing).

        Returns the number of events appended.
        """
        from datetime import timedelta

        from .runtime.event_store import EventContext, HeimaEvent

        now_utc = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
        # Distribute events: first half in week-2, second half in week-1
        n_week1 = count // 2
        n_week2 = count - n_week1
        offsets = [timedelta(weeks=-2)] * n_week1 + [timedelta(weeks=-1)] * n_week2

        ctx = EventContext(
            weekday=weekday,
            minute_of_day=minute,
            month=now_utc.month,
            house_state="home",
            occupants_count=1,
            occupied_rooms=(room_id,),
            outdoor_lux=None,
            outdoor_temp=None,
            weather_condition=None,
            signals={},
        )
        for offset in offsets:
            ts = (now_utc + offset).isoformat()
            event = HeimaEvent(
                ts=ts,
                event_type="lighting",
                context=ctx,
                source="user",
                data={
                    "entity_id": entity_id,
                    "room_id": room_id,
                    "action": action,
                    "brightness": brightness if action == "on" else None,
                    "color_temp_kelvin": color_temp_kelvin if action == "on" else None,
                    "rgb_color": None,
                },
            )
            await self._event_store.async_append(event)

        await self._event_store.async_flush()
        self._write_event_store_sensor()
        return count

    async def async_seed_presence_events(
        self,
        *,
        weekday: int,
        minute: int,
        count: int = 6,
    ) -> int:
        """Inject synthetic arrival events backfilled across 2 ISO weeks for live tests."""
        from datetime import timedelta

        from .runtime.event_store import EventContext, HeimaEvent

        now_utc = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
        n_week1 = count // 2
        n_week2 = count - n_week1
        offsets = [timedelta(weeks=-2)] * n_week1 + [timedelta(weeks=-1)] * n_week2

        total = 0
        for offset in offsets:
            ts = (now_utc + offset).isoformat()
            ctx = EventContext(
                weekday=weekday,
                minute_of_day=minute,
                month=now_utc.month,
                house_state="home",
                occupants_count=1,
                occupied_rooms=(),
                outdoor_lux=None,
                outdoor_temp=None,
                weather_condition=None,
                signals={},
            )
            event = HeimaEvent(
                ts=ts,
                event_type="presence",
                context=ctx,
                source=None,
                data={"transition": "arrive"},
            )
            await self._event_store.async_append(event)
            total += 1

        await self._event_store.async_flush()
        self._write_event_store_sensor()
        return total

    async def async_seed_lighting_scene_events(
        self,
        *,
        room_id: str,
        entity_steps: list[dict[str, object]],
        weekday: int,
        minute: int,
        count: int = 6,
        signals: dict[str, str] | None = None,
        house_state: str = "home",
    ) -> int:
        """Inject synthetic multi-entity lighting scene events across 2 ISO weeks.

        Unlike ``async_seed_lighting_events()``, all entity steps belonging to the
        same synthetic episode share the exact same timestamp and context so
        lighting scene matching and context-conditioned sampling remain stable.
        """
        from datetime import timedelta

        from .runtime.event_store import EventContext, HeimaEvent

        now_utc = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
        n_week1 = count // 2
        n_week2 = count - n_week1
        offsets = [timedelta(weeks=-2)] * n_week1 + [timedelta(weeks=-1)] * n_week2
        raw_signals = {
            str(entity_id): str(state)
            for entity_id, state in dict(signals or {}).items()
            if str(entity_id or "").strip() and str(state or "").strip()
        }

        total = 0
        for offset in offsets:
            ts = (now_utc + offset).isoformat()
            ctx = EventContext(
                weekday=weekday,
                minute_of_day=minute,
                month=now_utc.month,
                house_state=house_state,
                occupants_count=1,
                occupied_rooms=(room_id,),
                outdoor_lux=None,
                outdoor_temp=None,
                weather_condition=None,
                signals=raw_signals,
            )
            for step in entity_steps:
                entity_id = str(step.get("entity_id") or "").strip()
                action = str(step.get("action") or "").strip().lower()
                if not entity_id or action not in {"on", "off"}:
                    continue
                event = HeimaEvent(
                    ts=ts,
                    event_type="lighting",
                    context=ctx,
                    source="user",
                    domain="lighting",
                    subject_type="entity",
                    subject_id=entity_id,
                    room_id=room_id,
                    data={
                        "entity_id": entity_id,
                        "room_id": room_id,
                        "action": action,
                        "brightness": step.get("brightness") if action == "on" else None,
                        "color_temp_kelvin": (
                            step.get("color_temp_kelvin") if action == "on" else None
                        ),
                        "rgb_color": step.get("rgb_color") if action == "on" else None,
                    },
                )
                await self._event_store.async_append(event)
                total += 1

        await self._event_store.async_flush()
        self._write_event_store_sensor()
        return total

    async def async_seed_house_state_snapshots(
        self,
        *,
        weekday: int,
        minute: int,
        count: int = 3,
        house_state: str,
        anyone_home: bool = True,
        occupied_rooms: list[str] | None = None,
        room_device_context: dict[str, Any] | None = None,
    ) -> int:
        """Inject synthetic house-state snapshots for seeded learning tests."""
        from datetime import timedelta

        now_utc = datetime.now(UTC)
        safe_count = max(0, int(count))
        rooms = tuple(str(room).strip() for room in (occupied_rooms or []) if str(room).strip())
        room_occupancy = {room: True for room in rooms}
        device_context = {
            str(room_id): dict(payload)
            for room_id, payload in dict(room_device_context or {}).items()
            if str(room_id).strip() and isinstance(payload, dict)
        }

        for idx in range(safe_count):
            ts = (now_utc - timedelta(days=safe_count - idx)).isoformat()
            await self._house_snapshot_store.async_append(
                HouseSnapshot(
                    ts=ts,
                    weekday=int(weekday),
                    minute_of_day=int(minute),
                    anyone_home=bool(anyone_home),
                    named_present=("test",) if anyone_home else (),
                    room_occupancy=room_occupancy,
                    house_state=str(house_state).strip(),
                    room_device_context=device_context,
                    security_state="disarmed",
                )
            )

        await self._house_snapshot_store.async_flush()
        return safe_count

    async def async_seed_house_state_events(
        self,
        *,
        weekday: int,
        minute: int,
        count: int = 3,
        house_state: str,
        anyone_home: bool = True,
        occupied_rooms: list[str] | None = None,
    ) -> int:
        """Inject synthetic house-state events for accepted-rule lifecycle tests."""
        from datetime import timedelta

        from .runtime.event_store import EventContext, HeimaEvent

        now_utc = datetime.now(UTC)
        safe_count = max(0, int(count))
        rooms = tuple(str(room).strip() for room in (occupied_rooms or []) if str(room).strip())

        for idx in range(safe_count):
            ts = (now_utc + timedelta(days=idx + 1)).isoformat()
            ctx = EventContext(
                weekday=int(weekday),
                minute_of_day=int(minute),
                month=now_utc.month,
                house_state=str(house_state).strip(),
                occupants_count=1 if anyone_home else 0,
                occupied_rooms=rooms,
                outdoor_lux=None,
                outdoor_temp=None,
                weather_condition=None,
                signals={},
            )
            await self._event_store.async_append(
                HeimaEvent(
                    ts=ts,
                    event_type="house_state",
                    context=ctx,
                    source=None,
                    data={"from_state": "unknown", "to_state": str(house_state).strip()},
                    domain="house_state",
                    subject_type="house",
                    subject_id="house",
                )
            )

        await self._event_store.async_flush()
        self._write_event_store_sensor()
        return safe_count

    async def async_shutdown(self) -> None:
        """Shutdown runtime."""
        self._unsubscribe_state_changes()
        self._unsubscribe_signal_discovery_registry_updates()
        self._unsubscribe_room_context_registry_updates()
        self._cancel_signal_discovery_audit()
        self._cancel_eval_debounce_handles()
        self._cancel_periodic_fallback()
        self._cancel_proposal_tick()
        self._cancel_analyze_tick()
        await self._runtime_confirmation.async_shutdown()
        await self._proposal_engine.async_shutdown()
        await self._scheduler.async_shutdown()
        await self._event_store.async_flush()
        await self._runtime_checkpoint_store.async_flush()
        await self.engine.async_shutdown()
        _LOGGER.debug("Heima runtime shutdown")

    def _resubscribe_state_changes(self) -> None:
        self._unsubscribe_state_changes()
        self._cancel_eval_debounce_handles()
        self._power_threshold_last_values.clear()
        self._subscribe_state_changes()

    def _unsubscribe_state_changes(self) -> None:
        if self._unsub_state_changed:
            self._unsub_state_changed()
            self._unsub_state_changed = None

    def _subscribe_signal_discovery_registry_updates(self) -> None:
        self._unsubscribe_signal_discovery_registry_updates()

        @callback
        def _handle_entity_registry_updated(_event: Event) -> None:
            self._schedule_signal_discovery_audit()

        self._unsub_signal_discovery_registry = self.hass.bus.async_listen(
            er.EVENT_ENTITY_REGISTRY_UPDATED,
            _handle_entity_registry_updated,
        )

    def _unsubscribe_signal_discovery_registry_updates(self) -> None:
        if self._unsub_signal_discovery_registry:
            self._unsub_signal_discovery_registry()
            self._unsub_signal_discovery_registry = None

    def _subscribe_room_context_registry_updates(self) -> None:
        self._unsubscribe_room_context_registry_updates()

        @callback
        def _handle_registry_updated(_event: Event) -> None:
            self._room_context_builder.mark_stale()
            self._room_topology_cache.mark_stale()
            self._actuator_cache.mark_stale()

        unsub_entity = self.hass.bus.async_listen(
            er.EVENT_ENTITY_REGISTRY_UPDATED,
            _handle_registry_updated,
        )
        unsub_area = self.hass.bus.async_listen(
            ar.EVENT_AREA_REGISTRY_UPDATED,
            _handle_registry_updated,
        )

        def _unsub_all() -> None:
            unsub_entity()
            unsub_area()

        self._unsub_room_context_registry = _unsub_all

    def _unsubscribe_room_context_registry_updates(self) -> None:
        if self._unsub_room_context_registry:
            self._unsub_room_context_registry()
            self._unsub_room_context_registry = None

    def _schedule_signal_discovery_audit(self) -> None:
        self._cancel_signal_discovery_audit()

        @callback
        def _handle(_now) -> None:  # type: ignore[no-untyped-def]
            self.hass.async_create_task(self._async_run_signal_discovery_update())

        self._unsub_signal_discovery_audit = async_call_later(self.hass, 0, _handle)

    def _cancel_signal_discovery_audit(self) -> None:
        if self._unsub_signal_discovery_audit:
            self._unsub_signal_discovery_audit()
            self._unsub_signal_discovery_audit = None

    async def _async_run_signal_discovery_update(self) -> None:
        self._unsub_signal_discovery_audit = None
        await self._async_run_signal_discovery_audit()
        await self._async_evaluate_signal_discovery()

    def _sync_scheduler(self) -> None:
        self._scheduler.sync_jobs(self.engine.scheduled_runtime_jobs())

    async def _async_handle_scheduled_job(self, job_id: str) -> None:
        await self.async_request_evaluation(reason=f"scheduler:{job_id}")

    def _subscribe_state_changes(self) -> None:
        @callback
        def _handle_state_changed(event: Event) -> None:
            if not self._state_changed_has_meaningful_state_delta(event):
                return
            self._on_state_changed(event)

        self._unsub_state_changed = self.hass.bus.async_listen(
            "state_changed", _handle_state_changed
        )

    def _schedule_periodic_fallback(self) -> None:
        self._cancel_periodic_fallback()

        @callback
        def _handle(_now) -> None:  # type: ignore[no-untyped-def]
            self.hass.async_create_task(self._async_run_periodic_fallback())

        self._unsub_periodic_fallback = async_call_later(
            self.hass,
            _PERIODIC_FALLBACK_S,
            _handle,
        )

    def _cancel_periodic_fallback(self) -> None:
        if self._unsub_periodic_fallback:
            self._unsub_periodic_fallback()
            self._unsub_periodic_fallback = None

    async def _async_run_periodic_fallback(self) -> None:
        try:
            await self._trigger_eval("periodic_fallback", reason="periodic_fallback")
        finally:
            self._schedule_periodic_fallback()

    def _cancel_eval_debounce_handles(self) -> None:
        for handle in self._debounce_handles.values():
            handle()
        self._debounce_handles.clear()
        self._pending_eval_reasons.clear()
        self._eval_pending = False

    def _on_state_changed(self, event: Event) -> None:
        entity_id = str(event.data.get("entity_id") or "").strip()
        if not entity_id:
            return
        if entity_id.startswith("light."):
            self.engine.handle_smart_lighting_state_changed(event)
        if entity_id.startswith("switch."):
            self.engine.handle_camera_privacy_state_changed(event)
        if entity_id == self._configured_security_state_entity(dict(self.entry.options)):
            handle_security_change = getattr(
                getattr(self, "engine", None),
                "handle_security_state_changed_for_camera_privacy",
                None,
            )
            if callable(handle_security_change):
                handle_security_change(event)
        entity_class = self._classify_entity(entity_id)
        if entity_class is None:
            return
        if entity_class == "power_threshold" and not self._power_threshold_crossed(event):
            return
        if entity_class == "outdoor_lux" and not self._smart_lighting_outdoor_lux_room_occupied(
            entity_id
        ):
            return
        self._schedule_eval(entity_class, reason=f"state_changed:{entity_id}")

    def _classify_entity(self, entity_id: str) -> str | None:
        entity_id = entity_id.strip().lower()
        if not entity_id:
            return None
        explicit = self._explicit_entity_class(entity_id)
        if explicit is not None:
            return explicit
        domain, _, object_id = entity_id.partition(".")
        if domain in {"person", "device_tracker"}:
            return "presence"
        if domain == "calendar":
            return "calendar"
        if domain == "binary_sensor":
            if any(token in object_id for token in ("motion", "occupancy")):
                return "motion"
            if any(token in object_id for token in ("door", "window", "contact")):
                return "door_window"
        if domain == "sensor":
            if any(token in object_id for token in _ENVIRONMENTAL_ENTITY_TOKENS):
                return None
            if any(token in object_id for token in ("power", "energy")):
                return (
                    "power_threshold" if entity_id in self._power_thresholds_by_entity() else None
                )
        return None

    def _explicit_entity_class(self, entity_id: str) -> str | None:
        options = dict(self.entry.options)
        if entity_id in self._configured_room_occupancy_entities(options):
            return "room_occupancy"
        if entity_id in self._configured_presence_entities(options):
            return "presence"
        if entity_id == self._configured_security_state_entity(options):
            return "security"
        if entity_id == self._configured_weather_entity(options):
            return "weather"
        if entity_id in self._power_thresholds_by_entity():
            return "power_threshold"
        if entity_id in self._configured_smart_lighting_outdoor_lux_entities(options):
            return "outdoor_lux"
        return None

    def _configured_security_state_entity(self, options: dict[str, Any]) -> str:
        security = options.get(OPT_SECURITY, {})
        if not isinstance(security, dict):
            return ""
        return str(security.get("security_state_entity") or "").strip().lower()

    def _configured_smart_lighting_outdoor_lux_entities(self, options: dict[str, Any]) -> set[str]:
        return set(self._configured_smart_lighting_outdoor_lux_entity_rooms(options))

    def _configured_smart_lighting_outdoor_lux_entity_rooms(
        self, options: dict[str, Any]
    ) -> dict[str, set[str]]:
        rooms = list(options.get(OPT_ROOMS) or [])
        configured = dict(options.get(OPT_REACTIONS, {}).get("configured", {}))
        mapping: dict[str, set[str]] = {}
        for cfg in configured.values():
            if not isinstance(cfg, dict):
                continue
            reaction_type = str(
                cfg.get("reaction_type") or cfg.get("type") or cfg.get("reaction_class") or ""
            ).strip()
            if reaction_type != "room_smart_lighting_assist":
                continue
            room_id = str(cfg.get("room_id") or "").strip()
            signal_name = str(cfg.get("outdoor_lux_signal") or "").strip()
            if not room_id or not signal_name:
                continue
            entity_id = room_signal_entity_id(rooms, room_id, signal_name)
            if entity_id:
                mapping.setdefault(entity_id.strip().lower(), set()).add(room_id)
        return mapping

    def _smart_lighting_outdoor_lux_room_occupied(self, entity_id: str) -> bool:
        options = dict(self.entry.options)
        rooms_by_entity = self._configured_smart_lighting_outdoor_lux_entity_rooms(options)
        rooms = rooms_by_entity.get(str(entity_id or "").strip().lower(), set())
        if not rooms:
            return False
        snapshot = getattr(getattr(self, "engine", None), "snapshot", None)
        occupied_rooms = set(getattr(snapshot, "occupied_rooms", []) or [])
        return bool(rooms & occupied_rooms)

    def _configured_room_occupancy_entities(self, options: dict[str, Any]) -> set[str]:
        entities: set[str] = set()
        for room in options.get(OPT_ROOMS, []) or []:
            if not isinstance(room, dict):
                continue
            for value in room_occupancy_source_entity_ids(room):
                entity_id = str(value or "").strip().lower()
                if entity_id:
                    entities.add(entity_id)
        return entities

    def _configured_presence_entities(self, options: dict[str, Any]) -> set[str]:
        entities: set[str] = set()
        for person in options.get(OPT_PEOPLE_NAMED, []) or []:
            if not isinstance(person, dict):
                continue
            for value in (person.get("person_entity"), *(person.get("sources", []) or [])):
                entity_id = str(value or "").strip().lower()
                if entity_id:
                    entities.add(entity_id)
        debug_aliases_cfg = options.get(OPT_PEOPLE_DEBUG_ALIASES, {})
        if isinstance(debug_aliases_cfg, dict) and debug_aliases_cfg.get("enabled"):
            aliases = debug_aliases_cfg.get("aliases", {})
            if isinstance(aliases, dict):
                for raw in aliases.values():
                    if not isinstance(raw, dict):
                        continue
                    entity_id = str(raw.get("person_entity") or "").strip().lower()
                    if entity_id:
                        entities.add(entity_id)
        anon = options.get(OPT_PEOPLE_ANON, {})
        if isinstance(anon, dict):
            for value in anon.get("sources", []) or []:
                entity_id = str(value or "").strip().lower()
                if entity_id:
                    entities.add(entity_id)
        for room in options.get(OPT_ROOMS, []) or []:
            if not isinstance(room, dict):
                continue
            for value in room_occupancy_source_entity_ids(room):
                entity_id = str(value or "").strip().lower()
                if entity_id:
                    entities.add(entity_id)
        security = options.get(OPT_SECURITY, {})
        if isinstance(security, dict):
            for source in security.get("camera_evidence_sources", []) or []:
                if not isinstance(source, dict):
                    continue
                for key in ("motion_entity", "person_entity", "vehicle_entity", "contact_entity"):
                    entity_id = str(source.get(key) or "").strip().lower()
                    if entity_id:
                        entities.add(entity_id)
        return entities

    def _configured_weather_entity(self, options: dict[str, Any]) -> str:
        external_context = options.get("external_context", {})
        if isinstance(external_context, dict):
            return str(external_context.get("weather_condition") or "").strip().lower()
        return ""

    def _power_thresholds_by_entity(self) -> dict[str, list[float]]:
        thresholds: dict[str, list[float]] = {}
        raw_bindings = dict(self.entry.options).get(OPT_ACTIVITY_BINDINGS)
        bindings = raw_bindings if isinstance(raw_bindings, dict) else {}
        for activity_name, defaults in DEFAULT_ACTIVITY_BINDINGS.items():
            if "threshold_w" not in defaults:
                continue
            configured = bindings.get(activity_name, {})
            cfg = dict(configured) if isinstance(configured, dict) else {}
            entity_key = str(defaults.get("entity_key") or "")
            entity_id = str(cfg.get("entity_id") or cfg.get(entity_key) or "").strip().lower()
            if not entity_id:
                continue
            threshold = _coerce_float(cfg.get("threshold_w", defaults.get("threshold_w")))
            if threshold is None:
                continue
            thresholds.setdefault(entity_id, []).append(threshold)
        return thresholds

    def _power_threshold_crossed(self, event: Event) -> bool:
        entity_id = str(event.data.get("entity_id") or "").strip().lower()
        current = _state_event_numeric_state(event.data.get("new_state"))
        if current is None:
            self._power_threshold_last_values.pop(entity_id, None)
            return False
        previous = self._power_threshold_last_values.get(entity_id)
        self._power_threshold_last_values[entity_id] = current
        if previous is None:
            return False
        for threshold in self._power_thresholds_by_entity().get(entity_id, []):
            if previous < threshold <= current or previous >= threshold > current:
                return True
        return False

    def _schedule_eval(self, entity_class: str, *, reason: str) -> None:
        debounce_s = _DEBOUNCE_BY_CLASS.get(entity_class, 0.0)
        if entity_class == "outdoor_lux":
            learning = dict(self.entry.options.get("learning", {}))
            debounce_s = _coerce_float(learning.get("outdoor_lux_trigger_debounce_s")) or debounce_s
        handle = self._debounce_handles.pop(entity_class, None)
        if handle is not None:
            handle()
        self._eval_pending = True
        self._pending_eval_reasons[entity_class] = reason

        @callback
        def _handle(_now) -> None:  # type: ignore[no-untyped-def]
            self.hass.async_create_task(self._trigger_eval(entity_class))

        self._debounce_handles[entity_class] = async_call_later(self.hass, debounce_s, _handle)

    async def _trigger_eval(self, entity_class: str, *, reason: str | None = None) -> None:
        self._debounce_handles.pop(entity_class, None)
        eval_reason = reason or self._pending_eval_reasons.get(entity_class) or entity_class
        if self._eval_running:
            if entity_class != "periodic_fallback":
                self._schedule_eval(entity_class, reason=eval_reason)
            return
        self._pending_eval_reasons.pop(entity_class, None)
        self._eval_pending = bool(self._pending_eval_reasons)
        self._eval_running = True
        try:
            await self._async_request_triggered_evaluation(reason=eval_reason)
        finally:
            self._eval_running = False

    async def _async_request_triggered_evaluation(self, *, reason: str) -> None:
        summary, changed = await self._async_reconcile_ha_backed_objects()
        if changed:
            await self._async_emit_reconciliation_events(summary)
            return
        await self.async_request_evaluation(reason=reason)

    @staticmethod
    def _state_changed_has_meaningful_state_delta(event: Event) -> bool:
        old_state = event.data.get("old_state")
        new_state = event.data.get("new_state")
        if old_state is None or new_state is None:
            return True
        return getattr(old_state, "state", None) != getattr(new_state, "state", None)

    def _schedule_proposal_tick(self) -> None:
        self._cancel_proposal_tick()

        @callback
        def _handle(_now) -> None:
            self.hass.async_create_task(self._async_run_proposal_tick())

        self._unsub_proposal_tick = async_call_later(self.hass, _PROPOSAL_RUN_INTERVAL_S, _handle)

    def _cancel_proposal_tick(self) -> None:
        if self._unsub_proposal_tick:
            self._unsub_proposal_tick()
            self._unsub_proposal_tick = None

    def _cancel_analyze_tick(self) -> None:
        if self._unsub_analyze_tick:
            self._unsub_analyze_tick()
            self._unsub_analyze_tick = None

    def _schedule_analyze_tick(self) -> None:
        self._cancel_analyze_tick()

        @callback
        def _handle(_now) -> None:  # type: ignore[no-untyped-def]
            self.hass.async_create_task(self._async_run_analyze_tick())

        self._unsub_analyze_tick = async_call_later(self.hass, _ANALYZE_INTERVAL_S, _handle)

    async def _async_run_analyze_tick(self) -> None:
        try:
            await self._async_analyze_inference_modules()
        finally:
            self._schedule_analyze_tick()

    async def _async_analyze_inference_modules(self) -> None:
        self._sync_house_state_approval_state()
        self._sync_activity_approval_state()
        for module in (
            self._weekday_module,
            self._heating_module,
            self._house_state_module,
            self._activity_module,
            self._lighting_pattern_module,
            self._room_state_correlation_module,
            *([self._room_context_module] if hasattr(self, "_room_context_module") else []),
            self._occupancy_inference_module,
        ):
            await module.analyze(self._house_snapshot_store)
        await self._async_submit_house_state_candidates()
        await self._proposal_engine.async_evaluate_house_state_lifecycle_opportunities()
        await self._async_run_anomaly_analyzer()

    async def _async_run_anomaly_analyzer(self) -> None:
        """Run statistical anomaly analysis and route findings."""
        analyzer = getattr(self, "_anomaly_analyzer", None)
        router = getattr(self, "_finding_router", None)
        if analyzer is None or router is None:
            return
        findings = await analyzer.analyze(
            self._event_store,
            self._house_snapshot_store,
        )
        await router.async_route(findings)
        await self._async_reconcile_resolved_statistical_anomalies(findings)

    def _sync_occupancy_inference_rooms(self) -> None:
        """Sync sensorless room ids after startup or options reload."""
        module = getattr(self, "_occupancy_inference_module", None)
        if module is None:
            return
        module.sync_sensorless_rooms(_sensorless_occupancy_room_ids(self.entry.options))

    async def _async_submit_house_state_candidates(self) -> None:
        self._sync_house_state_approval_state()
        modules = [self._house_state_module]
        room_context_module = getattr(self, "_room_context_module", None)
        if room_context_module is not None:
            modules.append(room_context_module)
        submitted: list[tuple[ReactionProposal, str]] = []
        for module in modules:
            for candidate in module.generate_candidates():
                proposal = _proposal_from_house_state_candidate(candidate)
                proposal_id = await self._proposal_engine.async_submit_proposal(proposal)
                submitted.append((proposal, proposal_id))

        visible_pending_ids = {
            proposal.proposal_id for proposal in self._proposal_engine.pending_proposals()
        }
        for proposal, proposal_id in submitted:
            if proposal_id not in visible_pending_ids:
                continue
            await self._async_notify_house_state_proposal(proposal, proposal_id=proposal_id)

    async def _async_run_signal_discovery_audit(self) -> None:
        audit = getattr(self, "_signal_discovery_audit", None)
        if audit is None:
            return
        self._pending_signal_suggestions = audit.run(
            self._signal_discovery_entity_descriptors(),
            list((self.entry.options or {}).get(OPT_ROOMS, [])),
        )

    def _signal_discovery_entity_descriptors(self) -> list[HAEntityDescriptor]:
        try:
            entity_registry = er.async_get(self.hass)
            device_registry = dr.async_get(self.hass)
            area_registry = ar.async_get(self.hass)
        except Exception:  # noqa: BLE001
            return []

        state_by_entity = {
            str(getattr(state, "entity_id", "") or ""): state
            for state in self._safe_all_states()
            if str(getattr(state, "entity_id", "") or "")
        }
        device_entries = dict(getattr(device_registry, "devices", {}) or {})
        area_entries = {
            str(getattr(area, "id", "") or ""): area
            for area in getattr(area_registry, "async_list_areas", lambda: [])()
            if str(getattr(area, "id", "") or "")
        }

        descriptors: list[HAEntityDescriptor] = []
        for entry in getattr(entity_registry, "entities", {}).values():
            entity_id = str(getattr(entry, "entity_id", "") or "").strip()
            if "." not in entity_id:
                continue
            domain = entity_id.split(".", 1)[0]
            state = state_by_entity.get(entity_id)
            area_id = _entity_entry_area_id(entry, device_entries)
            descriptors.append(
                HAEntityDescriptor(
                    entity_id=entity_id,
                    domain=domain,
                    device_class=_entity_device_class(entry, state),
                    unit_of_measurement=_entity_unit_of_measurement(entry, state),
                    area_id=area_id,
                    area_name=_area_name_from_id(area_id, area_entries),
                    current_state=(
                        str(getattr(state, "state", "") or "").strip()
                        if state is not None
                        else None
                    ),
                )
            )
        return descriptors

    async def _async_evaluate_semantic_policies(self) -> None:
        options = dict(self.entry.options or {})
        for rule in BUILTIN_SEMANTIC_RULES:
            proposal = rule.evaluate(options)
            if proposal is None:
                await self._proposal_engine.async_withdraw(rule.rule_id)
                continue
            existing = self._proposal_engine.proposal_by_identity_key(proposal.identity_key)
            if existing is not None:
                continue
            proposal_id = await self._proposal_engine.async_submit_proposal(proposal)
            await self._async_notify_semantic_policy_proposal(
                proposal,
                proposal_id=proposal_id,
            )

    async def _async_evaluate_signal_discovery(self) -> None:
        for suggestion in list(getattr(self, "_pending_signal_suggestions", [])):
            identity_key = str(suggestion.identity_key or "").strip()
            if not identity_key:
                continue
            existing = self._proposal_engine.proposal_by_identity_key(identity_key)
            if existing is not None:
                continue
            proposal = _proposal_from_signal_suggestion(suggestion)
            proposal_id = await self._proposal_engine.async_submit_proposal(proposal)
            await self._async_notify_signal_discovery_proposal(
                suggestion,
                proposal_id=proposal_id,
            )

    async def _async_apply_accepted_signal_patches(self) -> None:
        if not hasattr(self._proposal_engine, "accepted_proposals"):
            return
        for proposal in self._proposal_engine.accepted_proposals():
            if not isinstance(proposal, ReactionProposal):
                continue
            if proposal.analyzer_id != SIGNAL_DISCOVERY_ANALYZER_ID:
                continue
            patch = SignalOptionsPatch.from_dict(proposal.suggested_reaction_config)
            if patch is None:
                continue
            patched_options, changed = apply_signal_options_patch(
                dict(self.entry.options or {}),
                patch,
            )
            if not changed:
                continue
            self.hass.config_entries.async_update_entry(
                self.entry,
                options=patched_options,
            )
            self.last_options_snapshot = dict(patched_options)
            break

    async def _async_notify_pending_activity_proposals(self) -> None:
        if not hasattr(self._proposal_engine, "pending_proposals"):
            return
        for proposal in self._proposal_engine.pending_proposals():
            if not isinstance(proposal, ActivityProposal):
                continue
            if proposal.proposal_type != ACTIVITY_PROPOSAL_TYPE:
                continue
            await self._async_notify_activity_proposal(
                proposal,
                proposal_id=proposal.proposal_id,
            )

    async def _async_notify_activity_proposal(
        self,
        proposal: ActivityProposal,
        *,
        proposal_id: str,
    ) -> None:
        identity_key = str(proposal.identity_key or "").strip()
        if not identity_key:
            identity_key = (
                self._proposal_engine.proposal_by_id(proposal_id).identity_key
                if self._proposal_engine.proposal_by_id(proposal_id) is not None
                else ""
            )
        if not identity_key:
            identity_key = activity_context_key(
                activity_name=proposal.activity_name,
                primitive_pattern=proposal.primitive_pattern,
                context_conditions=proposal.context_conditions,
            )
        if identity_key in self._notified_activity_proposal_keys:
            return
        try:
            await self.hass.services.async_call(
                "persistent_notification",
                "create",
                {
                    "notification_id": _activity_notification_id(identity_key),
                    "title": "Heima has a new activity proposal",
                    "message": _activity_proposal_notification_message(
                        proposal_id=proposal_id,
                        proposal=proposal,
                    ),
                },
                blocking=False,
            )
        except Exception:  # noqa: BLE001
            _LOGGER.warning("Failed to create activity proposal notification")
        finally:
            self._notified_activity_proposal_keys.add(identity_key)

    async def _async_notify_house_state_proposal(
        self,
        proposal: ReactionProposal,
        *,
        proposal_id: str,
    ) -> None:
        identity_key = str(proposal.identity_key or "").strip()
        if not identity_key or identity_key in self._notified_house_state_proposal_keys:
            return
        cfg = dict(proposal.suggested_reaction_config)
        try:
            await self.hass.services.async_call(
                "persistent_notification",
                "create",
                {
                    "notification_id": _house_state_notification_id(identity_key),
                    "title": "Heima has a new house-state proposal",
                    "message": _house_state_proposal_notification_message(
                        proposal_id=proposal_id,
                        context_snapshot=dict(cfg.get("context_snapshot") or {}),
                        confidence=proposal.confidence,
                    ),
                },
                blocking=False,
            )
        except Exception:  # noqa: BLE001
            _LOGGER.warning("Failed to create house-state proposal notification")
        finally:
            self._notified_house_state_proposal_keys.add(identity_key)

    async def _async_notify_semantic_policy_proposal(
        self,
        proposal: ReactionProposal,
        *,
        proposal_id: str,
    ) -> None:
        identity_key = str(proposal.identity_key or "").strip()
        if not identity_key:
            return
        event = {
            "event_id": f"semantic_policy.{proposal_id}",
            "key": f"semantic_policy.{identity_key}",
            "type": "semantic_policy.proposal",
            "severity": "info",
            "title": "Heima semantic policy suggestion",
            "message": proposal.description,
            "context": {
                "proposal_id": proposal_id,
                "identity_key": identity_key,
                "reaction_type": proposal.reaction_type,
                "origin": proposal.origin,
                "notify": True,
            },
        }
        await self._async_notify_installer_alert(event)

    async def _async_notify_signal_discovery_proposal(
        self,
        suggestion: SignalSuggestion,
        *,
        proposal_id: str,
    ) -> None:
        identity_key = str(suggestion.identity_key or "").strip()
        if not identity_key or identity_key in self._notified_installer_alert_keys:
            return
        signal_label = suggestion.signal_name or "learning source"
        try:
            await self.hass.services.async_call(
                "persistent_notification",
                "create",
                {
                    "notification_id": _signal_discovery_notification_id(suggestion.entity_id),
                    "title": "Heima: new signal candidate",
                    "message": (
                        f"Entity {suggestion.entity_id} detected as {signal_label} "
                        f"for room '{suggestion.room_id}'. "
                        f"Confidence: {suggestion.confidence:.0%}.\n\n"
                        f"Proposal ID: {proposal_id}"
                    ),
                },
                blocking=False,
            )
        except Exception:  # noqa: BLE001
            _LOGGER.warning("Failed to create signal discovery proposal notification")
        finally:
            self._notified_installer_alert_keys.add(identity_key)

    async def _async_handle_last_installer_alert(self) -> None:
        event = self.engine.state.get_sensor_attributes("heima_last_event") or {}
        event_type = str(event.get("type") or "")
        if not event_type.startswith("anomaly."):
            return
        if event_type == "anomaly.resolved":
            self._clear_resolved_invariant_alert(event)
            self._sync_health_sensor()
            return
        severity = str(event.get("severity") or "")
        if severity == "info":
            context = event.get("context") if isinstance(event.get("context"), dict) else {}
            if not bool(context.get("notify")):
                return
        self._record_installer_alert(event)
        await self._async_notify_installer_alert(event)
        self._sync_health_sensor()

    async def _async_notify_installer_alert(self, event: dict[str, Any]) -> None:
        event_id = str(event.get("event_id") or "")
        key = str(event.get("key") or event.get("type") or "")
        dedup_key = event_id or key
        if not dedup_key or dedup_key in self._notified_installer_alert_keys:
            return
        try:
            await self.hass.services.async_call(
                "persistent_notification",
                "create",
                {
                    "notification_id": _installer_notification_id(key or dedup_key),
                    "title": str(event.get("title") or "Heima installer alert"),
                    "message": _installer_notification_message(event),
                },
                blocking=False,
            )
        except Exception:  # noqa: BLE001
            _LOGGER.warning("Failed to create installer alert notification")
        finally:
            self._notified_installer_alert_keys.add(dedup_key)

    def _record_installer_alert(self, event: dict[str, Any]) -> None:
        event_record = _health_event_record(event)
        self._last_anomaly = event_record
        context = event.get("context") if isinstance(event.get("context"), dict) else {}
        if context.get("check_id"):
            self._last_invariant_violation = event_record

    def _clear_resolved_invariant_alert(self, event: dict[str, Any]) -> None:
        context = event.get("context") if isinstance(event.get("context"), dict) else {}
        check_id = str(context.get("check_id") or "")
        current = self._last_invariant_violation or {}
        current_context = current.get("context") if isinstance(current.get("context"), dict) else {}
        if check_id and str(current_context.get("check_id") or "") == check_id:
            self._last_invariant_violation = None
        anomaly = self._last_anomaly or {}
        anomaly_context = anomaly.get("context") if isinstance(anomaly.get("context"), dict) else {}
        if check_id and str(anomaly_context.get("check_id") or "") == check_id:
            self._last_anomaly = None

    def _reconcile_resolved_invariant_alerts(self) -> None:
        current = self._last_invariant_violation or {}
        current_context = current.get("context") if isinstance(current.get("context"), dict) else {}
        check_id = str(current_context.get("check_id") or "")
        if not check_id:
            return

        unresolved_provider = getattr(self.engine, "unresolved_invariant_check_ids", None)
        if not callable(unresolved_provider):
            return
        unresolved_check_ids = {str(item) for item in unresolved_provider()}
        if check_id in unresolved_check_ids:
            return

        self._last_invariant_violation = None
        anomaly = self._last_anomaly or {}
        anomaly_context = anomaly.get("context") if isinstance(anomaly.get("context"), dict) else {}
        if str(anomaly_context.get("check_id") or "") == check_id:
            self._last_anomaly = None

    async def _async_reconcile_resolved_statistical_anomalies(
        self,
        findings: list[Any],
    ) -> None:
        anomaly = self._last_anomaly or {}
        anomaly_context = anomaly.get("context") if isinstance(anomaly.get("context"), dict) else {}
        if anomaly_context.get("check_id"):
            return
        anomaly_type = str(anomaly_context.get("anomaly_type") or "").strip()
        if not anomaly_type:
            event_type = str(anomaly.get("type") or "").strip()
            if event_type.startswith("anomaly."):
                anomaly_type = event_type.removeprefix("anomaly.")
        if not anomaly_type:
            return

        active_anomaly_types = _finding_anomaly_types(findings)
        if anomaly_type in active_anomaly_types:
            return

        self._last_anomaly = None
        await self._async_dismiss_installer_alert(
            str(anomaly.get("key") or f"anomaly.{anomaly_type}")
        )
        self._sync_health_sensor()

    async def _async_dismiss_installer_alert(self, key: str) -> None:
        normalized_key = str(key or "").strip()
        if not normalized_key:
            return
        try:
            await self.hass.services.async_call(
                "persistent_notification",
                "dismiss",
                {
                    "notification_id": _installer_notification_id(normalized_key),
                },
                blocking=False,
            )
        except Exception:  # noqa: BLE001
            _LOGGER.warning("Failed to dismiss installer alert notification")

    async def async_run_diagnostics(self) -> dict[str, Any]:
        """Collect structured diagnostics and update the health sensor."""
        try:
            payload = self._diagnostics_payload()
            self._last_diagnostics = payload
            self._sync_health_sensor()
            await self.async_refresh()
            return payload
        except Exception as err:  # noqa: BLE001
            payload = {
                "status": "error",
                "health_reason": f"diagnostics_failed:{type(err).__name__}",
                "entry_id": str(self.entry.entry_id),
                "generated_at": datetime.now(UTC).isoformat(),
                "error": str(err),
            }
            self._last_diagnostics = payload
            self.engine.state.set_sensor("heima_health", "error")
            self.engine.state.set_sensor_attributes("heima_health", self._health_attributes())
            await self.async_refresh()
            return payload

    def _diagnostics_payload(self) -> dict[str, Any]:
        return {
            "status": self._health_status(),
            "health_reason": self._health_reason(),
            "entry_id": str(self.entry.entry_id),
            "generated_at": datetime.now(UTC).isoformat(),
            "engine": self.engine.diagnostics(),
            "event_store": self._event_store.diagnostics(),
            "proposal_engine": self._proposal_engine.diagnostics(),
            "approval_store": self._approval_store.diagnostics(),
            "snapshot_store": self._house_snapshot_store.diagnostics(),
            "outcome_tracker": self._outcome_tracker.diagnostics(),
            "runtime_confirmation": (
                self._runtime_confirmation.diagnostics()
                if hasattr(self, "_runtime_confirmation")
                else {}
            ),
            "ha_backed_reconciliation": dict(self._ha_backed_reconciliation_summary),
            "installation_validation": self._validation_report().as_dict(),
        }

    async def async_validate_config(self) -> ValidationReport:
        """Return a cheap structural installation validation report."""
        return self._validation_report()

    def _validation_report(self) -> ValidationReport:
        snapshot_diag = self._house_snapshot_store.diagnostics()
        approval_diag = self._approval_store.diagnostics()
        proposal_diag = self._proposal_engine.diagnostics()
        known_entity_ids = frozenset(
            str(getattr(state, "entity_id", "") or "")
            for state in self._safe_all_states()
            if getattr(state, "entity_id", None)
        )
        return build_validation_report(
            options=dict(getattr(self.entry, "options", {}) or {}),
            snapshot_count=int(snapshot_diag.get("total_snapshots") or 0),
            approval_count=int(approval_diag.get("total_records") or 0),
            pending_proposal_count=int(proposal_diag.get("pending") or 0),
            known_entity_ids=known_entity_ids,
        )

    def _sync_health_sensor(self) -> None:
        state = getattr(getattr(self, "engine", None), "state", None)
        if state is None or not hasattr(state, "set_sensor"):
            return
        self._reconcile_resolved_invariant_alerts()
        self.engine.state.set_sensor("heima_health", self._health_status())
        self.engine.state.set_sensor_attributes("heima_health", self._health_attributes())

    def _health_status(self) -> str:
        self._reconcile_resolved_invariant_alerts()
        if not self.engine.health.ok:
            return "error"
        if self._last_invariant_violation is not None or self._last_anomaly_is_critical():
            return "degraded"
        return "ok"

    def _health_reason(self) -> str:
        self._reconcile_resolved_invariant_alerts()
        if not self.engine.health.ok:
            return self.engine.health.reason
        if self._last_invariant_violation is not None:
            return "invariant_violation"
        if self._last_anomaly_is_critical():
            return "anomaly"
        return self.engine.health.reason

    def _last_anomaly_is_critical(self) -> bool:
        anomaly = self._last_anomaly or {}
        return str(anomaly.get("severity") or "").strip().lower() == "critical"

    def _health_attributes(self) -> dict[str, Any]:
        return {
            "health_reason": self._health_reason(),
            "engine_ok": self.engine.health.ok,
            "engine_reason": self.engine.health.reason,
            "last_anomaly": dict(self._last_anomaly or {}),
            "last_invariant_violation": dict(self._last_invariant_violation or {}),
            "last_diagnostics": dict(self._last_diagnostics or {}),
            "house_state_model": self._house_state_model_health_attributes(),
            "installation_validation": self._validation_report().as_dict(),
            "last_updated": datetime.now(UTC).isoformat(),
        }

    def _house_state_inference_diagnostics(self) -> dict[str, Any]:
        module = getattr(self, "_house_state_module", None)
        if module is None or not hasattr(module, "diagnostics"):
            return {}
        diagnostics = module.diagnostics()
        return dict(diagnostics) if isinstance(diagnostics, dict) else {}

    def _house_state_model_health_attributes(self) -> dict[str, Any]:
        diagnostics = self._house_state_inference_diagnostics()
        return {
            "model_first_snapshot_ts": diagnostics.get("model_first_snapshot_ts"),
            "model_last_snapshot_ts": diagnostics.get("model_last_snapshot_ts"),
            "model_total_snapshots": int(diagnostics.get("model_total_snapshots") or 0),
            "approved_model_entries": len(diagnostics.get("approved_model_entries") or []),
        }

    def _sync_house_state_approval_state(self) -> None:
        approved: set[str] = set()
        rejected: set[str] = set()
        for record in self._approval_store.records():
            if record.proposal_type != HOUSE_STATE_PROPOSAL_TYPE:
                continue
            if record.decision == "approved":
                approved.add(record.context_key)
            elif record.decision == "rejected":
                rejected.add(record.context_key)
        self._house_state_module.sync_approval_state(approved, rejected)
        room_context_module = getattr(self, "_room_context_module", None)
        if room_context_module is not None:
            room_context_module.sync_approval_state(approved, rejected)

    def _sync_activity_approval_state(self) -> None:
        if not hasattr(self._approval_store, "records") or not hasattr(self, "_activity_module"):
            return
        approved: list[ActivityProposal] = []
        for record in self._approval_store.records():
            if record.proposal_type != ACTIVITY_PROPOSAL_TYPE:
                continue
            if record.decision != "approved":
                continue
            proposal = self._proposal_engine.proposal_by_id(record.proposal_id)
            if isinstance(proposal, ActivityProposal):
                approved.append(proposal)
                continue
            fallback = _activity_proposal_from_approval_record(record)
            if fallback is not None:
                approved.append(fallback)
        self._activity_module.sync_approved_proposals(approved)

    async def _async_run_proposal_tick(self) -> None:
        try:
            summary, changed = await self._async_reconcile_ha_backed_objects()
            if changed:
                await self._async_emit_reconciliation_events(summary)
            await self._proposal_engine.async_run()
            await self._async_evaluate_signal_discovery()
            await self._async_apply_accepted_signal_patches()
            await self._async_notify_pending_activity_proposals()
            self._write_event_store_sensor()
            await self.async_refresh()
        finally:
            self._schedule_proposal_tick()

    async def _async_handle_state_changed(self, entity_id: str) -> None:
        summary, changed = await self._async_reconcile_ha_backed_objects()
        if changed:
            await self._async_emit_reconciliation_events(summary)
            return
        if entity_id in self.engine.tracked_entity_ids():
            await self.async_request_evaluation(reason=f"state_changed:{entity_id}")

    async def _async_reconcile_ha_backed_objects(self) -> tuple[dict[str, object], bool]:
        options = dict(self.entry.options)
        updated_options, summary, changed = reconcile_ha_backed_options(
            options,
            ha_people=self._ha_people_inventory(),
            ha_areas=self._ha_area_inventory(),
        )
        self._ha_backed_reconciliation_summary = summary
        if changed:
            self.hass.config_entries.async_update_entry(self.entry, options=updated_options)
            self.last_options_snapshot = dict(updated_options)
        return summary, changed

    def _ha_people_inventory(self) -> list[dict[str, str]]:
        all_states = self._safe_all_states("person")
        people: list[dict[str, str]] = []
        for state in all_states:
            entity_id = str(getattr(state, "entity_id", "")).strip()
            if not entity_id.startswith("person."):
                continue
            name = str(
                getattr(state, "name", None)
                or getattr(state, "attributes", {}).get("friendly_name")
                or entity_id.split(".", 1)[1]
            ).strip()
            people.append({"entity_id": entity_id, "display_name": name})
        return people

    def _safe_all_states(self, domain: str | None = None) -> list[Any]:
        states = getattr(self.hass, "states", None)
        async_all = getattr(states, "async_all", None)
        if not callable(async_all):
            return []
        try:
            if domain is None:
                return list(async_all())
            return list(async_all(domain))
        except TypeError:
            return list(async_all())

    def _ha_area_inventory(self) -> list[dict[str, str]]:
        try:
            area_reg = ar.async_get(self.hass)
        except Exception:
            return []
        lister = getattr(area_reg, "async_list_areas", None)
        if not callable(lister):
            return []
        return [
            {"area_id": str(area.id), "display_name": str(area.name)}
            for area in lister()
            if getattr(area, "id", None)
        ]

    async def _async_emit_reconciliation_events(self, summary: dict[str, object]) -> None:
        people_summary = dict(summary.get("people") or {})
        rooms_summary = dict(summary.get("rooms") or {})

        new_people = [
            str(item) for item in list(people_summary.get("new_labels") or []) if str(item)
        ]
        new_rooms = [str(item) for item in list(rooms_summary.get("new_labels") or []) if str(item)]
        orphaned_people = [
            str(item) for item in list(people_summary.get("orphaned_labels") or []) if str(item)
        ]
        orphaned_rooms = [
            str(item) for item in list(rooms_summary.get("orphaned_labels") or []) if str(item)
        ]

        if new_people:
            await self.engine.async_emit_external_event(
                event_type="system.new_person_discovered",
                key=f"system.new_person_discovered:{','.join(sorted(new_people))}",
                severity="info",
                title="New Home Assistant person discovered",
                message=f"Heima discovered {len(new_people)} new Home Assistant person(s): {', '.join(new_people)}.",
                context={"people": new_people, "reconciliation": "ha_backed_people_rooms"},
            )
        if new_rooms:
            await self.engine.async_emit_external_event(
                event_type="system.new_room_discovered",
                key=f"system.new_room_discovered:{','.join(sorted(new_rooms))}",
                severity="info",
                title="New Home Assistant room discovered",
                message=f"Heima discovered {len(new_rooms)} new Home Assistant room(s): {', '.join(new_rooms)}.",
                context={"rooms": new_rooms, "reconciliation": "ha_backed_people_rooms"},
            )
        if orphaned_people:
            await self.engine.async_emit_external_event(
                event_type="system.person_binding_orphaned",
                key=f"system.person_binding_orphaned:{','.join(sorted(orphaned_people))}",
                severity="warning",
                title="Heima person binding orphaned",
                message=f"Heima found {len(orphaned_people)} orphaned person binding(s): {', '.join(orphaned_people)}.",
                context={"people": orphaned_people, "reconciliation": "ha_backed_people_rooms"},
            )
        if orphaned_rooms:
            await self.engine.async_emit_external_event(
                event_type="system.room_binding_orphaned",
                key=f"system.room_binding_orphaned:{','.join(sorted(orphaned_rooms))}",
                severity="warning",
                title="Heima room binding orphaned",
                message=f"Heima found {len(orphaned_rooms)} orphaned room binding(s): {', '.join(orphaned_rooms)}.",
                context={"rooms": orphaned_rooms, "reconciliation": "ha_backed_people_rooms"},
            )

    def _write_proposals_sensor(self, pending_count: int, attributes: dict) -> None:
        self.engine.state.set_sensor("heima_reaction_proposals", pending_count)
        self.engine.state.set_sensor_attributes("heima_reaction_proposals", attributes)

    def _write_event_store_sensor(self) -> None:
        diag = self._event_store.diagnostics()
        self.engine.state.set_sensor("heima_event_store", diag["total_events"])
        self.engine.state.set_sensor_attributes("heima_event_store", diag["by_type"])


def _proposal_from_house_state_candidate(
    candidate: LearnedHouseStateCandidate | LearnedRoomContextCandidate,
) -> ReactionProposal:
    """Build a resident-reviewable proposal for one learned house-state context."""
    identity_key = f"{HOUSE_STATE_PROPOSAL_TYPE}:{candidate.context_key}"
    return ReactionProposal(
        analyzer_id="house_state_inference",
        reaction_type=HOUSE_STATE_PROPOSAL_TYPE,
        description=(
            f"Learned house-state context predicts '{candidate.predicted_state}' "
            f"with {candidate.support}/{candidate.total} matching observations."
        ),
        confidence=candidate.confidence,
        origin="learned",
        followup_kind="discovery",
        identity_key=identity_key,
        suggested_reaction_config={
            "proposal_type": HOUSE_STATE_PROPOSAL_TYPE,
            "context_key": candidate.context_key,
            "context_snapshot": dict(candidate.context_snapshot),
            "predicted_state": candidate.predicted_state,
            "support": candidate.support,
            "total": candidate.total,
        },
    )


def _proposal_from_signal_suggestion(suggestion: SignalSuggestion) -> ReactionProposal:
    """Build an installer-reviewable proposal for one discovered signal."""
    signal_label = suggestion.signal_name or "learning source"
    return ReactionProposal(
        analyzer_id=SIGNAL_DISCOVERY_ANALYZER_ID,
        reaction_type=SIGNAL_DISCOVERY_REACTION_TYPE,
        description=(
            f"Entity {suggestion.entity_id} can be added as {signal_label} "
            f"for room '{suggestion.room_id}'."
        ),
        confidence=suggestion.confidence,
        origin="admin_authored",
        followup_kind="config_suggestion",
        identity_key=suggestion.identity_key,
        suggested_reaction_config=suggestion.options_patch.as_dict(),
    )


def _approval_record_from_house_state_proposal(
    proposal: ReactionProposal,
    *,
    decision: ApprovalDecision,
    approved_by: ApprovalActor,
) -> ApprovalRecord | None:
    """Convert a reviewed house-state proposal to a durable approval record."""
    cfg = dict(proposal.suggested_reaction_config)
    context_key = str(cfg.get("context_key") or "").strip()
    context_snapshot = cfg.get("context_snapshot")
    if not context_key or not isinstance(context_snapshot, dict) or not context_snapshot:
        return None
    return ApprovalRecord(
        proposal_id=proposal.proposal_id,
        proposal_type=HOUSE_STATE_PROPOSAL_TYPE,
        decision=decision,
        approved_by=approved_by,
        context_key=context_key,
        context_snapshot=dict(context_snapshot),
        metadata={
            "predicted_state": str(cfg.get("predicted_state") or ""),
            "support": cfg.get("support"),
            "total": cfg.get("total"),
            "confidence": proposal.confidence,
        },
    )


def _approval_record_from_activity_proposal(
    proposal: ActivityProposal,
    *,
    decision: ApprovalDecision,
    approved_by: ApprovalActor,
) -> ApprovalRecord | None:
    """Convert a reviewed activity proposal to a durable approval record."""
    context_key = activity_context_key(
        activity_name=proposal.activity_name,
        primitive_pattern=proposal.primitive_pattern,
        context_conditions=proposal.context_conditions,
    )
    context_snapshot = activity_context_snapshot(
        activity_name=proposal.activity_name,
        primitive_pattern=proposal.primitive_pattern,
        context_conditions=proposal.context_conditions,
    )
    if not context_key or not context_snapshot:
        return None
    return ApprovalRecord(
        proposal_id=proposal.proposal_id,
        proposal_type=ACTIVITY_PROPOSAL_TYPE,
        decision=decision,
        approved_by=approved_by,
        context_key=context_key,
        context_snapshot=dict(context_snapshot),
        metadata={
            "activity_name": proposal.activity_name,
            "primitive_pattern": sorted(proposal.primitive_pattern),
            "context_conditions": dict(proposal.context_conditions),
            "occurrence_count": proposal.occurrence_count,
            "confidence": proposal.confidence,
            "bootstrap": proposal.bootstrap,
        },
    )


def _activity_proposal_from_approval_record(record: ApprovalRecord) -> ActivityProposal | None:
    snapshot = dict(record.context_snapshot)
    activity_name = str(snapshot.get("activity_name") or "").strip()
    primitive_pattern = snapshot.get("primitive_pattern")
    if not activity_name or not isinstance(primitive_pattern, list | tuple | set | frozenset):
        return None
    context_conditions = snapshot.get("context_conditions")
    if not isinstance(context_conditions, dict):
        context_conditions = {}
    return ActivityProposal(
        proposal_id=record.proposal_id,
        activity_name=activity_name,
        primitive_pattern=frozenset(str(item) for item in primitive_pattern if str(item).strip()),
        context_conditions=dict(context_conditions),
        occurrence_count=int(record.metadata.get("occurrence_count") or 0),
        confidence=float(record.metadata.get("confidence") or 1.0),
        bootstrap=bool(record.metadata.get("bootstrap", False)),
        status=record.decision,
    )


def _proposal_review_type(proposal: object | None) -> str:
    if proposal is None:
        return ""
    proposal_type = str(getattr(proposal, "proposal_type", "") or "").strip()
    if proposal_type:
        return proposal_type
    return str(getattr(proposal, "reaction_type", "") or "").strip()


def _coerce_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _state_event_numeric_state(state: object) -> float | None:
    return _coerce_float(getattr(state, "state", None))


def _entity_device_class(entry: Any, state: Any) -> str | None:
    for source in (entry, state):
        if source is None:
            continue
        attrs = getattr(source, "attributes", {})
        for key in ("device_class", "original_device_class"):
            value = getattr(source, key, None)
            if not value and isinstance(attrs, dict):
                value = attrs.get(key)
            clean = str(value or "").strip().lower()
            if clean:
                return clean
    return None


def _entity_unit_of_measurement(entry: Any, state: Any) -> str | None:
    for source in (state, entry):
        if source is None:
            continue
        attrs = getattr(source, "attributes", {})
        value = getattr(source, "unit_of_measurement", None)
        if not value and isinstance(attrs, dict):
            value = attrs.get("unit_of_measurement")
        clean = str(value or "").strip()
        if clean:
            return clean
    return None


def _entity_entry_area_id(entry: Any, device_entries: dict[str, Any]) -> str | None:
    area_id = str(getattr(entry, "area_id", "") or "").strip()
    if area_id:
        return area_id
    device_id = str(getattr(entry, "device_id", "") or "").strip()
    if not device_id:
        return None
    device = device_entries.get(device_id)
    area_id = str(getattr(device, "area_id", "") or "").strip()
    return area_id or None


def _area_name_from_id(area_id: str | None, area_entries: dict[str, Any]) -> str | None:
    if not area_id:
        return None
    area = area_entries.get(area_id)
    name = str(getattr(area, "name", "") or "").strip()
    return name or None


def _house_state_notification_id(identity_key: str) -> str:
    safe = "".join(ch if ch.isalnum() else "_" for ch in identity_key.lower()).strip("_")
    return f"heima_house_state_proposal_{safe[:120]}"


def _activity_notification_id(identity_key: str) -> str:
    safe = "".join(ch if ch.isalnum() else "_" for ch in identity_key.lower()).strip("_")
    return f"heima_activity_proposal_{safe[:120]}"


def _signal_discovery_notification_id(entity_id: str) -> str:
    safe = "".join(ch if ch.isalnum() else "_" for ch in entity_id.lower()).strip("_")
    return f"heima_installer_signal_discovery_{safe[:120]}"


def _installer_notification_id(identity_key: str) -> str:
    safe = "".join(ch if ch.isalnum() else "_" for ch in identity_key.lower()).strip("_")
    return f"heima_installer_{safe[:120]}"


def _health_event_record(event: dict[str, Any]) -> dict[str, Any]:
    context = event.get("context") if isinstance(event.get("context"), dict) else {}
    return {
        "type": str(event.get("type") or ""),
        "key": str(event.get("key") or ""),
        "severity": str(event.get("severity") or ""),
        "title": str(event.get("title") or ""),
        "message": str(event.get("message") or ""),
        "context": dict(context),
        "event_id": str(event.get("event_id") or ""),
        "ts": str(event.get("ts") or ""),
    }


def _finding_anomaly_types(findings: list[Any]) -> set[str]:
    anomaly_types: set[str] = set()
    for finding in findings:
        payload = getattr(finding, "payload", None)
        anomaly_type = str(getattr(payload, "anomaly_type", "") or "").strip()
        if anomaly_type:
            anomaly_types.add(anomaly_type)
    return anomaly_types


def _sensorless_occupancy_room_ids(options: dict[str, Any]) -> set[str]:
    """Return rooms eligible for occupancy inference."""
    room_ids: set[str] = set()
    for room in options.get(OPT_ROOMS, []):
        if not isinstance(room, dict):
            continue
        room_id = str(room.get("room_id") or "").strip()
        if not room_id:
            continue
        mode = str(room.get("occupancy_mode") or "derived").strip().lower()
        if mode != "derived":
            continue
        if room_occupancy_source_entity_ids(room):
            continue
        room_ids.add(room_id)
    return room_ids


def _installer_notification_message(event: dict[str, Any]) -> str:
    context = event.get("context") if isinstance(event.get("context"), dict) else {}
    check_id = str(context.get("check_id") or "")
    anomaly_type = str(context.get("anomaly_type") or "")
    details = []
    if anomaly_type:
        details.append(f"Anomaly type: {anomaly_type}")
    if check_id:
        details.append(f"Invariant check: {check_id}")
    weekday = context.get("weekday")
    if weekday not in (None, ""):
        details.append(f"Weekday: {_weekday_name(weekday)}")
    hour_bucket = context.get("current_hour_bucket", context.get("hour_bucket"))
    if hour_bucket not in (None, ""):
        details.append(f"Observed hour: {_hour_bucket_label(hour_bucket)}")
    baseline_hour = context.get("baseline_hour_bucket", context.get("baseline_hour"))
    if baseline_hour not in (None, ""):
        details.append(f"Historical median hour: {_hour_bucket_label(baseline_hour)}")
    details.append(f"Severity: {str(event.get('severity') or 'unknown')}")
    details.append(f"Event key: {str(event.get('key') or '')}")
    return "\n".join(
        [
            str(event.get("message") or "Heima needs installer attention."),
            "",
            *details,
        ]
    )


def _house_state_proposal_notification_message(
    *,
    proposal_id: str,
    context_snapshot: dict[str, object],
    confidence: float,
) -> str:
    predicted_state = str(context_snapshot.get("predicted_state") or "unknown")
    weekday = context_snapshot.get("weekday")
    hour_bucket = context_snapshot.get("hour_bucket")
    rooms = context_snapshot.get("rooms")
    if isinstance(rooms, list | tuple):
        room_label = ", ".join(str(room) for room in rooms) or "no specific room"
    else:
        room_label = "no specific room"
    anyone_home = "someone is home" if context_snapshot.get("anyone_home") else "no one is home"
    return (
        "Heima learned a recurring house-state context and needs a resident review.\n\n"
        f"Suggested state: {predicted_state}\n"
        f"Context: {_weekday_name(weekday)}, {_hour_bucket_label(hour_bucket)}, "
        f"rooms: {room_label}, {anyone_home}\n"
        f"Confidence: {confidence:.0%}\n\n"
        "Open the Heima dashboard to approve or reject this proposal.\n"
        f"Proposal ID: {proposal_id}"
    )


def _weekday_name(value: Any) -> str:
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    try:
        weekday = int(value)
    except (TypeError, ValueError):
        return str(value)
    return days[weekday] if 0 <= weekday < len(days) else str(value)


def _hour_bucket_label(value: Any) -> str:
    try:
        hour = float(value)
    except (TypeError, ValueError):
        return str(value)
    whole_hour = int(hour)
    minute = round((hour - whole_hour) * 60)
    if minute == 60:
        whole_hour += 1
        minute = 0
    return f"{whole_hour % 24:02d}:{minute:02d}"


def _activity_proposal_notification_message(
    *,
    proposal_id: str,
    proposal: ActivityProposal,
) -> str:
    pattern = ", ".join(sorted(proposal.primitive_pattern)) or "unknown activities"
    room_id = str(proposal.context_conditions.get("room_id") or "").strip()
    hour_range = proposal.context_conditions.get("hour_range")
    context_parts: list[str] = []
    if room_id:
        context_parts.append(f"room {room_id}")
    if isinstance(hour_range, list | tuple) and len(hour_range) == 2:
        context_parts.append(f"hours {hour_range[0]}-{hour_range[1]}")
    context = ", ".join(context_parts) if context_parts else "no specific context"
    return (
        "Heima found a recurring composite activity and needs a resident review.\n\n"
        f"Suggested activity: {proposal.activity_name}\n"
        f"Primitive pattern: {pattern}\n"
        f"Context: {context}\n"
        f"Confidence: {proposal.confidence:.0%}\n\n"
        "Open the Heima dashboard to approve or reject this proposal.\n"
        f"Proposal ID: {proposal_id}"
    )
