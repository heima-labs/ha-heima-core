"""Heima runtime engine — orchestrates domain handlers."""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from dataclasses import replace as dataclass_replace
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant
from homeassistant.exceptions import ServiceNotFound
from homeassistant.util import dt as dt_util

from ..actuators import ActuatorCache
from ..const import (
    DEFAULT_LIGHTING_APPLY_MODE,
    DEFAULT_OCCUPANCY_MISMATCH_MIN_DERIVED_ROOMS,
    DEFAULT_OCCUPANCY_MISMATCH_PERSIST_S,
    DEFAULT_OCCUPANCY_MISMATCH_POLICY,
    OPT_ACTIVITY_BINDINGS,
    OPT_CALENDAR,
    OPT_HEATING,
    OPT_HOUSE_SIGNALS,
    OPT_HOUSE_STATE_CONFIG,
    OPT_LIGHTING_APPLY_MODE,
    OPT_LIGHTING_ROOMS,
    OPT_LIGHTING_ZONES,
    OPT_NOTIFICATIONS,
    OPT_PEOPLE_ANON,
    OPT_PEOPLE_DEBUG_ALIASES,
    OPT_PEOPLE_NAMED,
    OPT_REACTIONS,
    OPT_ROOM_ACTUATORS,
    OPT_ROOM_OPENINGS,
    OPT_ROOMS,
    OPT_SECURITY,
)
from ..entities.registry import build_registry
from ..models import HeimaOptions
from ..room_sources import room_all_source_entity_ids, room_occupancy_source_entity_ids
from ..room_topology import TopologyGraphCache
from .activity_detectors import build_activity_detectors
from .analyzers.base import ReactionProposal
from .analyzers.context_episode_sampling import canonicalize_context_snapshot
from .behaviors.base import HeimaBehavior
from .behaviors.event_recorder import EventRecorderBehavior
from .checkpoint_store import (
    MAX_CHECKPOINT_ENTITIES,
    CheckpointEntityState,
    RuntimeCheckpoint,
    RuntimeCheckpointStore,
)
from .contracts import (
    ApplyPlan,
    ApplyStep,
    EventSeverity,
    HeimaEvent,
    ScriptApplyBatch,
    domain_step_source,
    is_authoritative_source,
    reaction_id_from_step_source,
    reaction_step_source,
    resident_response_step_source,
    step_source_legacy_key,
    timeout_step_source,
)
from .dag import resolve_dag
from .domain_result_bag import DomainResultBag
from .domains.activity_domain import ActivityDomain
from .domains.calendar import CalendarDomain
from .domains.events import EventsDomain
from .domains.heating import HeatingDomain, HeatingDomainResult
from .domains.house_state import HouseStateDomain
from .domains.lighting import LightingDomain, LightingDomainResult
from .domains.occupancy import OccupancyDomain
from .domains.people import PeopleDomain, PeopleResult
from .domains.security import SecurityDomain, SecurityDomainResult
from .domains.security_camera_evidence import (
    SecurityCameraEvidenceProvider,
    SecurityCameraEvidenceResult,
)
from .external_context import ExternalContext, ExternalContextNormalizer
from .inference import (
    ActivitySignal,
    HeatingSignal,
    HouseSnapshot,
    HouseStateSignal,
    ILearningModule,
    InferenceContext,
    InferenceSignal,
    LightingSignal,
    OccupancySignal,
    SignalRouter,
    SnapshotStore,
)
from .invariant_check import InvariantCheckState, evaluate_invariant_state
from .invariants import (
    HeatingHomeEmpty,
    PresenceWithoutOccupancy,
    SecurityPresenceMismatch,
    SensorStuck,
)
from .manual_hold import ManualHoldManager, ManualHoldReason, ManualHoldScope
from .normalization import NormalizedObservation
from .normalization.service import InputNormalizer
from .notifications import HeimaEventPipeline
from .observability import RuntimeActivityEvent, RuntimeObservabilityBuffer
from .outcome_tracker import OutcomeTracker
from .plugin_contracts import IDomainPlugin, IInvariantCheck, InvariantViolation
from .proposal_engine import ProposalEngine
from .reactions import (
    create_builtin_reaction_plugin_registry,
    create_context_conditioned_lighting_runtime_confirmation_descriptor,
    normalize_reaction_options_payload,
    resolve_reaction_type,
)
from .reactions.base import HeimaReaction
from .recovery import (
    CheckpointDifference,
    CheckpointDifferenceKind,
    CheckpointRecoveryStatus,
    CriticalEntityState,
    RecoveryContext,
    RecoveryEntityRole,
    RecoveryEvaluationInput,
    RecoveryManager,
)
from .room_context import (
    RoomDeviceContext,
    RoomDeviceContextBuilder,
    serialize_room_device_context,
)
from .runtime_confirmation import (
    FAILURE_ALL_STEPS_BLOCKED,
    FAILURE_MANUAL_HOLD_ACTIVE,
    ExecutionPolicy,
    RuntimeActionRequest,
    RuntimeApplyResult,
    RuntimeConfirmationDescriptor,
    RuntimeRequestStatus,
    evaluate_step_dependencies,
    fail_if_zero_applied,
    resolve_execution_policy_config,
    resolve_runtime_request,
)
from .scheduler import ScheduledRuntimeJob
from .snapshot import DecisionSnapshot
from .snapshot_buffer import SnapshotBuffer
from .state_store import CanonicalState

_LOGGER = logging.getLogger(__name__)

RuntimeConfirmationRequestHandler = Callable[
    [RuntimeActionRequest], Awaitable[RuntimeActionRequest]
]

_REMOVED_REACTION_TYPES = {
    "room_darkness_lighting_assist",
    "room_contextual_lighting_assist",
}

_LIGHTING_MIN_SECONDS_BETWEEN_APPLIES = 10
_RUNTIME_CHECKPOINT_WRITE_JOB_ID = "recovery.checkpoint.write"
_RECOVERY_STABILIZATION_JOB_ID = "recovery.stabilization"
_RECOVERY_DEGRADED_TIMEOUT_JOB_ID = "recovery.degraded_timeout"
_RUNTIME_CHECKPOINT_WRITE_DELAY_S = 60.0
_CHECKPOINT_POWER_RESTORE_DOMAINS = {"climate", "cover", "fan", "light", "switch"}

# Maps plugin domain_id to the InferenceSignal subclass it can consume (spec §10.8).
_PLUGIN_SIGNAL_TYPE: dict[str, type] = {
    "lighting": LightingSignal,
    "heating": HeatingSignal,
}
_HOUSE_STATE_DOMAIN_SIGNAL_SOURCE_IDS = {
    "weekday_state",
    "house_state_inference",
    "room_context",
}


@dataclass(frozen=True)
class EngineHealth:
    """Health status for the runtime engine."""

    ok: bool
    reason: str


def _constraint_blocker(step: "ApplyStep", constraints: set[str]) -> str:
    """Return the constraint tag that blocks this step, or '' if none."""
    if "security.armed_away" in constraints:
        # Block lighting activations while armed away, regardless of whether they
        # come from the lighting domain pipeline or a direct scheduled routine.
        if step.action == "scene.turn_on":
            return "security.armed_away"
        if step.action == "light.turn_on":
            return "security.armed_away"
        if step.domain == "lighting" and step.action != "light.turn_off":
            return "security.armed_away"
    return ""


def _is_armed_security_state(state: str) -> bool:
    return state in {"armed_away", "armed_home", "armed_night", "armed_vacation"}


def _entity_domain(entity_id: str) -> str:
    return str(entity_id or "").split(".", 1)[0] or "unknown"


def _isoformat_or_none(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.isoformat()
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.isoformat()


def _tuple_of_strings(value: Any) -> tuple[str, ...]:
    if isinstance(value, str):
        return tuple(item.strip() for item in value.split(",") if item.strip())
    if isinstance(value, list | tuple | set):
        return tuple(sorted(str(item).strip() for item in value if str(item).strip()))
    return ()


class HeimaEngine:
    """Core runtime engine with canonical compute pipeline."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self._hass = hass
        self._entry = entry
        self._options = HeimaOptions.from_entry(entry)
        self._health = EngineHealth(ok=True, reason="initialized")
        self._snapshot = DecisionSnapshot.empty()
        self._state = CanonicalState()
        self._apply_plan = ApplyPlan.empty()
        self._last_engine_enabled_state: bool | None = None
        self._normalizer = InputNormalizer(hass)
        self._ext_ctx_normalizer = ExternalContextNormalizer(hass)
        self._ext_ctx_normalizer.update_config(dict(entry.options))
        self._external_context: ExternalContext = ExternalContext.empty()
        self._context_builder: Any = None
        self._events_domain = EventsDomain(hass)
        self._security_camera_evidence_provider = SecurityCameraEvidenceProvider(
            hass, self._normalizer
        )
        self._people_domain = PeopleDomain(hass, self._normalizer)
        self._occupancy_domain = OccupancyDomain(hass, self._normalizer)
        self._activity_domain = ActivityDomain(event_callback=self._queue_event)
        self._calendar_domain = CalendarDomain(hass)
        self._house_state_domain = HouseStateDomain(hass, self._normalizer)
        self._lighting_domain = LightingDomain(hass, self._normalizer)
        self._heating_domain = HeatingDomain(hass, self._normalizer)
        self._security_domain = SecurityDomain(hass, self._normalizer)
        self._current_security_camera_evidence: SecurityCameraEvidenceResult | None = None
        self._registered_domain_plugins: dict[str, IDomainPlugin] = {}
        self._domain_plugin_order: list[IDomainPlugin] = []
        self._domain_plugins_finalized = False
        self._invariant_checks: list[IInvariantCheck] = []
        self._invariant_states: dict[str, InvariantCheckState] = {}
        self._last_domain_results = DomainResultBag.empty()
        self._timed_rechecks: dict[str, dict[str, Any]] = {}
        self._last_config_issues_fingerprint: str | None = None
        self._active_constraints: set[str] = set()
        self._behaviors: list[HeimaBehavior] = []
        self._reactions: list[HeimaReaction] = []
        self._muted_reactions: set[str] = set()
        self._configured_reaction_ids: set[str] = set()
        self._runtime_confirmation_request_handler: RuntimeConfirmationRequestHandler | None = None
        self._runtime_confirmation_descriptors: dict[str, RuntimeConfirmationDescriptor] = {}
        self._snapshot_buffer = SnapshotBuffer()
        self._observability = RuntimeObservabilityBuffer()
        self._recovery_manager = RecoveryManager()
        self._runtime_context: dict[str, Any] = {}
        self._runtime_checkpoint_store: RuntimeCheckpointStore | None = None
        self._last_runtime_checkpoint_key: str | None = None
        self._pending_runtime_checkpoint_reason: str | None = None
        self._heima_started_at = datetime.now(timezone.utc).isoformat()
        self._startup_recovery_pending = True
        self._security_unavailable_recovery_event_active = False
        self._last_recovery_event_state = "normal"
        self._last_checkpoint_invalid_event_key: str | None = None
        self._recent_script_applies: dict[str, ScriptApplyBatch] = {}
        self._manual_hold_manager = ManualHoldManager()
        self._reaction_plugin_registry = create_builtin_reaction_plugin_registry()
        self.register_runtime_confirmation_descriptor(
            create_context_conditioned_lighting_runtime_confirmation_descriptor()
        )
        self._signal_router = SignalRouter()
        self._learning_modules: list[ILearningModule] = []
        self._last_signal_buckets: dict[type, list[InferenceSignal]] = {}
        self._house_snapshot_store: SnapshotStore | None = None
        self._outcome_tracker: OutcomeTracker | None = None
        self._event_recorder: EventRecorderBehavior | None = None
        self._proposal_engine: ProposalEngine | None = None
        self._room_context_builder: RoomDeviceContextBuilder | None = None
        self._current_room_device_context: dict[str, RoomDeviceContext] = {}
        self._room_topology_cache: TopologyGraphCache | None = None
        self._actuator_cache: ActuatorCache | None = None
        self._configure_activity_detectors(dict(entry.options))
        self._bind_domain_plugin_runtime()

    @property
    def health(self) -> EngineHealth:
        return self._health

    @property
    def snapshot_history(self) -> list[DecisionSnapshot]:
        """Chronological list of recent snapshots (oldest first, newest last)."""
        return self._snapshot_buffer.history()

    @property
    def snapshot(self) -> DecisionSnapshot:
        return self._snapshot

    @property
    def state(self) -> CanonicalState:
        return self._state

    @property
    def event_pipeline(self) -> HeimaEventPipeline:
        """Expose the event pipeline for integration-owned runtime controllers."""
        return self._events_domain.pipeline

    @property
    def notifications_config(self) -> dict[str, Any]:
        """Return the current notifications configuration."""
        return self._notifications_config()

    def set_room_context_builder(self, builder: RoomDeviceContextBuilder) -> None:
        """Bind the room context builder used by the runtime cycle."""
        self._room_context_builder = builder

    def set_room_topology_cache(self, cache: TopologyGraphCache) -> None:
        """Bind the room topology cache used by the runtime cycle."""
        self._room_topology_cache = cache

    def set_actuator_cache(self, cache: ActuatorCache) -> None:
        """Bind the actuator registry cache used by the runtime cycle."""
        self._actuator_cache = cache

    @property
    def lighting_last_apply_ts_by_room(self) -> dict[str, float]:
        """Wall-clock timestamps of the last Heima lighting apply per room_id.

        Used by LightingRecorderBehavior to distinguish Heima-applied changes
        from user-initiated light changes.
        """
        return self._lighting_domain.last_apply_ts_by_room

    @property
    def lighting_recent_apply_state(self) -> dict[str, Any]:
        """Recent lighting apply provenance for recorder attribution."""
        state = self._lighting_domain.recent_apply_state()
        state["scripts"] = {
            script_id: payload.as_dict()
            for script_id, payload in self._recent_script_applies.items()
        }
        return state

    def register_learning_module(self, module: ILearningModule) -> None:
        """Register a learning module for per-cycle signal collection."""
        self._learning_modules.append(module)

    def set_snapshot_store(self, store: SnapshotStore) -> None:
        """Set the snapshot store for write-on-change persistence."""
        self._house_snapshot_store = store

    def set_runtime_checkpoint_store(self, store: RuntimeCheckpointStore) -> None:
        """Set the runtime checkpoint store for recovery persistence."""
        self._runtime_checkpoint_store = store
        self.restore_runtime_from_checkpoint()

    def restore_runtime_from_checkpoint(self) -> None:
        """Restore domain runtime that is safe to carry across HA restarts."""
        store = self._runtime_checkpoint_store
        if store is None:
            return
        if not hasattr(store, "checkpoint_for_entry"):
            return
        checkpoint = store.checkpoint_for_entry(str(getattr(self._entry, "entry_id", "")))
        if checkpoint is None:
            return
        self._heating_domain.restore_checkpoint_runtime(dict(checkpoint.heating))

    def set_outcome_tracker(self, tracker: OutcomeTracker) -> None:
        """Set the outcome tracker for reaction verification."""
        self._outcome_tracker = tracker

    def set_event_recorder(self, behavior: EventRecorderBehavior) -> None:
        """Set the event recorder used for current-cycle outcome observations."""
        self._event_recorder = behavior

    def set_proposal_engine(self, engine: ProposalEngine) -> None:
        """Set the proposal engine used for degradation proposals."""
        self._proposal_engine = engine

    def _infer_step_room_id(self, step: ApplyStep) -> str | None:
        """Best-effort room scope for a reaction-generated step."""
        reaction = self._reaction_from_step_source(step)
        if reaction is None:
            return None
        try:
            diagnostics = reaction.diagnostics()
        except Exception:
            return None
        room_id = diagnostics.get("room_id") if isinstance(diagnostics, dict) else None
        if isinstance(room_id, str) and room_id.strip():
            return room_id.strip()
        return None

    def _reaction_from_step_source(self, step: ApplyStep) -> HeimaReaction | None:
        """Return the originating reaction when a step source is reaction-tagged."""
        reaction_id = reaction_id_from_step_source(step)
        if not reaction_id:
            return None
        return next((item for item in self._reactions if item.reaction_id == reaction_id), None)

    def _register_pending_apply_for_step(self, step: ApplyStep) -> None:
        """Register pending apply provenance for a step about to execute."""
        if self._recovery_active():
            return
        reaction = self._reaction_from_step_source(step)
        if reaction is None:
            self._manual_hold_manager.register_pending_apply(step)
            return
        register_pending = getattr(reaction, "register_pending_apply_for_step", None)
        if callable(register_pending):
            register_pending(step)
            return
        self._manual_hold_manager.register_pending_apply(
            step,
            source_reaction_type=self._reaction_type_for_reaction_id(reaction.reaction_id),
        )

    def _reaction_type_for_reaction_id(self, reaction_id: str) -> str | None:
        provenance = self._configured_reaction_metadata(reaction_id)
        reaction_type = provenance.get("reaction_type")
        if isinstance(reaction_type, str) and reaction_type.strip():
            return reaction_type.strip()
        return None

    def signal_bucket(self, room_id: str, signal_name: str) -> str | None:
        """Return the current canonical bucket for a room signal when available."""
        for behavior in self._behaviors:
            bucket_for = getattr(behavior, "bucket_for", None)
            if callable(bucket_for):
                try:
                    bucket = bucket_for(room_id, signal_name)
                except Exception:
                    continue
                if isinstance(bucket, str) and bucket.strip():
                    return bucket.strip()
        return None

    def handle_smart_lighting_state_changed(self, event: Event) -> None:
        """Route light state changes to smart lighting reactions for override handling."""
        entity_id = str(event.data.get("entity_id") or "").strip()
        if not entity_id.startswith("light."):
            return
        new_state = event.data.get("new_state")
        state_value = str(getattr(new_state, "state", "") or "").strip().lower()
        if state_value not in {"on", "off"}:
            return
        for reaction in self._reactions:
            tracks = getattr(reaction, "tracks_light_entity", None)
            if not callable(tracks) or not bool(tracks(entity_id)):
                continue
            consume_pending = getattr(reaction, "consume_pending_apply", None)
            if callable(consume_pending) and bool(consume_pending(entity_id, new_state)):
                continue
            if self._recovery_active():
                continue
            handle_external = getattr(reaction, "handle_external_light_change", None)
            if callable(handle_external):
                handle_external(entity_id, state_value)

    def handle_camera_privacy_state_changed(self, event: Event) -> None:
        """Route configured camera privacy switch changes to manual-hold handling."""
        entity_id = str(event.data.get("entity_id") or "").strip()
        if not entity_id or entity_id not in self._camera_privacy_scopes_by_entity():
            return
        old_state = event.data.get("old_state")
        new_state = event.data.get("new_state")
        old_state_value = str(getattr(old_state, "state", "") or "").strip().lower()
        state_value = str(getattr(new_state, "state", "") or "").strip().lower()
        if old_state_value not in {"on", "off"}:
            return
        if state_value not in {"on", "off"}:
            return
        if old_state_value == state_value:
            return
        if self._manual_hold_manager.classify_state_change(entity_id, new_state) == "heima_owned":
            return
        if self._recovery_active():
            return
        scope = self._camera_privacy_scopes_by_entity()[entity_id]
        self._manual_hold_manager.activate_hold(
            scope,
            ManualHoldReason(
                kind=f"external_{state_value}",
                source_entity=entity_id,
                message="External camera privacy switch change",
            ),
            release_policy="manual_clear",
        )

    def handle_security_state_changed_for_camera_privacy(self, event: Event) -> None:
        """Release implicit camera privacy holds when the alarm is armed from disarmed."""
        old_state = self._normalize_security_event_state(event.data.get("old_state"))
        new_state = self._normalize_security_event_state(event.data.get("new_state"))
        if old_state != "disarmed" or not _is_armed_security_state(new_state):
            return
        for scope in self._camera_privacy_scopes_by_entity().values():
            self._manual_hold_manager.release_scope(scope, reason_kind="external_off")
            self._manual_hold_manager.release_scope(scope, reason_kind="external_on")

    def signal_burst_recent(self, room_id: str, signal_name: str, *, window_s: int) -> bool:
        """Return whether a canonical burst was observed recently for a room signal."""
        for behavior in self._behaviors:
            burst_recent_for = getattr(behavior, "burst_recent_for", None)
            if not callable(burst_recent_for):
                continue
            try:
                if bool(burst_recent_for(room_id, signal_name, window_s=window_s)):
                    return True
            except Exception:
                continue
        return False

    def room_occupancy_age_s(self, room_id: str) -> float | None:
        """Return effective occupancy age in seconds for a room when currently occupied."""
        trace = dict(self._occupancy_domain.room_trace).get(room_id)
        room_trace = dict(trace or {})
        if str(room_trace.get("effective_state") or "") != "on":
            return None
        effective_since = room_trace.get("effective_since")
        if not isinstance(effective_since, (int, float)):
            return None
        age = time.monotonic() - float(effective_since)
        return age if age >= 0 else 0.0

    async def async_initialize(self) -> None:
        _LOGGER.debug("Heima engine initialize")
        self._options = HeimaOptions.from_entry(self._entry)
        self._health = EngineHealth(ok=True, reason="initialized")
        self._rebuild_configured_reactions()
        self._build_default_state()
        for behavior in self._behaviors:
            try:
                await behavior.async_setup()
            except Exception:
                _LOGGER.exception("Behavior %s raised in async_setup", behavior.behavior_id)
        await self.async_evaluate(reason="initialize")

    async def async_shutdown(self) -> None:
        _LOGGER.debug("Heima engine shutdown")
        await self.async_write_runtime_checkpoint(reason="shutdown")
        self._health = EngineHealth(ok=True, reason="shutdown")
        for behavior in self._behaviors:
            try:
                await behavior.async_teardown()
            except Exception:
                _LOGGER.exception("Behavior %s raised in async_teardown", behavior.behavior_id)

    async def async_reload_options(
        self,
        entry: ConfigEntry,
        *,
        changed_keys: set[str] | None = None,
    ) -> None:
        _LOGGER.debug("Heima engine reload options")
        self._entry = entry
        self._migrate_legacy_reaction_types()
        self._options = HeimaOptions.from_entry(entry)
        self._ext_ctx_normalizer.update_config(dict(entry.options))
        self._configure_activity_detectors(dict(entry.options))
        if self._room_context_builder is not None:
            self._room_context_builder.mark_stale()
        if self._room_topology_cache is not None:
            self._room_topology_cache.mark_stale()
        if self._actuator_cache is not None:
            self._actuator_cache.mark_stale()
        self._reset_domains_for_reload(changed_keys)
        self._recent_script_applies = {}
        self._last_config_issues_fingerprint = None
        options = dict(entry.options)
        for behavior in self._behaviors:
            try:
                behavior.on_options_reloaded(options)
            except Exception:
                _LOGGER.exception("Behavior %s raised in on_options_reloaded", behavior.behavior_id)
                self._queue_behavior_error_event(
                    component="behavior",
                    object_id=behavior.behavior_id,
                    hook="on_options_reloaded",
                    error="exception_raised",
                )
        for reaction in self._reactions:
            try:
                reaction.on_options_reloaded(options)
            except Exception:
                _LOGGER.exception("Reaction %s raised in on_options_reloaded", reaction.reaction_id)
                self._queue_behavior_error_event(
                    component="reaction",
                    object_id=reaction.reaction_id,
                    hook="on_options_reloaded",
                    error="exception_raised",
                )
        # Rebuild reactions from accepted proposals (may add/remove configured reactions)
        self._rebuild_configured_reactions()
        # Restore persisted mute state from options
        persisted_muted = set(options.get("reactions", {}).get("muted", []))
        known_ids = {r.reaction_id for r in self._reactions}
        self._muted_reactions = persisted_muted & known_ids
        if changed_keys is None:
            self._build_default_state()
        await self.async_evaluate(reason="options_reloaded")

    def _reset_domains_for_reload(self, changed_keys: set[str] | None) -> None:
        if changed_keys is None:
            self._security_camera_evidence_provider.reset()
            self._people_domain.reset()
            self._occupancy_domain.reset()
            self._activity_domain.reset()
            self._calendar_domain.reset()
            self._house_state_domain.reset()
            self._lighting_domain.reset()
            self._heating_domain.reset()
            self._security_domain.reset()
            self._bind_domain_plugin_runtime()
            return

        changed = set(changed_keys)
        if OPT_PEOPLE_ANON in changed:
            self._people_domain.reset()
        if OPT_ACTIVITY_BINDINGS in changed:
            self._configure_activity_detectors(dict(self._entry.options))
        if OPT_CALENDAR in changed:
            self._calendar_domain.reset()
        if changed & {OPT_HOUSE_SIGNALS, OPT_HOUSE_STATE_CONFIG, OPT_CALENDAR}:
            self._house_state_domain.reset()
        if changed & {OPT_LIGHTING_ROOMS, OPT_LIGHTING_APPLY_MODE}:
            self._lighting_domain.reset()
        if OPT_HEATING in changed:
            self._heating_domain.reset()
        if OPT_SECURITY in changed:
            self._security_camera_evidence_provider.reset()
            self._security_domain.reset()
        self._bind_domain_plugin_runtime()

    # ------------------------------------------------------------------
    # Behavior registration
    # ------------------------------------------------------------------

    def set_context_builder(self, context_builder: Any) -> None:
        """Wire the coordinator's ContextBuilder so ext_ctx is propagated each cycle."""
        self._context_builder = context_builder

    def register_behavior(self, behavior: HeimaBehavior) -> None:
        """Register a behavior. Call before first async_evaluate."""
        self._behaviors.append(behavior)
        _LOGGER.debug("Heima behavior registered: %s", behavior.behavior_id)

    def register_reaction(self, reaction: HeimaReaction) -> None:
        """Register a reactive behavior. Call before first async_evaluate."""
        self._reactions.append(reaction)
        _LOGGER.debug("Heima reaction registered: %s", reaction.reaction_id)

    def builtin_invariant_checks(self) -> list[IInvariantCheck]:
        """Return built-in invariant checks owned by this engine."""
        return [
            PresenceWithoutOccupancy(),
            SecurityPresenceMismatch(),
            HeatingHomeEmpty(),
            SensorStuck(),
        ]

    def register_invariant_check(self, check: IInvariantCheck) -> None:
        """Register a per-cycle invariant check."""
        if any(existing.check_id == check.check_id for existing in self._invariant_checks):
            raise ValueError(f"Duplicate invariant check id: {check.check_id}")
        self._invariant_checks.append(check)
        self._invariant_states.setdefault(check.check_id, InvariantCheckState())
        _LOGGER.debug("Heima invariant check registered: %s", check.check_id)

    def _configure_activity_detectors(self, options: dict[str, Any]) -> None:
        """Rebuild primitive activity detectors from activity binding options."""
        self._activity_domain.reset()
        self._activity_domain = ActivityDomain(event_callback=self._queue_event)
        for detector in build_activity_detectors(options.get(OPT_ACTIVITY_BINDINGS, {})):
            self._activity_domain.register_detector(detector)

    def builtin_domain_plugins(self) -> list[IDomainPlugin]:
        """Return built-in domain plugins owned by this engine."""
        return [self._security_domain, self._lighting_domain, self._heating_domain]

    def register_plugin(self, plugin: IDomainPlugin) -> None:
        """Register a domain plugin before DAG finalization."""
        domain_id = plugin.domain_id
        existing = self._registered_domain_plugins.get(domain_id)
        if existing is plugin:
            return
        if self._domain_plugins_finalized:
            raise RuntimeError("Cannot register domain plugin after finalize_dag()")
        if existing is not None:
            raise ValueError(f"Duplicate domain plugin id: {domain_id}")
        self._registered_domain_plugins[domain_id] = plugin
        _LOGGER.debug("Heima domain plugin registered: %s", domain_id)

    def finalize_dag(self) -> None:
        """Resolve the domain plugin DAG once for this engine instance."""
        self._domain_plugin_order = resolve_dag(self._registered_domain_plugins.values())
        self._domain_plugins_finalized = True
        _LOGGER.debug(
            "Heima domain plugin DAG finalized: %s",
            [plugin.domain_id for plugin in self._domain_plugin_order],
        )

    def _ensure_domain_plugins_finalized(self) -> None:
        if self._domain_plugins_finalized:
            return
        for plugin in self.builtin_domain_plugins():
            self.register_plugin(plugin)
        self.finalize_dag()

    def _bind_domain_plugin_runtime(self) -> None:
        """Bind engine-owned providers used by built-in plugin wrappers."""
        self._lighting_domain.bind_plugin_runtime(
            options_provider=lambda: dict(self._entry.options),
            room_configs_provider=self._room_configs,
            room_occupancy_mode_fn=self._room_occupancy_mode,
        )
        self._heating_domain.bind_plugin_runtime(
            heating_config_provider=lambda: dict(dict(self._entry.options).get(OPT_HEATING, {})),
            events_provider=lambda: self._events_domain,
            schedule_recheck=self._schedule_timed_recheck_deadline,
            external_outdoor_temp_provider=lambda: self._external_context.outdoor_temp,
        )
        self._security_domain.bind_plugin_runtime(
            security_config_provider=lambda: dict(dict(self._entry.options).get(OPT_SECURITY, {})),
            options_provider=lambda: dict(self._entry.options),
            camera_evidence_provider=self._security_camera_evidence_for_plugins,
            events_provider=lambda: self._events_domain,
            schedule_recheck=self._schedule_timed_recheck_deadline,
            room_configs_provider=self._room_configs,
            room_occupancy_mode_fn=self._room_occupancy_mode,
            notifications_config_provider=self._notifications_config,
        )

    def _security_camera_evidence_for_plugins(self) -> SecurityCameraEvidenceResult:
        if self._current_security_camera_evidence is None:
            return self._security_camera_evidence_provider.compute({})
        return self._current_security_camera_evidence

    def reset_learning_state(self) -> None:
        """Reset runtime-local learning state without re-emitting bootstrap events."""
        self._snapshot_buffer.clear()
        for behavior in self._behaviors:
            try:
                behavior.reset_learning_state()
            except Exception:
                _LOGGER.exception(
                    "Behavior %s raised in reset_learning_state", behavior.behavior_id
                )
                self._queue_behavior_error_event(
                    component="behavior",
                    object_id=behavior.behavior_id,
                    hook="reset_learning_state",
                    error="exception_raised",
                )
        for reaction in self._reactions:
            try:
                reaction.reset_learning_state()
            except Exception:
                _LOGGER.exception(
                    "Reaction %s raised in reset_learning_state", reaction.reaction_id
                )
                self._queue_behavior_error_event(
                    component="reaction",
                    object_id=reaction.reaction_id,
                    hook="reset_learning_state",
                    error="exception_raised",
                )
        self._sync_reactions_sensor()

    def mute_reaction(self, reaction_id: str) -> bool:
        """Mute a reaction by ID. Returns True if the reaction exists."""
        exists = any(r.reaction_id == reaction_id for r in self._reactions)
        if exists:
            self._muted_reactions.add(reaction_id)
            self._sync_reactions_sensor()
        return exists

    def unmute_reaction(self, reaction_id: str) -> bool:
        """Unmute a reaction by ID. Returns True if the reaction exists."""
        exists = any(r.reaction_id == reaction_id for r in self._reactions)
        if exists:
            self._muted_reactions.discard(reaction_id)
            self._sync_reactions_sensor()
        return exists

    def mute_reactions_by_type(self, reaction_type: str) -> list[str]:
        """Mute all configured reactions matching a reaction_type."""
        target = str(reaction_type or "").strip()
        if not target:
            return []
        matched = self._configured_reaction_ids_by_type(target)
        if not matched:
            return []
        self._muted_reactions.update(matched)
        self._sync_reactions_sensor()
        return matched

    def unmute_reactions_by_type(self, reaction_type: str) -> list[str]:
        """Unmute all configured reactions matching a reaction_type."""
        target = str(reaction_type or "").strip()
        if not target:
            return []
        matched = self._configured_reaction_ids_by_type(target)
        if not matched:
            return []
        for reaction_id in matched:
            self._muted_reactions.discard(reaction_id)
        self._sync_reactions_sensor()
        return matched

    def _configured_reaction_ids_by_type(self, reaction_type: str) -> list[str]:
        configured = dict(dict(self._entry.options).get(OPT_REACTIONS, {}).get("configured", {}))
        known_ids = {reaction.reaction_id for reaction in self._reactions}
        matched: list[str] = []
        for reaction_id, cfg in configured.items():
            if reaction_id not in known_ids or not isinstance(cfg, dict):
                continue
            value = self._reaction_type_from_config(cfg)
            if value == reaction_type:
                matched.append(str(reaction_id))
        return sorted(matched)

    def _rebuild_configured_reactions(self) -> None:
        """Instantiate reactions from accepted proposals stored in options."""
        # Remove previously configured reactions
        self._reactions = [
            r for r in self._reactions if r.reaction_id not in self._configured_reaction_ids
        ]
        self._configured_reaction_ids = set()

        configured: dict = dict(self._entry.options).get(OPT_REACTIONS, {}).get("configured", {})
        for proposal_id, cfg in configured.items():
            if not bool(dict(cfg or {}).get("enabled", True)):
                continue
            reaction_type = self._reaction_type_from_config(cfg)
            if reaction_type in _REMOVED_REACTION_TYPES:
                message = (
                    f"Configured reaction '{proposal_id}' uses removed reaction type "
                    f"'{reaction_type}'. Use 'room_smart_lighting_assist' instead."
                )
                _LOGGER.error(message)
                self._events_domain.queue_event(
                    HeimaEvent(
                        type="system.config_error",
                        key=f"system.config_error.removed_reaction_type.{proposal_id}",
                        severity="error",
                        title="Removed reaction type",
                        message=message,
                        context={
                            "proposal_id": proposal_id,
                            "reaction_type": reaction_type,
                            "replacement_reaction_type": "room_smart_lighting_assist",
                        },
                    )
                )
                continue
            builder = self._reaction_plugin_registry.builder_for(reaction_type)
            if builder is None:
                _LOGGER.debug(
                    "Skipping configured reaction with unknown type %r (proposal %s)",
                    reaction_type,
                    proposal_id,
                )
                continue
            normalized_cfg = dict(cfg)
            if reaction_type:
                normalized_cfg["reaction_type"] = reaction_type
            normalized_cfg.pop("reaction_class", None)
            reaction = builder(self, proposal_id, normalized_cfg)
            if reaction is not None:
                self._reactions.append(reaction)
                self._configured_reaction_ids.add(reaction.reaction_id)
            else:
                _LOGGER.warning(
                    "Malformed %s config for proposal %s",
                    reaction_type or "<unknown>",
                    proposal_id,
                )

    @staticmethod
    def _reaction_type_from_config(cfg: dict[str, Any]) -> str:
        return resolve_reaction_type(cfg)

    def _migrate_legacy_reaction_types(self) -> None:
        options = dict(getattr(self._entry, "options", {}) or {})
        normalized_options, changed = normalize_reaction_options_payload(options)
        if not changed:
            return
        setattr(self._entry, "options", normalized_options)

    def set_house_state_override(
        self,
        *,
        mode: str,
        enabled: bool,
        source: str,
    ) -> tuple[str, str | None, str | None]:
        return self._house_state_domain.set_override(mode=mode, enabled=enabled, source=source)

    def clear_manual_hold(self, *, domain: str, subject_type: str, subject_id: str) -> None:
        """Clear a runtime manual hold scope."""
        self._manual_hold_manager.release_scope(
            ManualHoldScope(
                str(domain).strip(),
                str(subject_type).strip(),
                str(subject_id).strip(),
            ),
            reason="service:clear_manual_hold",
        )

    def set_runtime_confirmation_request_handler(
        self,
        handler: RuntimeConfirmationRequestHandler | None,
    ) -> None:
        """Set the integration-owned sink for runtime confirmation requests."""
        self._runtime_confirmation_request_handler = handler

    def register_runtime_confirmation_descriptor(
        self,
        descriptor: RuntimeConfirmationDescriptor,
    ) -> None:
        """Register a reaction-family descriptor for resident runtime confirmation."""
        reaction_type = str(descriptor.reaction_type or "").strip()
        if not reaction_type:
            return
        self._runtime_confirmation_descriptors[reaction_type] = descriptor

    async def async_evaluate(self, reason: str) -> DecisionSnapshot:
        """Evaluate canonical state from configured bindings."""
        _LOGGER.debug("Heima evaluation requested: %s", reason)
        checkpoint_job_due = reason == f"scheduler:{_RUNTIME_CHECKPOINT_WRITE_JOB_ID}"
        self._compute_recovery_context()
        calendar_cfg = dict(self._entry.options.get(OPT_CALENDAR, {}))
        await self._calendar_domain.async_maybe_refresh(calendar_cfg)
        snapshot = self._compute_snapshot(reason=reason)
        await self._record_snapshot_if_changed(snapshot)
        self._snapshot = snapshot
        self._snapshot_buffer.push(snapshot)
        self._apply_snapshot_to_canonical_state(snapshot)
        self._dispatch_on_snapshot(snapshot)
        self._run_invariant_checks(snapshot)

        plan = self._build_apply_plan(snapshot)
        plan = self._dispatch_apply_filter(plan, snapshot)
        self._apply_plan = plan
        self._observability.record_apply_plan(
            reason=reason,
            plan=plan,
            engine_enabled=self._options.engine_enabled,
        )
        self._sync_reactions_sensor()
        await self._emit_lighting_hold_events()
        await self._emit_queued_events()

        if (
            self._last_engine_enabled_state is None
            or self._last_engine_enabled_state != self._options.engine_enabled
        ):
            if not self._options.engine_enabled:
                await self._emit_event_obj(
                    HeimaEvent(
                        type="system.engine_disabled",
                        key="system.engine_disabled",
                        severity="info",
                        title="Heima engine disabled",
                        message="Heima engine apply phases are disabled; canonical state continues updating.",
                        context={"reason": "engine_enabled_false"},
                    )
                )
                self._sync_event_sensors()
            self._last_engine_enabled_state = self._options.engine_enabled

        if self._options.engine_enabled:
            await self._execute_apply_plan(
                plan,
                include_lighting_domain_steps=self._should_apply_lighting_domain_steps(),
            )

        self._check_reaction_outcomes()
        await self._maybe_submit_degradation_proposals()
        await self._maybe_boost_reaction_confidence()
        await self._update_runtime_checkpoint_after_evaluation(
            reason=reason,
            checkpoint_job_due=checkpoint_job_due,
        )

        return snapshot

    async def _update_runtime_checkpoint_after_evaluation(
        self,
        *,
        reason: str,
        checkpoint_job_due: bool,
    ) -> None:
        """Write checkpoints only for stable runtime, never during recovery."""
        if self._recovery_active():
            self._timed_rechecks.pop(_RUNTIME_CHECKPOINT_WRITE_JOB_ID, None)
            self._pending_runtime_checkpoint_reason = None
            return
        if checkpoint_job_due:
            self._timed_rechecks.pop(_RUNTIME_CHECKPOINT_WRITE_JOB_ID, None)
            await self.async_write_runtime_checkpoint(reason="scheduled")
        else:
            self._schedule_runtime_checkpoint_write(reason=reason)

    def _compute_recovery_context(self) -> None:
        """Compute read-only recovery context before the DAG runs.

        Recovery context is computed before domain DAG execution so all domains
        observe the same startup/power recovery state in the current cycle.
        """
        now_monotonic = time.monotonic()
        now_utc = datetime.now(timezone.utc).isoformat()
        critical_entities = self._current_recovery_critical_entities()
        checkpoint_status = self._checkpoint_recovery_status()
        previous_context = self._recovery_manager.context
        context = self._recovery_manager.evaluate(
            RecoveryEvaluationInput(
                now_monotonic=now_monotonic,
                now_utc=now_utc,
                critical_entities=critical_entities,
                startup_requested=self._startup_recovery_pending,
                stable_snapshot_available=bool(self._snapshot.snapshot_id),
                checkpoint_status=checkpoint_status,
            )
        )
        self._startup_recovery_pending = False
        self._runtime_context = context.as_runtime_context()
        self._queue_checkpoint_invalid_event(checkpoint_status)
        self._queue_recovery_transition_events(previous_context, context)
        if context.stabilization_deadline_monotonic is not None:
            self._schedule_timed_recheck_deadline(
                job_id=_RECOVERY_STABILIZATION_JOB_ID,
                deadline=context.stabilization_deadline_monotonic,
                owner="recovery",
                label="Recovery stabilization",
            )
        else:
            self._timed_rechecks.pop(_RECOVERY_STABILIZATION_JOB_ID, None)
        if (
            context.state == "degraded_recovery"
            and context.degraded_started_at_monotonic is not None
        ):
            self._schedule_timed_recheck_deadline(
                job_id=_RECOVERY_DEGRADED_TIMEOUT_JOB_ID,
                deadline=(
                    context.degraded_started_at_monotonic
                    + self._recovery_manager.config.degraded_timeout_s
                ),
                owner="recovery",
                label="Recovery degraded timeout",
            )
        else:
            self._timed_rechecks.pop(_RECOVERY_DEGRADED_TIMEOUT_JOB_ID, None)

    def _queue_recovery_transition_events(
        self,
        previous: RecoveryContext,
        current: RecoveryContext,
    ) -> None:
        if current.state == previous.state and current.reason == previous.reason:
            return
        for event in self._recovery_transition_events(previous, current):
            if event.type == self._last_recovery_event_state:
                continue
            self._last_recovery_event_state = event.type
            self._events_domain.queue_event(event)
            self._record_recovery_observability_event(event)

    def _record_recovery_observability_event(self, event: HeimaEvent) -> None:
        """Mirror recovery lifecycle events into the admin observability buffer."""
        event_type = str(event.type or "")
        if not event_type.startswith("system.recovery_"):
            return
        self._observability.record_event(
            RuntimeActivityEvent(
                category="system",
                severity=event.severity,
                summary=event.title or event.message or event_type,
                reason_code=event_type.removeprefix("system.").replace(".", "_"),
                object_links=({"kind": "recovery", "id": event_type},),
            )
        )

    def _recovery_transition_events(
        self,
        previous: RecoveryContext,
        current: RecoveryContext,
    ) -> list[HeimaEvent]:
        context = {
            "from_state": previous.state,
            "to_state": current.state,
            "reason": current.reason,
            "unavailable_count": current.unavailable_count,
            "critical_entity_count": current.critical_entity_count,
            "unavailable_ratio": current.unavailable_ratio,
            "checkpoint": current.checkpoint_status.as_dict(),
        }
        events: list[HeimaEvent] = []
        if current.state == "startup_recovery":
            events.append(
                HeimaEvent(
                    type="system.recovery_startup_started",
                    key="system.recovery_startup_started",
                    severity="info",
                    title="Recovery startup started",
                    message="Heima entered startup recovery.",
                    context=context,
                )
            )
        elif current.state == "power_recovery":
            events.append(
                HeimaEvent(
                    type="system.recovery_power_outage_suspected",
                    key="system.recovery_power_outage_suspected",
                    severity="warning",
                    title="Power recovery suspected",
                    message="Heima detected unavailable critical entities during runtime.",
                    context=context,
                )
            )
        elif current.state == "recovery_settling":
            if previous.state in {"power_recovery", "degraded_recovery"}:
                events.append(
                    HeimaEvent(
                        type="system.recovery_power_restored",
                        key="system.recovery_power_restored",
                        severity="info",
                        title="Recovery power restored",
                        message="Critical entities are available again after suspected outage.",
                        context=context,
                    )
                )
            events.append(
                HeimaEvent(
                    type="system.recovery_stabilization_started",
                    key="system.recovery_stabilization_started",
                    severity="info",
                    title="Recovery stabilization started",
                    message="Heima entered recovery stabilization.",
                    context=context,
                )
            )
        elif current.state == "degraded_recovery":
            events.append(
                HeimaEvent(
                    type="system.recovery_degraded",
                    key="system.recovery_degraded",
                    severity="warning",
                    title="Recovery degraded",
                    message=(
                        "Heima recovery could not complete because critical inputs remain unstable."
                    ),
                    context=context,
                )
            )
        elif current.state == "normal" and previous.state != "normal":
            events.append(
                HeimaEvent(
                    type="system.recovery_completed",
                    key="system.recovery_completed",
                    severity="info",
                    title="Recovery completed",
                    message="Heima recovery completed and normal runtime resumed.",
                    context=context,
                )
            )
        return events

    def _queue_checkpoint_invalid_event(self, checkpoint_status: CheckpointRecoveryStatus) -> None:
        if checkpoint_status.usable or checkpoint_status.reason in {"missing", ""}:
            self._last_checkpoint_invalid_event_key = None
            return
        event_key = (
            f"{checkpoint_status.checkpoint_id or 'unknown'}:{checkpoint_status.reason}:"
            f"{checkpoint_status.stale}"
        )
        if event_key == self._last_checkpoint_invalid_event_key:
            return
        self._last_checkpoint_invalid_event_key = event_key
        self._events_domain.queue_event(
            HeimaEvent(
                type="system.recovery_checkpoint_invalid",
                key="system.recovery_checkpoint_invalid",
                severity="warning",
                title="Recovery checkpoint invalid",
                message="Stored runtime checkpoint cannot be used for recovery.",
                context={"checkpoint": checkpoint_status.as_dict()},
            )
        )

    def _recovery_state(self) -> str:
        runtime_context = getattr(self, "_runtime_context", {})
        state = str(runtime_context.get("runtime.recovery.state") or "").strip()
        return "" if state in {"", "normal"} else state

    def _recovery_active(self) -> bool:
        runtime_context = getattr(self, "_runtime_context", {})
        return bool(runtime_context.get("runtime.recovery.active")) or bool(self._recovery_state())

    def _current_recovery_critical_entities(self) -> tuple[CriticalEntityState, ...]:
        states = getattr(self._hass, "states", None)
        state_getter = getattr(states, "get", None)
        if not callable(state_getter):
            return ()
        entities: list[CriticalEntityState] = []
        tracked_only = self._recovery_tracked_only_entity_ids()
        for entity_id in sorted(self._recovery_critical_entity_ids()):
            recovery_role: RecoveryEntityRole = (
                "tracked_only" if entity_id in tracked_only else "gating"
            )
            state_obj = state_getter(entity_id)
            if state_obj is None:
                entities.append(
                    CriticalEntityState(
                        entity_id=entity_id,
                        domain=entity_id.split(".", 1)[0],
                        state="unavailable",
                        recovery_role=recovery_role,
                    )
                )
                continue
            attributes = getattr(state_obj, "attributes", None)
            device_class = ""
            if isinstance(attributes, dict):
                device_class = str(attributes.get("device_class") or "")
            entities.append(
                CriticalEntityState(
                    entity_id=entity_id,
                    domain=entity_id.split(".", 1)[0],
                    state=str(getattr(state_obj, "state", "") or ""),
                    device_class=device_class,
                    recovery_role=recovery_role,
                )
            )
        return tuple(entities)

    def _ha_started_at(self) -> str | None:
        """Best-effort Home Assistant start timestamp for checkpoint diagnostics."""
        for attr in ("started_at", "start_time"):
            value = getattr(self._hass, attr, None)
            timestamp = _isoformat_or_none(value)
            if timestamp:
                return timestamp
        data = getattr(self._hass, "data", None)
        if isinstance(data, dict):
            for key in ("homeassistant_started_at", "homeassistant_start_time", "ha_started_at"):
                timestamp = _isoformat_or_none(data.get(key))
                if timestamp:
                    return timestamp
        return None

    def _recovery_critical_entity_ids(self) -> set[str]:
        """Return entities whose availability affects recovery classification."""
        critical = set(self.tracked_entity_ids())
        options = dict(self._entry.options)

        heating = options.get(OPT_HEATING, {})
        if isinstance(heating, dict):
            _add_entity_id(critical, heating.get("climate_entity"))

        security = options.get(OPT_SECURITY, {})
        if isinstance(security, dict):
            for source in _camera_evidence_source_items(security):
                _add_entity_id(critical, source.get("privacy_entity"))
                _add_entity_id(critical, source.get("manual_hold_entity"))

        for opening in options.get(OPT_ROOM_OPENINGS, []) or []:
            if isinstance(opening, dict):
                _add_entity_id(critical, opening.get("entity_id"))

        for actuator in options.get(OPT_ROOM_ACTUATORS, []) or []:
            if isinstance(actuator, dict):
                _add_entity_id(critical, actuator.get("entity_id"))

        for room_map in options.get(OPT_LIGHTING_ROOMS, []) or []:
            if not isinstance(room_map, dict):
                continue
            for entity_id in _entity_ids_from_value(room_map):
                _add_entity_id(critical, entity_id)
            room_id = str(room_map.get("room_id") or "").strip()
            if room_id:
                for entity_id in self._lighting_domain.expected_room_light_entities(room_id):
                    _add_entity_id(critical, entity_id)

        for zone in options.get(OPT_LIGHTING_ZONES, []) or []:
            if not isinstance(zone, dict):
                continue
            for entity_id in _entity_ids_from_value(zone):
                _add_entity_id(critical, entity_id)

        reactions = (options.get(OPT_REACTIONS, {}) or {}).get("configured") or {}
        if isinstance(reactions, dict):
            for reaction in reactions.values():
                if not isinstance(reaction, dict):
                    continue
                for step in reaction.get("steps", []) or []:
                    if not isinstance(step, dict):
                        continue
                    _add_entity_id(critical, step.get("target"))
                    for entity_id in _entity_ids_from_value(step.get("params", {})):
                        _add_entity_id(critical, entity_id)

        return critical

    def _recovery_tracked_only_entity_ids(self) -> set[str]:
        """Return critical entities that should not gate global recovery stabilization."""
        options = dict(self._entry.options)
        tracked_only: set[str] = set()

        heating = options.get(OPT_HEATING, {})
        if isinstance(heating, dict):
            for key in (
                "climate_entity",
                "outdoor_temperature_entity",
                "vacation_hours_from_start_entity",
                "vacation_hours_to_end_entity",
                "vacation_total_hours_entity",
                "vacation_is_long_entity",
            ):
                _add_entity_id(tracked_only, heating.get(key))

        security = options.get(OPT_SECURITY, {})
        if isinstance(security, dict):
            for source in _camera_evidence_source_items(security):
                _add_entity_id(tracked_only, source.get("privacy_entity"))
                _add_entity_id(tracked_only, source.get("manual_hold_entity"))

        for opening in options.get(OPT_ROOM_OPENINGS, []) or []:
            if isinstance(opening, dict):
                _add_entity_id(tracked_only, opening.get("entity_id"))

        for actuator in options.get(OPT_ROOM_ACTUATORS, []) or []:
            if isinstance(actuator, dict):
                _add_entity_id(tracked_only, actuator.get("entity_id"))

        for room_map in options.get(OPT_LIGHTING_ROOMS, []) or []:
            if not isinstance(room_map, dict):
                continue
            for entity_id in _entity_ids_from_value(room_map):
                _add_entity_id(tracked_only, entity_id)
            room_id = str(room_map.get("room_id") or "").strip()
            if room_id:
                for entity_id in self._lighting_domain.expected_room_light_entities(room_id):
                    _add_entity_id(tracked_only, entity_id)

        for zone in options.get(OPT_LIGHTING_ZONES, []) or []:
            if not isinstance(zone, dict):
                continue
            for entity_id in _entity_ids_from_value(zone):
                _add_entity_id(tracked_only, entity_id)

        reactions = (options.get(OPT_REACTIONS, {}) or {}).get("configured") or {}
        if isinstance(reactions, dict):
            for reaction in reactions.values():
                if not isinstance(reaction, dict):
                    continue
                for step in reaction.get("steps", []) or []:
                    if not isinstance(step, dict):
                        continue
                    _add_entity_id(tracked_only, step.get("target"))
                    for entity_id in _entity_ids_from_value(step.get("params", {})):
                        _add_entity_id(tracked_only, entity_id)

        return tracked_only

    def _checkpoint_recovery_status(self) -> CheckpointRecoveryStatus:
        store = self._runtime_checkpoint_store
        if store is None:
            return CheckpointRecoveryStatus(reason="store_not_configured")
        checkpoint = store.checkpoint_for_entry(str(getattr(self._entry, "entry_id", "")))
        if checkpoint is None:
            return CheckpointRecoveryStatus(reason="missing")
        age_s = self._checkpoint_age_s(checkpoint)
        if age_s is None:
            return CheckpointRecoveryStatus(
                available=True,
                checkpoint_id=checkpoint.checkpoint_id,
                reason="invalid_created_at",
            )
        stale = age_s > self._recovery_manager.config.checkpoint_freshness_s
        return CheckpointRecoveryStatus(
            available=True,
            usable=not stale,
            stale=stale,
            checkpoint_id=checkpoint.checkpoint_id,
            age_s=age_s,
            reason="stale" if stale else "loaded",
            ha_started_at=checkpoint.ha_started_at,
            heima_started_at=checkpoint.heima_started_at,
            ha_restarted_since_checkpoint=self._ha_restarted_since_checkpoint(checkpoint),
            differences=self._checkpoint_differences(checkpoint),
        )

    def _ha_restarted_since_checkpoint(self, checkpoint: RuntimeCheckpoint) -> bool | None:
        current_started = self._ha_started_at()
        checkpoint_started = str(checkpoint.ha_started_at or "").strip()
        if not current_started or not checkpoint_started:
            return None
        return current_started != checkpoint_started

    def _checkpoint_age_s(self, checkpoint: RuntimeCheckpoint) -> float | None:
        try:
            created_at = datetime.fromisoformat(checkpoint.created_at)
        except ValueError:
            return None
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        return max(0.0, (datetime.now(timezone.utc) - created_at).total_seconds())

    def _checkpoint_differences(
        self,
        checkpoint: RuntimeCheckpoint,
    ) -> tuple[CheckpointDifference, ...]:
        states = getattr(self._hass, "states", None)
        state_getter = getattr(states, "get", None)
        if not callable(state_getter):
            return ()
        differences: list[CheckpointDifference] = []
        for checkpoint_entity in checkpoint.critical_entities:
            current = state_getter(checkpoint_entity.entity_id)
            current_state = (
                str(getattr(current, "state", "") or "") if current is not None else "unavailable"
            )
            if current_state == checkpoint_entity.state:
                continue
            kind: CheckpointDifferenceKind
            if checkpoint_entity.domain in _CHECKPOINT_POWER_RESTORE_DOMAINS:
                kind = "power_restore_candidate"
            else:
                kind = "unknown_during_downtime"
            differences.append(
                CheckpointDifference(
                    entity_id=checkpoint_entity.entity_id,
                    domain=checkpoint_entity.domain,
                    checkpoint_state=checkpoint_entity.state,
                    current_state=current_state,
                    kind=kind,
                )
            )
        return tuple(differences)

    def _recovery_guard_house_state(
        self,
        *,
        house_state: str,
        house_reason: str,
        previous_house_state: str,
        anyone_home: bool,
        occupied_rooms: list[str],
        allow_away_from_reliable_presence: bool = False,
    ) -> tuple[str, str]:
        if not self._recovery_active() or house_state != "away" or anyone_home or occupied_rooms:
            return house_state, house_reason
        if allow_away_from_reliable_presence:
            return house_state, house_reason
        fallback = self._recovery_house_state_fallback(previous_house_state)
        if fallback == "away":
            return house_state, house_reason
        return fallback, f"recovery_guard:no_away_from_sensor_silence:{house_reason}"

    def _allow_recovery_away_from_people_absence(
        self,
        *,
        options: dict[str, Any],
        people_result: PeopleResult,
    ) -> bool:
        """Allow away during recovery when configured presence sources explicitly agree."""
        if people_result.anyone_home or people_result.anon_home:
            return False

        counted_people = [
            person
            for person in list(options.get(OPT_PEOPLE_NAMED, []) or [])
            if isinstance(person, dict)
            and self._people_domain._presence_rule_counts_toward_aggregates(person)
        ]
        if not counted_people:
            return False

        group_trace = self._people_domain.group_presence_trace
        for person in counted_people:
            slug = str(person.get("slug") or "").strip()
            method = str(person.get("presence_method") or "ha_person").strip()
            if not slug or method != "quorum":
                return False
            if not self._presence_trace_is_reliable_absent(group_trace.get(f"person:{slug}")):
                return False

        anon_cfg = options.get(OPT_PEOPLE_ANON, {})
        if isinstance(anon_cfg, dict) and bool(anon_cfg.get("enabled")):
            if not self._presence_trace_is_reliable_absent(group_trace.get("anonymous")):
                return False

        return True

    @staticmethod
    def _presence_trace_is_reliable_absent(trace: Any) -> bool:
        if not isinstance(trace, dict):
            return False
        if bool(trace.get("used_plugin_fallback")):
            return False
        fused = trace.get("fused_observation")
        if not isinstance(fused, dict):
            return False
        if str(fused.get("state") or "").strip() != "off":
            return False
        if bool(fused.get("stale")) or not bool(fused.get("available", True)):
            return False
        observations = trace.get("source_observations")
        if not isinstance(observations, list) or not observations:
            return False
        for observation in observations:
            if not isinstance(observation, dict):
                return False
            if str(observation.get("state") or "").strip() != "off":
                return False
            if bool(observation.get("stale")) or not bool(observation.get("available", True)):
                return False
        return True

    def _recovery_house_state_fallback(self, previous_house_state: str) -> str:
        previous = str(previous_house_state or "").strip()
        if previous and previous not in {"unknown", "away"}:
            return previous
        checkpoint_state = self._checkpoint_house_state()
        if checkpoint_state and checkpoint_state not in {"unknown", "away"}:
            return checkpoint_state
        return "unknown"

    def _checkpoint_house_state(self) -> str:
        store = self._runtime_checkpoint_store
        checkpoint = (
            store.checkpoint_for_entry(str(getattr(self._entry, "entry_id", "")))
            if store is not None
            else None
        )
        runtime = checkpoint.runtime if checkpoint is not None else {}
        snapshot = runtime.get("snapshot") if isinstance(runtime, dict) else None
        checkpoint_state = (
            str(snapshot.get("house_state") or "").strip() if isinstance(snapshot, dict) else ""
        )
        return checkpoint_state

    def _recovery_house_state_diagnostics(
        self,
        *,
        raw_house_state: str,
        effective_house_state: str,
        previous_house_state: str,
        guard_applied: bool,
    ) -> dict[str, Any]:
        return {
            "active": self._recovery_active(),
            "state": self._recovery_state(),
            "stable": not self._recovery_active(),
            "raw_state": raw_house_state,
            "effective_state": effective_house_state,
            "previous_state": previous_house_state,
            "checkpoint_state": self._checkpoint_house_state(),
            "guard_applied": guard_applied,
        }

    def _queue_security_state_unavailable_recovery_event(
        self,
        *,
        options: dict[str, Any],
        security_state: str,
        security_reason: str,
    ) -> None:
        active = self._security_state_unavailable_during_recovery(
            options=options,
            security_state=security_state,
        )
        if not active:
            self._security_unavailable_recovery_event_active = False
            return
        if self._security_unavailable_recovery_event_active:
            return
        self._security_unavailable_recovery_event_active = True
        security_cfg = dict(options.get(OPT_SECURITY, {}) or {})
        self._events_domain.queue_event(
            HeimaEvent(
                type="security.mismatch",
                key="security.mismatch.security_state_unavailable",
                severity="warning",
                title="Security mismatch",
                message="Security mismatch detected (security_state_unavailable).",
                context={
                    "subtype": "security_state_unavailable",
                    "security_state": security_state,
                    "security_reason": security_reason,
                    "security_entity": str(security_cfg.get("security_state_entity") or ""),
                    "recovery_state": self._recovery_state(),
                },
            )
        )

    def _security_state_unavailable_during_recovery(
        self,
        *,
        options: dict[str, Any],
        security_state: str,
    ) -> bool:
        if not self._recovery_active():
            return False
        security_cfg = dict(options.get(OPT_SECURITY, {}) or {})
        if not security_cfg.get("enabled"):
            return False
        entity_id = str(security_cfg.get("security_state_entity") or "").strip()
        if not entity_id:
            return False
        state_obj = self._hass.states.get(entity_id)
        raw_state = str(getattr(state_obj, "state", "") or "").strip()
        return (
            state_obj is None
            or raw_state in {"unknown", "unavailable", ""}
            or security_state
            in {
                "unknown",
                "unavailable",
                "",
            }
        )

    async def async_emit_external_event(
        self,
        *,
        event_type: str,
        key: str,
        severity: EventSeverity,
        title: str,
        message: str,
        context: dict[str, Any] | None = None,
    ) -> bool:
        """Emit an external/runtime event through the unified event pipeline."""
        emitted = await self._emit_event_obj(
            HeimaEvent(
                type=event_type,
                key=key,
                severity=severity,
                title=title,
                message=message,
                context=dict(context or {}),
            )
        )
        self._sync_event_sensors()
        return emitted

    def tracked_entity_ids(self) -> set[str]:
        """Entities that should trigger recomputation on state change."""
        options = dict(self._entry.options)
        tracked: set[str] = set(self._configured_house_signal_entities().values())

        for person in options.get(OPT_PEOPLE_NAMED, []):
            entity = person.get("person_entity")
            if entity:
                tracked.add(str(entity))
            for source in person.get("sources", []):
                tracked.add(str(source))

        debug_aliases_cfg = options.get(OPT_PEOPLE_DEBUG_ALIASES, {})
        if isinstance(debug_aliases_cfg, dict) and debug_aliases_cfg.get("enabled"):
            aliases = debug_aliases_cfg.get("aliases", {})
            if isinstance(aliases, dict):
                for raw in aliases.values():
                    if not isinstance(raw, dict):
                        continue
                    entity = raw.get("person_entity")
                    if entity:
                        tracked.add(str(entity))

        anon = options.get(OPT_PEOPLE_ANON, {})
        for source in anon.get("sources", []):
            tracked.add(str(source))

        for room in options.get(OPT_ROOMS, []):
            for source in room_all_source_entity_ids(room):
                tracked.add(str(source))

        security = options.get(OPT_SECURITY, {})
        security_entity = security.get("security_state_entity")
        if security_entity:
            tracked.add(str(security_entity))
        for source in _camera_evidence_source_items(security):
            for key in ("motion_entity", "person_entity", "vehicle_entity", "contact_entity"):
                value = source.get(key)
                if value:
                    tracked.add(str(value))

        heating = options.get(OPT_HEATING, {})
        for key in (
            "climate_entity",
            "outdoor_temperature_entity",
            "vacation_hours_from_start_entity",
            "vacation_hours_to_end_entity",
            "vacation_total_hours_entity",
            "vacation_is_long_entity",
        ):
            value = heating.get(key)
            if value:
                tracked.add(str(value))

        return tracked

    def _configured_house_signal_entities(self) -> dict[str, str]:
        raw = self._entry.options.get(OPT_HOUSE_SIGNALS, {})
        if not isinstance(raw, dict):
            return {}
        configured: dict[str, str] = {}
        for signal_name in (
            "vacation_mode",
            "guest_mode",
            "sleep_window",
            "relax_mode",
            "work_window",
        ):
            value = raw.get(signal_name)
            if value in (None, ""):
                continue
            entity_id = str(value).strip()
            if entity_id:
                configured[signal_name] = entity_id
        return configured

    def _build_default_state(self) -> None:
        registry = build_registry(self._entry)
        self._state.binary_sensors = {desc.key: False for desc in registry.binary_sensors}
        self._state.sensors = {desc.key: None for desc in registry.sensors}
        self._state.sensor_attributes = {}
        self._state.selects = {
            desc.key: self._state.selects.get(desc.key, desc.options[0])
            for desc in registry.selects
        }

        if "heima_people_count" in self._state.sensors:
            self._state.sensors["heima_people_count"] = 0
        if "heima_people_home_list" in self._state.sensors:
            self._state.sensors["heima_people_home_list"] = ""
        if "heima_house_state" in self._state.sensors:
            self._state.sensors["heima_house_state"] = "unknown"
        if "heima_house_state_reason" in self._state.sensors:
            self._state.sensors["heima_house_state_reason"] = ""
        if "heima_last_event" in self._state.sensors:
            self._state.sensors["heima_last_event"] = ""
        if "heima_event_stats" in self._state.sensors:
            self._state.sensors["heima_event_stats"] = "{}"
        if "heima_reactions_active" in self._state.sensors:
            self._state.sensors["heima_reactions_active"] = 0
            self._state.set_sensor_attributes(
                "heima_reactions_active",
                {"reactions": {}, "total": 0, "muted_total": 0},
            )
        if "heima_reaction_proposals" in self._state.sensors:
            self._state.sensors["heima_reaction_proposals"] = 0
        if "heima_heating_state" in self._state.sensors:
            self._state.sensors["heima_heating_state"] = "idle"
        if "heima_heating_reason" in self._state.sensors:
            self._state.sensors["heima_heating_reason"] = "not_configured"
        if "heima_heating_phase" in self._state.sensors:
            self._state.sensors["heima_heating_phase"] = "normal"
        if "heima_heating_branch" in self._state.sensors:
            self._state.sensors["heima_heating_branch"] = "disabled"
        if "heima_heating_target_temp" in self._state.sensors:
            self._state.sensors["heima_heating_target_temp"] = None
        if "heima_heating_current_setpoint" in self._state.sensors:
            self._state.sensors["heima_heating_current_setpoint"] = None
        if "heima_heating_last_applied_target" in self._state.sensors:
            self._state.sensors["heima_heating_last_applied_target"] = None

    def _compute_snapshot(self, reason: str) -> DecisionSnapshot:
        options = dict(self._entry.options)
        now = datetime.now(timezone.utc).isoformat()
        self._timed_rechecks = {}

        self._external_context = self._ext_ctx_normalizer.compute()
        if self._context_builder is not None:
            self._context_builder.update_ext_ctx(self._external_context)

        security_cfg = dict(options.get(OPT_SECURITY, {}))
        security_camera_evidence = self._security_camera_evidence_provider.compute(security_cfg)
        self._current_security_camera_evidence = security_camera_evidence

        self._people_domain._normalizer = self._normalizer  # keep in sync if tests swap normalizer
        people_result = self._people_domain.compute(
            options,
            self._state,
            self._events_domain,
            camera_evidence=security_camera_evidence,
        )
        anyone_home = people_result.anyone_home
        people_count = people_result.people_count
        people_home_list = people_result.people_home_list

        self._occupancy_domain._normalizer = self._normalizer  # keep in sync
        occ_result = self._occupancy_domain.compute(
            options=options,
            events=self._events_domain,
            mismatch_cfg=self._occupancy_mismatch_config(),
            schedule_recheck=self._schedule_timed_recheck_deadline,
            state=self._state,
            now=now,
        )
        occupied_rooms = occ_result.occupied_rooms

        calendar_cfg = dict(options.get(OPT_CALENDAR, {}))
        calendar_result = self._calendar_domain.compute(calendar_cfg)
        self._state.calendar_result = calendar_result
        self._compute_room_topology(options=options)
        self._compute_room_actuators(options=options)
        room_device_context = self._compute_room_device_context(
            options=options,
            lights_on=dict(self._snapshot.lights_on or {}),
        )

        now_utc = datetime.now(timezone.utc)
        signal_buckets = self._collect_signals(
            anyone_home=anyone_home,
            named_present=tuple(sorted(people_result.people_home_list)),
            occupied_rooms=occupied_rooms,
            now_utc=now_utc,
        )
        occupancy_signals = [
            signal
            for signal in signal_buckets.get(OccupancySignal, [])
            if isinstance(signal, OccupancySignal)
        ]
        if occupancy_signals:
            occ_result = self._occupancy_domain.compute(
                options=options,
                events=self._events_domain,
                mismatch_cfg=self._occupancy_mismatch_config(),
                schedule_recheck=self._schedule_timed_recheck_deadline,
                state=self._state,
                now=now,
                signals=occupancy_signals,
            )
            occupied_rooms = occ_result.occupied_rooms
        activity_signals = [
            signal
            for signal in signal_buckets.get(ActivitySignal, [])
            if isinstance(signal, ActivitySignal)
        ]
        house_state_signals = self._house_state_domain_signals(signal_buckets)
        activity_result = self._activity_domain.evaluate(
            self._activity_observations(),
            self._state,
            activity_signals=activity_signals,
        )

        self._house_state_domain._normalizer = self._normalizer  # keep in sync
        house_signal_entities = self._configured_house_signal_entities()
        hs_result = self._house_state_domain.compute(
            options=options,
            house_signal_entities=house_signal_entities,
            anyone_home=anyone_home,
            events=self._events_domain,
            state=self._state,
            calendar_result=calendar_result,
            schedule_recheck=self._schedule_timed_recheck_deadline,
            signals=house_state_signals,
            occupied_rooms=occupied_rooms,
            room_device_context=room_device_context,
        )
        house_state = hs_result.house_state
        house_reason = hs_result.house_reason

        domain_results = (
            DomainResultBag.empty()
            .with_result("people", people_result)
            .with_result("occupancy", occ_result)
            .with_result("activity", activity_result)
            .with_result("calendar", calendar_result)
            .with_result("house_state", hs_result)
        )
        domain_results = self._compute_domain_plugins(domain_results, signal_buckets=signal_buckets)
        self._last_domain_results = domain_results

        lighting_result = domain_results.require("lighting")
        heating_result = domain_results.require("heating")
        security_result = domain_results.require("security")
        if not isinstance(lighting_result, LightingDomainResult):
            raise RuntimeError("Lighting plugin returned an invalid result")
        if not isinstance(heating_result, HeatingDomainResult):
            raise RuntimeError("Heating plugin returned an invalid result")
        if not isinstance(security_result, SecurityDomainResult):
            raise RuntimeError("Security plugin returned an invalid result")

        lighting_intents = lighting_result.lighting_intents
        lights_on = lighting_result.lights_on
        room_device_context = self._compute_room_device_context(
            options=options,
            lights_on=dict(lights_on),
        )
        security_state = security_result.security_state
        security_reason = security_result.security_reason
        self._queue_security_state_unavailable_recovery_event(
            options=options,
            security_state=security_state,
            security_reason=security_reason,
        )

        self._state.set_binary("heima_anyone_home", anyone_home)
        self._state.set_sensor("heima_people_count", people_count)
        self._state.set_sensor("heima_people_home_list", ",".join(people_home_list))
        self._state.set_sensor("lighting.lights_on", dict(lights_on))
        prev_house_state = self._state.get_sensor("heima_house_state")
        raw_house_state = house_state
        house_state, house_reason = self._recovery_guard_house_state(
            house_state=house_state,
            house_reason=house_reason,
            previous_house_state=str(prev_house_state or ""),
            anyone_home=anyone_home,
            occupied_rooms=occupied_rooms,
            allow_away_from_reliable_presence=self._allow_recovery_away_from_people_absence(
                options=options,
                people_result=people_result,
            ),
        )
        recovery_house_state = self._recovery_house_state_diagnostics(
            raw_house_state=raw_house_state,
            effective_house_state=house_state,
            previous_house_state=str(prev_house_state or ""),
            guard_applied=house_state != raw_house_state,
        )
        house_state_diag = self._house_state_domain.diagnostics()
        resolution_trace = dict(house_state_diag.get("resolution_trace", {}))
        candidate_summary = dict(house_state_diag.get("candidate_summary", {}))
        pending_candidate = str(resolution_trace.get("decision", {}).get("source_candidate") or "")
        pending_remaining = resolution_trace.get("decision", {}).get("pending_remaining_s")
        active_candidates = list(resolution_trace.get("active_candidates", []) or [])
        self._state.set_sensor("heima_house_state", house_state)
        self._state.set_sensor("heima_house_state_reason", house_reason)
        self._state.set_sensor(
            "heima_house_state_path", resolution_trace.get("resolution_path") or ""
        )
        self._state.set_sensor("heima_house_state_active_candidates", ",".join(active_candidates))
        self._state.set_sensor(
            "heima_house_state_pending_candidate",
            pending_candidate
            if resolution_trace.get("decision", {}).get("action") == "pending"
            else "",
        )
        self._state.set_sensor(
            "heima_house_state_pending_remaining_s",
            round(float(pending_remaining), 3)
            if resolution_trace.get("decision", {}).get("action") == "pending"
            and pending_remaining is not None
            else None,
        )
        self._state.set_sensor_attributes(
            "heima_house_state",
            {
                "resolution_trace": resolution_trace,
                "candidate_summary": candidate_summary,
                "recovery": recovery_house_state,
            },
        )
        self._state.set_sensor_attributes(
            "heima_house_state_reason",
            {
                "resolution_trace": resolution_trace,
                "candidate_summary": candidate_summary,
                "recovery": recovery_house_state,
            },
        )
        self._queue_house_state_changed_event(
            previous=str(prev_house_state) if prev_house_state not in (None, "") else None,
            current=house_state,
            reason=house_reason,
        )

        if security_reason == "disabled" and "heima_security_reason" in self._state.sensors:
            self._state.set_sensor("heima_security_reason", security_reason)

        self._occupancy_domain.queue_occupancy_consistency_events(
            anyone_home=anyone_home,
            occupied_rooms=occupied_rooms,
            options=options,
            mismatch_cfg=self._occupancy_mismatch_config(),
            schedule_recheck=self._schedule_timed_recheck_deadline,
            events=self._events_domain,
        )

        self._check_and_queue_config_issues(options)

        return DecisionSnapshot(
            snapshot_id=str(uuid4()),
            ts=now,
            house_state=house_state,
            anyone_home=anyone_home,
            people_count=people_count,
            occupied_rooms=occupied_rooms,
            lighting_intents=lighting_intents,
            security_state=security_state,
            lights_on=dict(lights_on),
            context_signals=self._current_context_signals(options),
            notes=f"reason={reason}",
            heating_setpoint=heating_result.current_setpoint,
            heating_source=heating_result.observed_source,
            heating_provenance=heating_result.observed_provenance,
        )

    def _compute_domain_plugins(
        self,
        domain_results: DomainResultBag,
        signal_buckets: dict[type, list[InferenceSignal]] | None = None,
    ) -> DomainResultBag:
        self._ensure_domain_plugins_finalized()
        results = domain_results
        buckets = signal_buckets or {}
        for plugin in self._domain_plugin_order:
            signal_type = _PLUGIN_SIGNAL_TYPE.get(plugin.domain_id)
            plugin_signals = buckets.get(signal_type) if signal_type is not None else None
            plugin_result = plugin.compute(self._state, results, signals=plugin_signals)
            results = results.with_result(plugin.domain_id, plugin_result)
        return results

    def _activity_observations(self) -> list[NormalizedObservation]:
        observations: list[NormalizedObservation] = []
        for entity_id in self._activity_domain.detector_entity_ids():
            state = self._hass.states.get(entity_id)
            if state is None:
                observations.append(
                    NormalizedObservation(
                        kind=_entity_domain(entity_id),
                        state="unknown",
                        confidence=0,
                        raw_state=None,
                        source_entity_id=entity_id,
                        available=False,
                        reason="entity_missing",
                    )
                )
                continue
            raw_state = str(getattr(state, "state", "") or "")
            observations.append(
                NormalizedObservation(
                    kind=_entity_domain(entity_id),
                    state=raw_state,
                    confidence=100,
                    raw_state=raw_state,
                    source_entity_id=entity_id,
                    available=raw_state not in {"unknown", "unavailable"},
                    reason="activity_binding",
                )
            )
        return observations

    def _compute_room_topology(self, *, options: dict[str, Any]) -> None:
        cache = self._room_topology_cache
        if cache is None:
            self._state.set_sensor("rooms.topology", {})
            return
        graph = cache.get_graph(options)
        self._state.set_sensor("rooms.topology", graph.as_dict())

    def _compute_room_actuators(self, *, options: dict[str, Any]) -> None:
        cache = self._actuator_cache
        if cache is None:
            self._state.set_sensor("rooms.actuators", [])
            return
        actuators = cache.get_actuators(options)
        self._state.set_sensor("rooms.actuators", [actuator.as_dict() for actuator in actuators])

    def _compute_room_device_context(
        self,
        *,
        options: dict[str, Any],
        lights_on: dict[str, bool],
    ) -> dict[str, RoomDeviceContext]:
        builder = self._room_context_builder
        if builder is None:
            self._current_room_device_context = {}
            self._state.set_sensor("rooms.device_context", {})
            return {}
        context = builder.compute(options=options, lights_on=lights_on)
        self._current_room_device_context = dict(context)
        self._state.set_sensor("rooms.device_context", serialize_room_device_context(context))
        return context

    def _collect_signals(
        self,
        *,
        anyone_home: bool,
        named_present: tuple[str, ...],
        occupied_rooms: list[str],
        now_utc: datetime,
    ) -> dict[type, list[InferenceSignal]]:
        """Call each learning module synchronously and route the resulting signals."""
        if not self._learning_modules:
            self._last_signal_buckets = {}
            return {}
        now_local = dt_util.as_local(now_utc)
        context = InferenceContext(
            now_local=now_local,
            weekday=now_local.weekday(),
            minute_of_day=now_local.hour * 60 + now_local.minute,
            anyone_home=anyone_home,
            named_present=named_present,
            room_occupancy={room: True for room in occupied_rooms},
            previous_house_state=str(self._snapshot.house_state or "unknown"),
            previous_heating_setpoint=self._snapshot.heating_setpoint,
            previous_lighting_scenes=dict(self._snapshot.lighting_intents or {}),
            lights_on=dict(self._snapshot.lights_on or {}),
            previous_activity_names=_tuple_of_strings(
                self._state.get_sensor("activity.active_names")
            ),
            room_device_context=dict(self._current_room_device_context),
        )
        paired: list[tuple[InferenceSignal, datetime]] = []
        for module in self._learning_modules:
            for signal in module.infer(context):
                paired.append((signal, now_utc))
        self._last_signal_buckets = self._signal_router.route(paired, now_utc)
        return self._last_signal_buckets

    def _house_state_domain_signals(
        self,
        signal_buckets: dict[type, list[InferenceSignal]],
    ) -> list[HouseStateSignal]:
        """Return HouseStateSignal instances allowed to affect HouseStateDomain."""
        return [
            signal
            for signal in signal_buckets.get(HouseStateSignal, [])
            if isinstance(signal, HouseStateSignal)
            and signal.source_id in _HOUSE_STATE_DOMAIN_SIGNAL_SOURCE_IDS
        ]

    async def _record_snapshot_if_changed(self, snapshot: DecisionSnapshot) -> None:
        """Persist a HouseSnapshot for inference learning, only on state change."""
        if self._house_snapshot_store is None:
            return
        if self._recovery_active():
            return
        snapshot_local = dt_util.as_local(datetime.fromisoformat(snapshot.ts))
        people_home_raw = self._state.get_sensor("heima_people_home_list") or ""
        named_present = tuple(sorted(p for p in str(people_home_raw).split(",") if p.strip()))
        room_occupancy = {room: True for room in snapshot.occupied_rooms}
        house_snap = HouseSnapshot(
            ts=snapshot.ts,
            weekday=snapshot_local.weekday(),
            minute_of_day=snapshot_local.hour * 60 + snapshot_local.minute,
            anyone_home=snapshot.anyone_home,
            named_present=named_present,
            room_occupancy=room_occupancy,
            detected_activities=_tuple_of_strings(self._state.get_sensor("activity.active_names")),
            house_state=snapshot.house_state,
            heating_setpoint=snapshot.heating_setpoint,
            heating_current_temperature=self._heating_domain.current_temperature(),
            lighting_scenes=dict(snapshot.lighting_intents or {}),
            lights_physically_on=dict(snapshot.lights_on or {}),
            room_device_context=serialize_room_device_context(self._current_room_device_context),
            security_state=str(snapshot.security_state or "unknown"),
        )
        await self._house_snapshot_store.async_append_if_changed(house_snap)

    def _run_invariant_checks(self, snapshot: DecisionSnapshot) -> None:
        if not self._invariant_config()["enabled"]:
            return
        if self._recovery_active():
            return
        for check in self._invariant_checks:
            violation = check.check(snapshot, self._last_domain_results)
            state = self._invariant_states.setdefault(check.check_id, InvariantCheckState())
            outcome = evaluate_invariant_state(
                state=state,
                violation=violation,
                debounce_s=self._invariant_debounce_s(check),
                re_emit_interval_s=self._invariant_config()["re_emit_interval_s"],
            )
            if outcome.violation is not None:
                self._queue_invariant_violation_event(outcome.violation)
            elif outcome.resolved:
                self._queue_invariant_resolved_event(check.check_id)

    def active_invariant_check_ids(self) -> set[str]:
        """Return invariant checks that are currently active after debounce."""
        return {
            check_id
            for check_id, state in getattr(self, "_invariant_states", {}).items()
            if bool(state.is_active)
        }

    def unresolved_invariant_check_ids(self) -> set[str]:
        """Return invariant checks whose current condition has not cleared yet."""
        return {
            check_id
            for check_id, state in getattr(self, "_invariant_states", {}).items()
            if bool(state.is_active) or state.first_seen_ts is not None
        }

    def _invariant_config(self) -> dict[str, Any]:
        options = dict(self._entry.options)
        anomaly_cfg = options.get("anomaly", {})
        if not isinstance(anomaly_cfg, dict):
            anomaly_cfg = {}
        return {
            "enabled": bool(
                anomaly_cfg.get("anomaly_enabled", options.get("anomaly_enabled", True))
            ),
            "sensor_stuck_threshold_s": int(
                anomaly_cfg.get(
                    "anomaly_sensor_stuck_threshold_s",
                    options.get("anomaly_sensor_stuck_threshold_s", 86400),
                )
            ),
            "heating_empty_threshold_s": int(
                anomaly_cfg.get(
                    "anomaly_heating_empty_threshold_s",
                    options.get("anomaly_heating_empty_threshold_s", 1800),
                )
            ),
            "notify_on_info": bool(
                anomaly_cfg.get(
                    "anomaly_notify_on_info",
                    options.get("anomaly_notify_on_info", False),
                )
            ),
            "re_emit_interval_s": int(
                anomaly_cfg.get(
                    "anomaly_re_emit_interval_s",
                    options.get("anomaly_re_emit_interval_s", 3600),
                )
            ),
        }

    def _invariant_debounce_s(self, check: IInvariantCheck) -> float:
        cfg = self._invariant_config()
        if check.check_id == "sensor_stuck":
            return float(cfg["sensor_stuck_threshold_s"])
        if check.check_id == "heating_home_empty":
            return float(cfg["heating_empty_threshold_s"])
        return float(check.default_debounce_s)

    def _queue_invariant_violation_event(self, violation: InvariantViolation) -> None:
        cfg = self._invariant_config()
        context = {
            "check_id": violation.check_id,
            "anomaly_type": violation.anomaly_type,
            "notify": bool(violation.severity != "info" or cfg["notify_on_info"]),
            **dict(violation.context),
        }
        self._events_domain.queue_event(
            HeimaEvent(
                type=f"anomaly.{violation.anomaly_type}",
                key=f"anomaly.{violation.check_id}",
                severity=violation.severity,
                title="Invariant violation",
                message=violation.description,
                context=context,
            )
        )

    def _queue_invariant_resolved_event(self, check_id: str) -> None:
        self._events_domain.queue_event(
            HeimaEvent(
                type="anomaly.resolved",
                key=f"anomaly.resolved.{check_id}",
                severity="info",
                title="Invariant resolved",
                message=f"Invariant '{check_id}' is no longer active.",
                context={"check_id": check_id},
            )
        )

    def scheduled_runtime_jobs(self) -> dict[str, ScheduledRuntimeJob]:
        jobs: dict[str, ScheduledRuntimeJob] = {}
        entry_id = str(getattr(self._entry, "entry_id", ""))
        for job_id, spec in self._timed_rechecks.items():
            jobs[job_id] = ScheduledRuntimeJob(
                job_id=job_id,
                owner=str(spec.get("owner", "runtime")),
                entry_id=entry_id,
                due_monotonic=float(spec["due_monotonic"]),
                label=str(spec.get("label", job_id)),
            )
        for reaction in self._reactions:
            try:
                jobs.update(reaction.scheduled_jobs(entry_id))
            except Exception:
                _LOGGER.exception("Reaction %s raised in scheduled_jobs", reaction.reaction_id)
        return jobs

    async def async_write_runtime_checkpoint(self, *, reason: str, force: bool = False) -> bool:
        """Persist the current runtime checkpoint immediately."""
        store = self._runtime_checkpoint_store
        if store is None:
            return False
        if self._recovery_active() and not force:
            self._timed_rechecks.pop(_RUNTIME_CHECKPOINT_WRITE_JOB_ID, None)
            self._pending_runtime_checkpoint_reason = None
            return False
        try:
            checkpoint = self._build_runtime_checkpoint(reason=reason)
            await store.async_save_checkpoint(checkpoint, flush=True)
        except Exception:
            _LOGGER.exception("Failed to write Heima runtime checkpoint")
            self._timed_rechecks.pop(_RUNTIME_CHECKPOINT_WRITE_JOB_ID, None)
            return False
        self._last_runtime_checkpoint_key = checkpoint.semantic_key()
        self._pending_runtime_checkpoint_reason = None
        self._timed_rechecks.pop(_RUNTIME_CHECKPOINT_WRITE_JOB_ID, None)
        self._events_domain.queue_event(
            HeimaEvent(
                type="system.recovery_checkpoint_written",
                key="system.recovery_checkpoint_written",
                severity="info",
                title="Recovery checkpoint written",
                message="Runtime checkpoint persisted.",
                context={
                    "checkpoint_id": checkpoint.checkpoint_id,
                    "reason": checkpoint.reason,
                    "critical_entity_count": len(checkpoint.critical_entities),
                },
            )
        )
        return True

    def _schedule_runtime_checkpoint_write(self, *, reason: str) -> None:
        store = self._runtime_checkpoint_store
        if store is None:
            return
        try:
            checkpoint = self._build_runtime_checkpoint(reason=reason)
        except Exception:
            _LOGGER.exception("Failed to build Heima runtime checkpoint")
            return
        checkpoint_key = checkpoint.semantic_key()
        if checkpoint_key == self._last_runtime_checkpoint_key:
            return
        self._pending_runtime_checkpoint_reason = reason
        self._schedule_timed_recheck_deadline(
            job_id=_RUNTIME_CHECKPOINT_WRITE_JOB_ID,
            deadline=time.monotonic() + _RUNTIME_CHECKPOINT_WRITE_DELAY_S,
            owner="recovery",
            label="Runtime checkpoint write",
        )

    def _build_runtime_checkpoint(self, *, reason: str) -> RuntimeCheckpoint:
        entry_id = str(getattr(self._entry, "entry_id", "") or "default")
        apply_steps = list(self._apply_plan.steps)
        blocked_steps = [step for step in apply_steps if step.blocked_by]
        observability_diag = self._observability.diagnostics()
        recent_events = observability_diag.get("recent_events")
        decision_traces = observability_diag.get("decision_traces")
        return RuntimeCheckpoint(
            entry_id=entry_id,
            reason=reason,
            ha_started_at=self._ha_started_at(),
            heima_started_at=self._heima_started_at,
            runtime={
                "engine_health": {"ok": self._health.ok, "reason": self._health.reason},
                "snapshot": self._snapshot.as_dict(),
                "runtime_context": dict(self._runtime_context),
                "active_constraints": sorted(self._active_constraints),
                "muted_reactions": sorted(self._muted_reactions),
                "apply_plan": {
                    "plan_id": self._apply_plan.plan_id,
                    "step_count": len(apply_steps),
                    "blocked_step_count": len(blocked_steps),
                    "domains": sorted({step.domain for step in apply_steps}),
                },
            },
            critical_entities=self._checkpoint_critical_entity_states(),
            manual_hold=self._manual_hold_manager.diagnostics(),
            runtime_confirmations={
                "descriptor_reaction_types": sorted(self._runtime_confirmation_descriptors),
                "pending_request_handler_registered": (
                    self._runtime_confirmation_request_handler is not None
                ),
            },
            heating={
                "current_temperature": self._heating_domain.current_temperature(),
                **self._heating_domain.checkpoint_runtime(),
                "diagnostic_keys": sorted(self._heating_domain.diagnostics()),
            },
            observability={
                "recent_event_count": len(recent_events) if isinstance(recent_events, list) else 0,
                "decision_trace_count": (
                    len(decision_traces) if isinstance(decision_traces, list) else 0
                ),
            },
        )

    def _checkpoint_critical_entity_states(self) -> tuple[CheckpointEntityState, ...]:
        states = getattr(self._hass, "states", None)
        state_getter = getattr(states, "get", None)
        if not callable(state_getter):
            return ()
        entities: list[CheckpointEntityState] = []
        for entity_id in sorted(self._recovery_critical_entity_ids()):
            state_obj = state_getter(entity_id)
            if state_obj is None:
                entities.append(
                    CheckpointEntityState(
                        entity_id=entity_id,
                        domain=entity_id.split(".", 1)[0],
                        state="unavailable",
                    )
                )
                if len(entities) >= MAX_CHECKPOINT_ENTITIES:
                    break
                continue
            entities.append(CheckpointEntityState.from_ha_state(entity_id, state_obj))
            if len(entities) >= MAX_CHECKPOINT_ENTITIES:
                break
        return tuple(entities)

    def next_dwell_recheck_delay_s(self) -> float | None:
        """Return seconds until the earliest scheduled runtime recheck.

        Kept as a thin compatibility helper while tests and callers migrate to
        the explicit scheduler model.
        """
        jobs = self.scheduled_runtime_jobs()
        if not jobs:
            return None
        next_due = min(job.due_monotonic for job in jobs.values())
        return max(0.0, next_due - time.monotonic())

    def _schedule_timed_recheck_deadline(
        self,
        *,
        job_id: str,
        deadline: float,
        owner: str,
        label: str,
    ) -> None:
        current = self._timed_rechecks.get(job_id)
        if current is not None and float(current["due_monotonic"]) <= deadline:
            return
        self._timed_rechecks[job_id] = {
            "owner": owner,
            "label": label,
            "due_monotonic": deadline,
        }

    def _compute_lighting_intents(
        self, house_state: str, occupied_rooms: list[str]
    ) -> dict[str, str]:
        options = dict(self._entry.options)
        room_configs = self._room_configs()
        return self._lighting_domain.compute_intents(
            options=options,
            house_state=house_state,
            occupied_rooms=occupied_rooms,
            state=self._state,
            room_configs=room_configs,
            room_occupancy_mode_fn=self._room_occupancy_mode,
        )

    def _build_apply_plan(self, snapshot: DecisionSnapshot) -> ApplyPlan:
        options = dict(self._entry.options)
        room_maps = self._lighting_room_maps()
        room_configs = self._room_configs()

        # Compute active constraints from security state
        self._active_constraints = self._compute_active_constraints(snapshot.security_state)

        # Lighting steps via LightingDomain
        lighting_steps = self._lighting_domain.build_lighting_steps(
            snapshot=snapshot,
            options=options,
            room_maps=room_maps,
            room_configs=room_configs,
            room_occupancy_mode_fn=self._room_occupancy_mode,
            zone_rooms_fn=self._zone_rooms,
            state=self._state,
            events=self._events_domain,
        )

        steps: list[ApplyStep] = list(lighting_steps)

        # Heating step
        heating_trace = dict(self._heating_domain.trace)
        if heating_trace.get("configured") and heating_trace.get("apply_allowed"):
            climate_entity = str(heating_trace.get("climate_entity", "")).strip()
            target_temperature = heating_trace.get("target_temperature")
            if climate_entity and isinstance(target_temperature, (int, float)):
                heating_params: dict[str, Any] = {
                    "entity_id": climate_entity,
                    "temperature": float(target_temperature),
                }
                hvac_mode_override = heating_trace.get("hvac_mode_override")
                if hvac_mode_override:
                    heating_params["hvac_mode"] = hvac_mode_override
                steps.append(
                    ApplyStep(
                        domain="heating",
                        target=climate_entity,
                        action="climate.set_temperature",
                        params=heating_params,
                        reason=f"branch:{heating_trace.get('selected_branch', 'disabled')}",
                        source=domain_step_source(
                            "heating",
                            source_type=str(heating_trace.get("selected_branch", "") or ""),
                        ),
                    )
                )

        # Merge reaction-generated steps (tagged with source)
        reaction_steps = self._dispatch_reactions(self._snapshot_buffer.history())
        steps.extend(reaction_steps)

        return ApplyPlan(steps=self._apply_filter(steps, self._active_constraints))

    @staticmethod
    def _compute_active_constraints(security_state: str) -> set[str]:
        constraints: set[str] = set()
        if security_state == "armed_away":
            constraints.add("security.armed_away")
        return constraints

    @staticmethod
    def _apply_filter(steps: list[ApplyStep], constraints: set[str]) -> list[ApplyStep]:
        """Mark steps as blocked based on active constraints. Blocked steps are kept for diagnostics."""
        if not constraints:
            return steps
        filtered: list[ApplyStep] = []
        for step in steps:
            blocker = _constraint_blocker(step, constraints)
            if blocker:
                filtered.append(dataclass_replace(step, blocked_by=blocker))
            else:
                filtered.append(step)
        return filtered

    def _dispatch_on_snapshot(self, snapshot: DecisionSnapshot) -> None:
        for behavior in self._behaviors:
            try:
                behavior.on_snapshot(snapshot)
            except Exception:
                _LOGGER.exception("Behavior %s raised in on_snapshot", behavior.behavior_id)
                self._queue_behavior_error_event(
                    component="behavior",
                    object_id=behavior.behavior_id,
                    hook="on_snapshot",
                    error="exception_raised",
                )

    def _dispatch_reactions(self, history: list[DecisionSnapshot]) -> list[ApplyStep]:
        """Call each registered reaction and collect their steps. Exceptions are isolated."""
        result: list[ApplyStep] = []
        for reaction in self._reactions:
            rid = reaction.reaction_id
            if rid in self._muted_reactions:
                continue
            if self._reaction_evaluation_suppressed_during_recovery(rid):
                continue
            try:
                steps = reaction.evaluate(history)
                source = reaction_step_source(
                    rid,
                    reaction_type=self._reaction_type_for_reaction_id(rid),
                )
                tagged = [dataclass_replace(step, source=source) for step in steps]
                if tagged:
                    handled = self._maybe_create_runtime_confirmation_request(
                        reaction,
                        tagged,
                        history[-1] if history else self._snapshot,
                    )
                    if not handled:
                        result.extend(tagged)
                    self._register_reaction_outcome(reaction, rid)
                    label = self._configured_reaction_label(rid)
                    self._events_domain.queue_event(
                        HeimaEvent(
                            type="reaction.fired",
                            key=f"reaction.fired.{rid}",
                            severity="info",
                            title=f"Reaction fired: {label}",
                            message=f"Reaction '{label}' produced {len(tagged)} step(s).",
                            context={
                                "reaction_id": rid,
                                "reaction_label": label,
                                "step_count": len(tagged),
                            },
                        )
                    )
            except Exception:
                _LOGGER.exception("Reaction %s raised in evaluate", rid)
                self._queue_behavior_error_event(
                    component="reaction",
                    object_id=rid,
                    hook="evaluate",
                    error="exception_raised",
                )
        return result

    def _reaction_evaluation_suppressed_during_recovery(self, reaction_id: str) -> bool:
        """Return whether recovery must skip evaluation to avoid reaction side effects."""
        if not self._recovery_active():
            return False
        cfg = self._configured_reaction_config(reaction_id)
        if cfg.get("source_template_id") == "security.camera_privacy_policy":
            return not self._camera_privacy_reaction_inputs_ready(cfg)
        if str(cfg.get("reaction_type") or "").strip() == "room_smart_lighting_assist":
            return not self._room_lighting_reaction_inputs_ready(reaction_id)
        return True

    def _camera_privacy_reaction_inputs_ready(self, cfg: dict[str, Any]) -> bool:
        security = self._entry.options.get(OPT_SECURITY, {})
        if not isinstance(security, dict):
            return False
        security_entity = str(security.get("security_state_entity") or "").strip()
        if security_entity:
            security_obj = self._hass.states.get(security_entity)
            security_state = str(getattr(security_obj, "state", "") or "").strip().lower()
            if security_obj is None or security_state in {"", "unknown", "unavailable"}:
                return False
        privacy_entities = {
            str(source.get("privacy_entity") or "").strip()
            for source in _camera_evidence_source_items(security)
        }
        for step in list(cfg.get("steps") or []):
            if not isinstance(step, dict):
                continue
            target = str(
                step.get("target") or step.get("params", {}).get("entity_id") or ""
            ).strip()
            if target not in privacy_entities:
                continue
            state_obj = self._hass.states.get(target)
            raw_state = str(getattr(state_obj, "state", "") or "").strip().lower()
            if state_obj is not None and raw_state not in {"", "unknown", "unavailable"}:
                return True
        return False

    def _room_lighting_reaction_inputs_ready(self, reaction_id: str) -> bool:
        reaction = next((item for item in self._reactions if item.reaction_id == reaction_id), None)
        if reaction is None:
            return False
        try:
            diagnostics = reaction.diagnostics()
        except Exception:
            return False
        room_id = (
            str(diagnostics.get("room_id") or "").strip() if isinstance(diagnostics, dict) else ""
        )
        if not room_id:
            return False
        room_cfg = self._room_configs().get(room_id)
        if not isinstance(room_cfg, dict):
            return False
        source_entities = room_occupancy_source_entity_ids(room_cfg)
        if not source_entities:
            return False
        for entity_id in source_entities:
            state_obj = self._hass.states.get(entity_id)
            raw_state = str(getattr(state_obj, "state", "") or "").strip().lower()
            if state_obj is None or raw_state in {"", "unknown", "unavailable"}:
                return False
        return True

    def _maybe_create_runtime_confirmation_request(
        self,
        reaction: HeimaReaction,
        steps: list[ApplyStep],
        snapshot: DecisionSnapshot,
    ) -> bool:
        """Divert ask-residents reaction steps into a runtime confirmation request."""
        if self._recovery_active():
            return False
        reaction_id = reaction.reaction_id
        cfg = self._configured_reaction_config(reaction_id)
        resolved_policy = resolve_execution_policy_config(
            cfg,
            self._execution_policy_profiles(),
        )
        if not resolved_policy.valid:
            self._events_domain.queue_event(
                HeimaEvent(
                    type="system.config_error",
                    key=f"system.config_error.execution_policy_ref_unresolved.{reaction_id}",
                    severity="error",
                    title="Execution policy profile not found",
                    message=(
                        f"Reaction '{reaction_id}' references execution policy profile "
                        f"'{resolved_policy.unresolved_profile_ref}', but that profile does "
                        "not exist."
                    ),
                    context={
                        "reaction_id": reaction_id,
                        "profile_id": resolved_policy.unresolved_profile_ref,
                        "config_error": resolved_policy.config_error,
                    },
                )
            )
            return True

        policy = resolved_policy.policy
        if policy.mode != "ask_residents":
            return False
        if not self._options.engine_enabled:
            return False

        reaction_type = self._reaction_type_from_config(cfg)
        descriptor = self._runtime_confirmation_descriptors.get(reaction_type)
        if descriptor is None or self._runtime_confirmation_request_handler is None:
            self._events_domain.queue_event(
                HeimaEvent(
                    type="system.config_error",
                    key=f"system.config_error.runtime_confirmation_unsupported.{reaction_id}",
                    severity="error",
                    title="Unsupported runtime confirmation",
                    message=(
                        f"Reaction '{reaction_id}' is configured for resident confirmation, "
                        "but its reaction family does not currently support it."
                    ),
                    context={
                        "reaction_id": reaction_id,
                        "reaction_type": reaction_type,
                    },
                )
            )
            return True

        now = datetime.now(timezone.utc)
        rendered = descriptor.render_request(
            reaction,
            steps,
            self._runtime_confirmation_language(),
        )
        if policy.confirmation is None:
            self._events_domain.queue_event(
                HeimaEvent(
                    type="system.config_error",
                    key=f"system.config_error.runtime_confirmation_missing_policy.{reaction_id}",
                    severity="error",
                    title="Runtime confirmation unavailable",
                    message=(
                        f"Reaction '{reaction_id}' requested resident confirmation but has "
                        "no confirmation policy."
                    ),
                    context={
                        "reaction_id": reaction_id,
                        "reaction_type": reaction_type,
                    },
                )
            )
            return True
        confirmation = policy.confirmation
        request = RuntimeActionRequest(
            reaction_id=reaction_id,
            reaction_type=reaction_type,
            occurrence_key=descriptor.occurrence_key(reaction, snapshot, steps),
            title=rendered.title,
            message=rendered.message,
            apply_steps=tuple(steps),
            created_at=now,
            expires_at=now + timedelta(minutes=confirmation.expires_in_minutes),
            on_timeout=confirmation.on_timeout,
            confirmation_targets=self._runtime_confirmation_targets(policy),
            context_snapshot=snapshot.as_dict(),
        )
        self._observability.record_runtime_confirmation_waiting(
            reaction_id=reaction_id,
            reaction_type=reaction_type,
            occurrence_key=request.occurrence_key,
            steps=steps,
        )
        async_create_task = getattr(self._hass, "async_create_task", None)
        if not callable(async_create_task):
            self._events_domain.queue_event(
                HeimaEvent(
                    type="system.config_error",
                    key=f"system.config_error.runtime_confirmation_no_task_runner.{reaction_id}",
                    severity="error",
                    title="Runtime confirmation unavailable",
                    message=(
                        f"Reaction '{reaction_id}' could not create a resident confirmation "
                        "request because no Home Assistant task runner is available."
                    ),
                    context={
                        "reaction_id": reaction_id,
                        "reaction_type": reaction_type,
                    },
                )
            )
            return True
        async_create_task(self._runtime_confirmation_request_handler(request))
        return True

    def _configured_reaction_config(self, reaction_id: str) -> dict[str, Any]:
        configured = dict(dict(self._entry.options).get(OPT_REACTIONS, {}).get("configured", {}))
        cfg = configured.get(reaction_id)
        return dict(cfg) if isinstance(cfg, dict) else {}

    def _configured_reaction_label(self, reaction_id: str) -> str:
        reactions = dict(dict(self._entry.options).get(OPT_REACTIONS, {}))
        labels = reactions.get("labels")
        if isinstance(labels, dict):
            label = str(labels.get(reaction_id) or "").strip()
            if label:
                return label
        cfg = self._configured_reaction_config(reaction_id)
        label = str(cfg.get("label") or "").strip()
        return label or reaction_id

    def _execution_policy_profiles(self) -> dict[str, Any]:
        reactions = dict(dict(self._entry.options).get(OPT_REACTIONS, {}))
        profiles = reactions.get("execution_policy_profiles")
        return dict(profiles) if isinstance(profiles, dict) else {}

    def _reaction_execution_policy_diagnostics(self) -> dict[str, Any]:
        if not hasattr(self, "_entry"):
            return {}
        reactions = dict(dict(self._entry.options).get(OPT_REACTIONS, {}))
        configured = reactions.get("configured")
        if not isinstance(configured, dict):
            return {}
        profiles = self._execution_policy_profiles()
        diagnostics: dict[str, Any] = {}
        for reaction_id, raw_cfg in configured.items():
            if not isinstance(raw_cfg, dict):
                continue
            resolved = resolve_execution_policy_config(raw_cfg, profiles)
            policy = resolved.policy
            item: dict[str, Any] = {
                "source": resolved.source,
                "mode": policy.mode,
                "profile_id": resolved.profile_id,
                "unresolved_profile_ref": resolved.unresolved_profile_ref,
                "config_error": resolved.config_error,
            }
            if policy.confirmation is not None:
                item["confirmation"] = {
                    "target_recipients": list(policy.confirmation.target_recipients),
                    "target_groups": list(policy.confirmation.target_groups),
                    "use_default_route_targets": policy.confirmation.use_default_route_targets,
                    "effective_targets": list(self._runtime_confirmation_targets(policy)),
                    "expires_in_minutes": policy.confirmation.expires_in_minutes,
                    "on_timeout": policy.confirmation.on_timeout,
                }
            if policy.promotion:
                promotion = dict(policy.promotion)
                item["promotion"] = promotion
                item["promotion_targets"] = {
                    "target_recipients": list(_string_list(promotion.get("target_recipients"))),
                    "target_groups": list(_string_list(promotion.get("target_groups"))),
                }
            diagnostics[str(reaction_id)] = item
        return diagnostics

    def _runtime_confirmation_targets(self, policy: ExecutionPolicy) -> tuple[str, ...]:
        if policy.confirmation is None:
            return ()
        confirmation = policy.confirmation
        targets: list[str] = []
        seen: set[str] = set()

        def add(target: str) -> None:
            normalized = str(target or "").strip()
            if not normalized or normalized in seen:
                return
            seen.add(normalized)
            targets.append(normalized)

        for target in confirmation.target_recipients:
            add(target)
        for target in confirmation.target_groups:
            add(target)
        if confirmation.use_default_route_targets:
            for target in self._notifications_config().get("route_targets", []) or []:
                add(str(target))
        return tuple(targets)

    def _runtime_confirmation_language(self) -> str:
        language = str(dict(self._entry.options).get("language") or "").strip().lower()
        if language:
            return language
        return str(getattr(getattr(self._hass, "config", None), "language", "en") or "en").lower()

    def _register_reaction_outcome(self, reaction: HeimaReaction, reaction_id: str) -> None:
        outcome_tracker = getattr(self, "_outcome_tracker", None)
        if outcome_tracker is None:
            return
        outcome_spec = reaction.outcome_spec
        house_snapshot_store = getattr(self, "_house_snapshot_store", None)
        if outcome_spec is None or house_snapshot_store is None:
            return
        snapshots = house_snapshot_store.snapshots()
        if not snapshots:
            return
        outcome_tracker.on_reaction_fired(
            reaction_id=reaction_id,
            expected_event_type=outcome_spec.expected_event_type,
            snapshot_at_fire=snapshots[-1],
            reaction_type=type(reaction).__name__,
            outcome_spec=outcome_spec,
        )

    def _check_reaction_outcomes(self) -> None:
        outcome_tracker = getattr(self, "_outcome_tracker", None)
        event_recorder = getattr(self, "_event_recorder", None)
        if outcome_tracker is None or event_recorder is None:
            return
        outcome_tracker.check_pending(event_recorder.cycle_events)

    async def _maybe_submit_degradation_proposals(self) -> None:
        outcome_tracker = getattr(self, "_outcome_tracker", None)
        proposal_engine = getattr(self, "_proposal_engine", None)
        if outcome_tracker is None or proposal_engine is None:
            return

        for reaction in self._reactions:
            reaction_id = reaction.reaction_id
            if not outcome_tracker.ready_for_degradation(reaction_id):
                continue

            identity_key = f"degradation:{reaction_id}"
            existing = proposal_engine.proposal_by_identity_key(identity_key)
            if existing is not None and existing.status in ("accepted", "rejected"):
                continue

            streak = outcome_tracker.negative_streak(reaction_id)
            reaction_type = type(reaction).__name__
            await proposal_engine.async_submit_proposal(
                ReactionProposal(
                    analyzer_id="outcome_tracker",
                    reaction_type=reaction_type,
                    description=(
                        f"Reaction '{reaction_id}' fired {streak} times without the expected "
                        "outcome. Consider disabling it."
                    ),
                    confidence=min(1.0, streak / OutcomeTracker.DEGRADATION_THRESHOLD),
                    origin="learned",
                    followup_kind="tuning_suggestion",
                    target_reaction_id=reaction_id,
                    target_reaction_type=reaction_type,
                    identity_key=identity_key,
                    suggested_reaction_config={
                        "enabled": False,
                        "degradation_reason": "consecutive_negatives",
                        "negative_count": streak,
                    },
                )
            )

    async def _maybe_boost_reaction_confidence(self) -> None:
        outcome_tracker = getattr(self, "_outcome_tracker", None)
        proposal_engine = getattr(self, "_proposal_engine", None)
        if outcome_tracker is None or proposal_engine is None:
            return

        for reaction in self._reactions:
            reaction_id = reaction.reaction_id
            if not outcome_tracker.ready_for_boost(reaction_id):
                continue
            await proposal_engine.async_boost_confidence(
                reaction_id,
                OutcomeTracker.POSITIVE_CONFIDENCE_BOOST,
            )
            outcome_tracker.reset_positive_streak(reaction_id)

    def _dispatch_apply_filter(self, plan: ApplyPlan, snapshot: DecisionSnapshot) -> ApplyPlan:
        self._sync_lighting_explicit_holds()
        self._sync_camera_privacy_explicit_holds()
        self._sync_heating_explicit_hold()
        for behavior in self._behaviors:
            try:
                plan = behavior.apply_filter(plan, snapshot)
            except Exception:
                _LOGGER.exception("Behavior %s raised in apply_filter", behavior.behavior_id)
                self._queue_behavior_error_event(
                    component="behavior",
                    object_id=behavior.behavior_id,
                    hook="apply_filter",
                    error="exception_raised",
                )
        plan = self._dispatch_recovery_apply_filter(plan, snapshot)
        return self._dispatch_manual_hold_filter(plan)

    def _dispatch_recovery_apply_filter(
        self, plan: ApplyPlan, snapshot: DecisionSnapshot
    ) -> ApplyPlan:
        state = self._recovery_state()
        if not state:
            return plan
        filtered: list[ApplyStep] = []
        changed = False
        for step in plan.steps:
            if step.blocked_by:
                filtered.append(step)
                continue
            if self._step_allowed_during_recovery(step, snapshot):
                filtered.append(step)
                continue
            changed = True
            filtered.append(dataclass_replace(step, blocked_by=f"recovery:{state}"))
        if not changed:
            return plan
        return ApplyPlan(plan_id=plan.plan_id, steps=filtered)

    def _step_allowed_during_recovery(self, step: ApplyStep, snapshot: DecisionSnapshot) -> bool:
        policy = str(getattr(step, "recovery_policy", "block") or "block").strip()
        if policy == "block":
            return False
        if policy == "allow_admin_command":
            return is_authoritative_source(step, kind="admin_command")
        if policy != "allow_when_inputs_stable":
            return False
        reaction = self._reaction_from_step_source(step)
        if reaction is None:
            return False
        cfg = self._configured_reaction_config(reaction.reaction_id)
        if cfg.get("source_template_id") == "security.camera_privacy_policy":
            return self._camera_privacy_step_allowed_during_recovery(step, snapshot)
        if str(cfg.get("reaction_type") or "").strip() == "room_smart_lighting_assist":
            return self._room_lighting_step_allowed_during_recovery(step)
        return False

    def _camera_privacy_step_allowed_during_recovery(
        self, step: ApplyStep, snapshot: DecisionSnapshot
    ) -> bool:
        if step.domain != "switch" or not step.action.startswith("switch."):
            return False
        security_state = str(snapshot.security_state or "").strip()
        if security_state in {"", "unknown", "unavailable"}:
            return False
        security = self._entry.options.get(OPT_SECURITY, {})
        if not isinstance(security, dict):
            return False
        privacy_entities = {
            str(source.get("privacy_entity") or "").strip()
            for source in _camera_evidence_source_items(security)
        }
        if step.target not in privacy_entities:
            return False
        state_obj = self._hass.states.get(step.target)
        raw_state = str(getattr(state_obj, "state", "") or "").strip().lower()
        return state_obj is not None and raw_state not in {"", "unknown", "unavailable"}

    def _room_lighting_step_allowed_during_recovery(self, step: ApplyStep) -> bool:
        if step.domain != "lighting" or step.action not in {"light.turn_on", "light.turn_off"}:
            return False
        room_id = self._infer_step_room_id(step) or str(step.target or "").strip()
        if not room_id:
            return False
        room_configs = self._room_configs()
        room_cfg = room_configs.get(room_id)
        if not isinstance(room_cfg, dict):
            return False
        source_entities = room_occupancy_source_entity_ids(room_cfg)
        if not source_entities:
            return False
        for entity_id in source_entities:
            state_obj = self._hass.states.get(entity_id)
            raw_state = str(getattr(state_obj, "state", "") or "").strip().lower()
            if state_obj is None or raw_state in {"", "unknown", "unavailable"}:
                return False
        light_entity = str(step.params.get("entity_id") or "").strip()
        if not light_entity.startswith("light."):
            return False
        state_obj = self._hass.states.get(light_entity)
        raw_state = str(getattr(state_obj, "state", "") or "").strip().lower()
        return state_obj is not None and raw_state not in {"", "unknown", "unavailable"}

    def _dispatch_manual_hold_filter(self, plan: ApplyPlan) -> ApplyPlan:
        filtered: list[ApplyStep] = []
        changed = False
        for step in plan.steps:
            if step.blocked_by:
                filtered.append(step)
                continue
            blocker = self._manual_hold_manager.held_reason_for_step(step)
            if blocker:
                changed = True
                filtered.append(dataclass_replace(step, blocked_by=blocker))
            else:
                filtered.append(step)
        if not changed:
            return plan
        return ApplyPlan(plan_id=plan.plan_id, steps=filtered)

    def _camera_privacy_scopes_by_entity(self) -> dict[str, ManualHoldScope]:
        security = self._entry.options.get(OPT_SECURITY, {})
        if not isinstance(security, dict):
            return {}
        scopes: dict[str, ManualHoldScope] = {}
        for source in _camera_evidence_source_items(security):
            entity_id = str(source.get("privacy_entity") or "").strip()
            if entity_id.startswith("switch."):
                scopes[entity_id] = ManualHoldScope("switch", "entity", entity_id)
        return scopes

    def _camera_privacy_manual_hold_entities(self) -> dict[str, str]:
        security = self._entry.options.get(OPT_SECURITY, {})
        if not isinstance(security, dict):
            return {}
        holds: dict[str, str] = {}
        for source in _camera_evidence_source_items(security):
            privacy_entity = str(source.get("privacy_entity") or "").strip()
            hold_entity = str(source.get("manual_hold_entity") or "").strip()
            if privacy_entity.startswith("switch.") and hold_entity.startswith("input_boolean."):
                holds[privacy_entity] = hold_entity
        return holds

    def _normalize_security_event_state(self, state: Any) -> str:
        raw = str(getattr(state, "state", "") or "").strip().lower()
        if not raw:
            return ""
        security = self._entry.options.get(OPT_SECURITY, {})
        security = security if isinstance(security, dict) else {}
        mapped_states = {
            str(security.get("armed_away_value") or "armed_away").strip().lower(): "armed_away",
            str(security.get("armed_home_value") or "armed_home").strip().lower(): "armed_home",
            str(security.get("armed_night_value") or "armed_night").strip().lower(): "armed_night",
            str(security.get("armed_vacation_value") or "armed_vacation")
            .strip()
            .lower(): "armed_vacation",
        }
        if raw in mapped_states:
            return mapped_states[raw]
        if raw in {"disarmed", "triggered", "pending", "arming", "unknown", "unavailable"}:
            return raw
        return ""

    def _sync_camera_privacy_explicit_holds(self) -> None:
        scopes = self._camera_privacy_scopes_by_entity()
        holds = self._camera_privacy_manual_hold_entities()
        for privacy_entity, hold_entity in holds.items():
            scope = scopes.get(privacy_entity)
            if scope is None:
                continue
            state = self._hass.states.get(hold_entity)
            is_on = str(getattr(state, "state", "") or "").strip().lower() == "on"
            if is_on:
                self._manual_hold_manager.activate_hold(
                    scope,
                    ManualHoldReason(
                        kind="helper_on",
                        source_entity=hold_entity,
                        message="Camera privacy manual hold helper is on",
                    ),
                    release_policy="helper_off",
                )
            else:
                self._manual_hold_manager.release_scope(scope, reason_kind="helper_on")

    def _sync_lighting_explicit_holds(self) -> None:
        rooms = self._entry.options.get(OPT_LIGHTING_ROOMS, [])
        if not isinstance(rooms, list):
            return
        for item in rooms:
            if not isinstance(item, dict) or not bool(item.get("enable_manual_hold", True)):
                continue
            room_id = str(item.get("room_id") or "").strip()
            if not room_id:
                continue
            scope = ManualHoldScope("lighting", "room", room_id)
            hold_entity = f"heima_lighting_hold_{room_id}"
            if bool(self._state.get_binary(hold_entity)):
                self._manual_hold_manager.activate_hold(
                    scope,
                    ManualHoldReason(
                        kind="helper_on",
                        source_entity=hold_entity,
                        message="Lighting room manual hold helper is on",
                    ),
                    release_policy="helper_off",
                )
            else:
                self._manual_hold_manager.release_scope(scope, reason_kind="helper_on")

    def _sync_heating_explicit_hold(self) -> None:
        scope = ManualHoldScope("climate", "domain", "heating")
        if bool(self._state.get_binary("heima_heating_manual_hold")):
            self._manual_hold_manager.activate_hold(
                scope,
                ManualHoldReason(
                    kind="helper_on",
                    source_entity="heima_heating_manual_hold",
                    message="Heating manual hold helper is on",
                ),
                release_policy="helper_off",
            )
        else:
            self._manual_hold_manager.release_scope(scope, reason_kind="helper_on")

    def _queue_behavior_error_event(
        self,
        *,
        component: str,
        object_id: str,
        hook: str,
        error: str,
    ) -> None:
        """Emit a stable runtime error event for behavior/reaction hook failures."""
        self._events_domain.queue_event(
            HeimaEvent(
                type="system.behavior_error",
                key=f"system.behavior_error.{component}.{object_id}.{hook}",
                severity="warning",
                title="Behavior hook error",
                message=(f"{component.title()} '{object_id}' raised in hook '{hook}'."),
                context={
                    "component": component,
                    "behavior": object_id,
                    "hook": hook,
                    "error": error,
                },
            )
        )

    async def _execute_apply_plan(
        self,
        plan: ApplyPlan,
        *,
        include_lighting_domain_steps: bool = True,
    ) -> None:
        lighting_steps = [
            s
            for s in plan.steps
            if include_lighting_domain_steps and s.domain == "lighting" and not s.blocked_by
        ]
        heating_steps = [s for s in plan.steps if s.domain == "heating" and not s.blocked_by]
        script_steps = [s for s in plan.steps if s.domain == "script" and not s.blocked_by]
        scene_steps = [s for s in plan.steps if s.domain == "scene" and not s.blocked_by]
        light_steps = [s for s in plan.steps if s.domain == "light" and not s.blocked_by]
        switch_steps = [s for s in plan.steps if s.domain == "switch" and not s.blocked_by]
        input_boolean_steps = [
            s for s in plan.steps if s.domain == "input_boolean" and not s.blocked_by
        ]

        await self._lighting_domain.execute_lighting_steps(
            lighting_steps,
            before_service_call=self._register_pending_apply_for_step,
        )

        for step in scene_steps:
            if step.action != "scene.turn_on":
                continue
            scene_entity = step.params.get("entity_id")
            if not isinstance(scene_entity, str) or not scene_entity.startswith("scene."):
                continue
            if self._hass.states.get(scene_entity) is None:
                _LOGGER.warning("Skipping missing scene entity: %s", scene_entity)
                continue
            try:
                await self._hass.services.async_call(
                    "scene",
                    "turn_on",
                    {"entity_id": scene_entity},
                    blocking=False,
                )
            except ServiceNotFound:
                _LOGGER.warning(
                    "Skipping scene apply during startup/race: service scene.turn_on not available"
                )
            except Exception:
                _LOGGER.exception("Scene apply failed for '%s'", scene_entity)

        for step in light_steps:
            if step.action not in {"light.turn_on", "light.turn_off"}:
                continue
            light_entity = step.params.get("entity_id")
            if not isinstance(light_entity, str) or not light_entity.startswith("light."):
                continue
            if self._hass.states.get(light_entity) is None:
                _LOGGER.warning("Skipping missing light entity: %s", light_entity)
                continue
            try:
                call_params = {"entity_id": light_entity}
                if step.action == "light.turn_on":
                    if step.params.get("brightness") is not None:
                        call_params["brightness"] = step.params["brightness"]
                    if step.params.get("rgb_color") is not None:
                        call_params["rgb_color"] = step.params["rgb_color"]
                    elif step.params.get("color_temp_kelvin") is not None:
                        call_params["color_temp_kelvin"] = step.params["color_temp_kelvin"]
                self._register_pending_apply_for_step(step)
                await self._hass.services.async_call(
                    "light",
                    step.action.split(".", 1)[1],
                    call_params,
                    blocking=False,
                )
            except ServiceNotFound:
                _LOGGER.warning(
                    "Skipping light apply during startup/race: service %s not available",
                    step.action,
                )
            except Exception:
                _LOGGER.exception("Light apply failed for '%s'", light_entity)

        for step in heating_steps:
            if step.action == "climate.set_temperature":
                climate_entity = step.params.get("entity_id")
                if not isinstance(climate_entity, str) or not climate_entity.startswith("climate."):
                    continue
                if self._hass.states.get(climate_entity) is None:
                    _LOGGER.warning("Skipping missing climate entity: %s", climate_entity)
                    continue
                try:
                    reaction = self._reaction_from_step_source(step)
                    await self._hass.services.async_call(
                        "climate",
                        "set_temperature",
                        dict(step.params),
                        blocking=False,
                    )
                    applied_temp = (
                        float(step.params["temperature"])
                        if isinstance(step.params.get("temperature"), (int, float))
                        else None
                    )
                    if applied_temp is not None:
                        self._heating_domain.mark_applied(
                            applied_temp,
                            source=step_source_legacy_key(step),
                            origin_reaction_id=(
                                reaction.reaction_id if reaction is not None else None
                            ),
                            origin_reaction_type=(
                                self._reaction_type_for_reaction_id(reaction.reaction_id)
                                if reaction is not None
                                else None
                            ),
                            climate_entity=climate_entity,
                        )
                    self._state.set_sensor("heima_heating_last_applied_target", applied_temp)
                except ServiceNotFound:
                    _LOGGER.warning(
                        "Skipping heating apply during startup/race: service climate.set_temperature not available"
                    )
                except Exception:
                    _LOGGER.exception("Heating apply failed for climate '%s'", climate_entity)

        for step in script_steps:
            if step.action != "script.turn_on":
                continue
            script_entity = step.params.get("entity_id")
            if not isinstance(script_entity, str) or not script_entity.startswith("script."):
                continue
            if self._hass.states.get(script_entity) is None:
                _LOGGER.warning("Skipping missing script entity: %s", script_entity)
                continue
            try:
                room_id = self._infer_step_room_id(step)
                reaction = self._reaction_from_step_source(step)
                await self._hass.services.async_call(
                    "script",
                    "turn_on",
                    {"entity_id": script_entity},
                    blocking=False,
                )
                expected_subject_ids = (
                    tuple(self._lighting_domain.expected_room_light_entities(room_id))
                    if room_id
                    else ()
                )
                self._recent_script_applies[script_entity] = ScriptApplyBatch(
                    script_entity=script_entity,
                    room_id=room_id,
                    expected_domains=tuple(
                        sorted(
                            {
                                entity_id.split(".", 1)[0]
                                for entity_id in expected_subject_ids
                                if "." in entity_id
                            }
                        )
                    ),
                    expected_subject_ids=expected_subject_ids,
                    expected_entity_ids=expected_subject_ids,
                    applied_ts=time.monotonic(),
                    correlation_id=f"script-apply:{uuid4()}",
                    source=step.source,
                    origin_reaction_id=(reaction.reaction_id if reaction is not None else None),
                    origin_reaction_type=(
                        self._reaction_type_for_reaction_id(reaction.reaction_id)
                        if reaction is not None
                        else None
                    ),
                )
            except ServiceNotFound:
                _LOGGER.warning(
                    "Skipping script apply during startup/race: service script.turn_on not available"
                )
            except Exception:
                _LOGGER.exception("Script apply failed for '%s'", script_entity)

        for step in switch_steps:
            if step.action not in {"switch.turn_on", "switch.turn_off"}:
                continue
            switch_entity = step.params.get("entity_id")
            if not isinstance(switch_entity, str) or not switch_entity.startswith("switch."):
                continue
            if self._hass.states.get(switch_entity) is None:
                _LOGGER.warning("Skipping missing switch entity: %s", switch_entity)
                continue
            try:
                service = step.action.split(".", 1)[1]
                _LOGGER.debug(
                    "Applying switch step: service=switch.%s entity_id=%s source=%s reason=%s",
                    service,
                    switch_entity,
                    step_source_legacy_key(step),
                    step.reason,
                )
                self._register_pending_apply_for_step(step)
                await self._hass.services.async_call(
                    "switch",
                    service,
                    {"entity_id": switch_entity},
                    blocking=True,
                )
                _LOGGER.debug(
                    "Switch step service completed: service=switch.%s entity_id=%s",
                    service,
                    switch_entity,
                )
            except ServiceNotFound:
                _LOGGER.warning(
                    "Skipping switch apply during startup/race: service %s not available",
                    step.action,
                )
            except Exception:
                _LOGGER.exception("Switch apply failed for '%s'", switch_entity)

        for step in input_boolean_steps:
            if step.action not in {"input_boolean.turn_on", "input_boolean.turn_off"}:
                continue
            helper_entity = step.params.get("entity_id")
            if not isinstance(helper_entity, str) or not helper_entity.startswith("input_boolean."):
                continue
            if self._hass.states.get(helper_entity) is None:
                _LOGGER.warning("Skipping missing input_boolean entity: %s", helper_entity)
                continue
            try:
                await self._hass.services.async_call(
                    "input_boolean",
                    step.action.split(".", 1)[1],
                    {"entity_id": helper_entity},
                    blocking=False,
                )
            except ServiceNotFound:
                _LOGGER.warning(
                    "Skipping input_boolean apply during startup/race: service %s not available",
                    step.action,
                )
            except Exception:
                _LOGGER.exception("Input_boolean apply failed for '%s'", helper_entity)

    async def async_apply_runtime_confirmation_request(
        self,
        request: RuntimeActionRequest,
        status: RuntimeRequestStatus,
    ) -> RuntimeActionRequest:
        """Validate and apply a stored runtime-confirmation plan."""
        if status not in {"approved", "timeout_applied"}:
            return request
        if request.status != "pending":
            return request

        source_state = self._runtime_confirmation_source_state(request)
        if source_state != "":
            return resolve_runtime_request(
                request,
                status="cancelled",
            )

        if status == "approved":
            apply_source = resident_response_step_source(request.request_id)
        else:
            apply_source = timeout_step_source(request.request_id)

        plan = self._dispatch_apply_filter(
            ApplyPlan(
                steps=[dataclass_replace(step, source=apply_source) for step in request.apply_steps]
            ),
            self._snapshot,
        )
        dependency_result = evaluate_step_dependencies(plan.steps)
        executable_steps = [step for step in dependency_result.steps if not step.blocked_by]
        blocked_reasons: dict[str, int] = {}
        for step in dependency_result.steps:
            if step.blocked_by:
                blocked_reason = self._runtime_confirmation_blocked_reason(step.blocked_by)
                blocked_reasons[blocked_reason] = blocked_reasons.get(blocked_reason, 0) + 1

        apply_result = RuntimeApplyResult(
            applied_steps=len(executable_steps),
            blocked_steps=sum(blocked_reasons.values()),
            skipped_steps=dependency_result.skipped_steps,
            blocked_reasons=blocked_reasons,
            skipped_reasons=dict(dependency_result.skipped_reasons),
        )
        if executable_steps:
            await self._execute_apply_plan(ApplyPlan(steps=executable_steps))
        self._observability.record_runtime_confirmation_apply(
            reaction_id=request.reaction_id,
            request_id=request.request_id,
            status=status,
            apply_steps=dependency_result.steps,
            applied_steps=apply_result.applied_steps,
            blocked_reasons=dict(apply_result.blocked_reasons),
            skipped_reasons=dict(apply_result.skipped_reasons),
        )

        return fail_if_zero_applied(
            request,
            status=status,
            apply_result=apply_result,
            failure_reason=FAILURE_ALL_STEPS_BLOCKED,
        )

    @staticmethod
    def _runtime_confirmation_blocked_reason(blocked_by: str) -> str:
        """Normalize apply blockers into runtime-confirmation result reasons."""
        reason = str(blocked_by or "").strip()
        if reason.startswith("manual_hold:"):
            return FAILURE_MANUAL_HOLD_ACTIVE
        return reason

    def _runtime_confirmation_source_state(self, request: RuntimeActionRequest) -> str:
        """Return an empty string when the source reaction still exists and is enabled."""
        if not request.reaction_id:
            return ""
        if request.reaction_id in self._muted_reactions:
            return "reaction_disabled"
        if not any(reaction.reaction_id == request.reaction_id for reaction in self._reactions):
            return "reaction_disabled"
        return ""

    def _lighting_room_maps(self) -> dict[str, dict[str, Any]]:
        options = dict(self._entry.options)
        mappings: dict[str, dict[str, Any]] = {}
        for room_map in options.get(OPT_LIGHTING_ROOMS, []):
            room_id = room_map.get("room_id")
            if room_id:
                mappings[str(room_id)] = dict(room_map)
        return mappings

    def _room_configs(self) -> dict[str, dict[str, Any]]:
        options = dict(self._entry.options)
        configs: dict[str, dict[str, Any]] = {}
        for room in options.get(OPT_ROOMS, []):
            room_id = room.get("room_id")
            if room_id:
                configs[str(room_id)] = dict(room)
        return configs

    def _current_context_signals(self, options: dict[str, Any]) -> dict[str, str]:
        learning = dict(options.get("learning", {}) or {})
        raw_entities: list[str] = []
        room_configs = options.get(OPT_ROOMS, [])
        if isinstance(room_configs, list):
            for room in room_configs:
                if not isinstance(room, dict):
                    continue
                for raw_signal in list(room.get("learning_sources") or []):
                    if not isinstance(raw_signal, dict):
                        continue
                    entity_id = str(raw_signal.get("entity_id") or "").strip()
                    if entity_id:
                        raw_entities.append(entity_id)
        for entity_id in list(learning.get("context_signal_entities") or []):
            clean = str(entity_id or "").strip()
            if clean:
                raw_entities.append(clean)

        deduped: set[str] = set()
        raw_snapshot: dict[str, str] = {}
        for entity_id in raw_entities:
            if entity_id in deduped:
                continue
            deduped.add(entity_id)
            state = self._hass.states.get(entity_id)
            if state is None:
                continue
            raw_snapshot[entity_id] = str(state.state or "")
        return canonicalize_context_snapshot(raw_snapshot)

    def _queue_event(self, event: HeimaEvent) -> None:
        self._events_domain.queue_event(event)

    def _queue_house_state_changed_event(
        self, *, previous: str | None, current: str, reason: str
    ) -> None:
        self._events_domain.queue_house_state_changed_event(
            previous=previous, current=current, reason=reason
        )

    def _sync_event_sensors(self) -> None:
        self._events_domain.sync_event_sensors(self._state)

    def _sync_reactions_sensor(self) -> None:
        """Publish current reaction state to the heima_reactions_active sensor.

        Keep the sensor state compact to avoid HA's 255-char state limit.
        Detailed reaction payload lives in sensor attributes.
        """
        payload: dict[str, Any] = {}
        for reaction in self._reactions:
            rid = reaction.reaction_id
            diag = reaction.diagnostics()
            provenance = self._configured_reaction_metadata(rid)
            payload[rid] = {
                "muted": rid in self._muted_reactions,
                "fire_count": diag.get("fire_count", 0),
                "suppressed_count": diag.get("suppressed_count", 0),
                "last_fired_ts": diag.get("last_fired_ts"),
                **{
                    key: value
                    for key, value in diag.items()
                    if key not in {"fire_count", "suppressed_count", "last_fired_ts"}
                },
                **provenance,
            }
        self._state.set_sensor("heima_reactions_active", len(payload))
        self._state.set_sensor_attributes(
            "heima_reactions_active",
            {
                "reactions": payload,
                "total": len(payload),
                "muted_total": sum(
                    1 for reaction_id in payload if reaction_id in self._muted_reactions
                ),
            },
        )

    def _configured_reaction_metadata(self, reaction_id: str) -> dict[str, Any]:
        configured = dict(dict(self._entry.options).get(OPT_REACTIONS, {}).get("configured", {}))
        cfg = configured.get(reaction_id)
        if not isinstance(cfg, dict):
            return {}
        keys = (
            "reaction_type",
            "origin",
            "author_kind",
            "source_request",
            "source_template_id",
            "source_proposal_id",
            "source_proposal_identity_key",
            "created_at",
            "last_tuned_at",
            "last_tuning_proposal_id",
            "last_tuning_origin",
            "last_tuning_followup_kind",
        )
        return {key: cfg[key] for key in keys if key in cfg and cfg[key] not in ("", [])}

    def _lighting_apply_mode(self) -> str:
        mode = str(
            dict(self._entry.options).get(OPT_LIGHTING_APPLY_MODE, DEFAULT_LIGHTING_APPLY_MODE)
        )
        if mode not in {"scene", "delegate"}:
            return DEFAULT_LIGHTING_APPLY_MODE
        return mode

    def _should_apply_lighting_domain_steps(self) -> bool:
        """Return whether Heima-owned lighting-domain steps should execute directly."""
        return self._lighting_apply_mode() == "scene"

    async def _emit_lighting_hold_events(self) -> None:
        await self._lighting_domain.emit_hold_events(
            room_maps=self._lighting_room_maps(),
            state=self._state,
            events=self._events_domain,
        )

    def _compute_group_presence(
        self,
        sources: list[str],
        required: int,
        *,
        strategy: str = "quorum",
        weight_threshold: Any = None,
        source_weights: Any = None,
        trace_key: str | None = None,
    ) -> tuple[Any, int]:
        """Backward-compat wrapper delegating to PeopleDomain using current normalizer."""
        # Sync the normalizer so test replacements of engine._normalizer are respected
        self._people_domain._normalizer = self._normalizer
        return self._people_domain._compute_group_presence(
            sources,
            required,
            strategy=strategy,
            weight_threshold=weight_threshold,
            source_weights=source_weights,
            trace_key=trace_key,
        )

    async def _emit_queued_events(self) -> None:
        await self._events_domain.async_emit_queued_events(
            notifications_config=self._notifications_config(),
            state=self._state,
        )

    async def _emit_event_obj(self, event: HeimaEvent) -> bool:
        return await self._events_domain.async_emit_event_obj(
            event, notifications_config=self._notifications_config()
        )

    def _notifications_config(self) -> dict[str, Any]:
        return dict(dict(self._entry.options).get(OPT_NOTIFICATIONS, {}))

    def _occupancy_mismatch_config(self) -> dict[str, Any]:
        cfg = self._notifications_config()
        policy = str(cfg.get("occupancy_mismatch_policy", DEFAULT_OCCUPANCY_MISMATCH_POLICY))
        if policy not in {"off", "smart", "strict"}:
            policy = DEFAULT_OCCUPANCY_MISMATCH_POLICY
        return {
            "policy": policy,
            "min_derived_rooms": int(
                cfg.get(
                    "occupancy_mismatch_min_derived_rooms",
                    DEFAULT_OCCUPANCY_MISMATCH_MIN_DERIVED_ROOMS,
                )
            ),
            "persist_s": int(
                cfg.get("occupancy_mismatch_persist_s", DEFAULT_OCCUPANCY_MISMATCH_PERSIST_S)
            ),
        }

    def _collect_config_issues(self, options: dict[str, Any]) -> list[str]:
        issues: list[str] = []

        heating_cfg = options.get(OPT_HEATING, {})
        if heating_cfg:
            apply_mode = str(heating_cfg.get("apply_mode", "") or "")
            climate_entity = str(heating_cfg.get("climate_entity", "") or "").strip()
            if apply_mode == "set_temperature":
                if not climate_entity:
                    issues.append(
                        "heating: apply_mode is set_temperature but climate_entity is not configured"
                    )
                elif self._hass.states.get(climate_entity) is None:
                    issues.append(f"heating: climate_entity '{climate_entity}' not found in HA")

        security_cfg = options.get(OPT_SECURITY, {})
        if security_cfg.get("enabled"):
            entity_id = str(security_cfg.get("security_state_entity", "") or "").strip()
            if not entity_id:
                issues.append("security: enabled but security_state_entity is not configured")
            elif self._hass.states.get(entity_id) is None:
                issues.append(f"security: security_state_entity '{entity_id}' not found in HA")
        if isinstance(security_cfg, dict):
            raw_camera_sources = security_cfg.get("camera_evidence_sources", [])
            if isinstance(raw_camera_sources, dict):
                raw_camera_items: list[tuple[Any, Any]] = list(raw_camera_sources.items())
            elif isinstance(raw_camera_sources, list | tuple):
                raw_camera_items = list(enumerate(raw_camera_sources))
            else:
                raw_camera_items = []
            for idx, raw_source in raw_camera_items:
                if not isinstance(raw_source, dict):
                    issues.append(f"security: camera_evidence_sources[{idx}] is not an object")
                    continue
                if not bool(raw_source.get("enabled", True)):
                    continue
                source_id = str(raw_source.get("id") or "").strip()
                role = str(raw_source.get("role") or "").strip()
                source_label = f" ('{source_id}')" if source_id else ""
                if not source_id:
                    issues.append(f"security: camera_evidence_sources[{idx}] missing id")
                if not role:
                    issues.append(
                        f"security: camera_evidence_sources[{idx}]{source_label} missing role"
                    )
                entity_fields = (
                    "motion_entity",
                    "person_entity",
                    "vehicle_entity",
                    "contact_entity",
                )
                if not any(str(raw_source.get(field) or "").strip() for field in entity_fields):
                    issues.append(
                        f"security: camera_evidence_sources[{idx}]{source_label} has no bound entities"
                    )
                for field in entity_fields:
                    entity_id = str(raw_source.get(field) or "").strip()
                    if entity_id and self._hass.states.get(entity_id) is None:
                        issues.append(
                            f"security: camera_evidence_sources[{idx}]{source_label} "
                            f"{field} '{entity_id}' not found in HA"
                        )

        return issues

    def _check_and_queue_config_issues(self, options: dict[str, Any]) -> None:
        issues = self._collect_config_issues(options)
        fingerprint = "|".join(sorted(issues))
        if fingerprint == self._last_config_issues_fingerprint:
            return
        self._last_config_issues_fingerprint = fingerprint
        if not issues:
            return
        self._events_domain.queue_event(
            HeimaEvent(
                type="system.config_invalid",
                key="system.config_invalid",
                severity="warning",
                title="Heima configuration issue",
                message=f"{len(issues)} configuration issue(s) detected.",
                context={"issues": issues},
            )
        )

    # Backward-compat class-level alias for tests that reference the static method on HeimaEngine
    _heating_vacation_recheck_delay_s = staticmethod(
        HeatingDomain._heating_vacation_recheck_delay_s
    )

    def _compute_house_signal(self, trace_key: str, entity_ids: list[str]) -> bool:
        """Backward-compat wrapper delegating to HouseStateDomain."""
        self._house_state_domain._normalizer = self._normalizer
        return self._house_state_domain._compute_house_signal(trace_key, entity_ids)

    def _is_entity_home(self, entity_id: str | None) -> bool:
        return self._normalizer.presence(entity_id).state == "on"

    def _is_presence_on(self, entity_id: str | None) -> bool:
        return self._normalizer.presence(entity_id).state == "on"

    def _is_on_any(self, entity_ids: list[str]) -> bool:
        return any(
            self._normalizer.boolean_signal(entity_id).state == "on" for entity_id in entity_ids
        )

    def _apply_snapshot_to_canonical_state(self, snapshot: DecisionSnapshot) -> None:
        for zone_id in list(snapshot.lighting_intents.keys()):
            key = f"heima_occ_zone_{zone_id}"
            zone_rooms = self._zone_rooms(zone_id)
            zone_is_on = any(room in snapshot.occupied_rooms for room in zone_rooms)
            if key in self._state.binary_sensors:
                self._state.set_binary(key, zone_is_on)

    def _zone_rooms(self, zone_id: str) -> list[str]:
        options = dict(self._entry.options)
        for zone in options.get(OPT_LIGHTING_ZONES, []):
            if zone.get("zone_id") == zone_id:
                return list(zone.get("rooms", []))
        return []

    def _room_occupancy_mode(self, room_cfg: dict[str, Any]) -> str:
        mode = str(room_cfg.get("occupancy_mode", "derived") or "derived")
        return mode if mode in {"derived", "none"} else "derived"

    def diagnostics(self) -> dict[str, Any]:
        security_camera_evidence_provider = getattr(
            self, "_security_camera_evidence_provider", None
        )
        return {
            "snapshot": self._snapshot.as_dict(),
            "active_constraints": sorted(self._active_constraints),
            "apply_plan": {
                "plan_id": self._apply_plan.plan_id,
                "steps": [
                    {
                        "domain": step.domain,
                        "target": step.target,
                        "action": step.action,
                        "params": dict(step.params),
                        "reason": step.reason,
                        "blocked_by": step.blocked_by,
                        "recovery_policy": step.recovery_policy,
                    }
                    for step in self._apply_plan.steps
                ],
            },
            "calendar": self._calendar_domain.diagnostics(),
            "lighting": self._lighting_domain.diagnostics(),
            "heating": self._heating_domain.diagnostics(),
            "security_camera_evidence": (
                security_camera_evidence_provider.diagnostics()
                if security_camera_evidence_provider is not None
                else {}
            ),
            "security": self._security_domain.diagnostics(),
            "house_state": self._house_state_domain.diagnostics(),
            "presence": self._people_domain.diagnostics(),
            "occupancy": self._occupancy_domain.diagnostics(),
            "events": self._events_domain.diagnostics(),
            "recovery": (
                recovery_manager.diagnostics()
                if (recovery_manager := getattr(self, "_recovery_manager", None)) is not None
                else RecoveryManager().diagnostics()
            ),
            "runtime_context": dict(getattr(self, "_runtime_context", {})),
            "runtime_checkpoint": (
                runtime_checkpoint_store.diagnostics()
                if (runtime_checkpoint_store := getattr(self, "_runtime_checkpoint_store", None))
                is not None
                else {
                    "storage_key": RuntimeCheckpointStore.STORAGE_KEY,
                    "loaded": False,
                    "entry_count": 0,
                    "load_errors": 0,
                    "checkpoints": {},
                }
            ),
            "runtime_checkpoint_status": {
                "pending_write_reason": getattr(self, "_pending_runtime_checkpoint_reason", None),
                "write_job_id": _RUNTIME_CHECKPOINT_WRITE_JOB_ID,
                "degraded_timeout_job_id": _RECOVERY_DEGRADED_TIMEOUT_JOB_ID,
            },
            "normalization": self._normalizer.diagnostics(),
            "learning_modules": [
                module.diagnostics() for module in getattr(self, "_learning_modules", [])
            ],
            "inference_signals": self._signal_bucket_diagnostics(),
            "outcome_tracker": (
                outcome_tracker.diagnostics()
                if (outcome_tracker := getattr(self, "_outcome_tracker", None)) is not None
                else {}
            ),
            "invariants": {
                "active_check_ids": sorted(self.active_invariant_check_ids()),
                "unresolved_check_ids": sorted(self.unresolved_invariant_check_ids()),
            },
            "manual_hold": (
                manual_hold_manager.diagnostics()
                if (manual_hold_manager := getattr(self, "_manual_hold_manager", None)) is not None
                else ManualHoldManager().diagnostics()
            ),
            "observability": (
                observability.diagnostics()
                if (observability := getattr(self, "_observability", None)) is not None
                else RuntimeObservabilityBuffer(event_limit=1, trace_limit=1).diagnostics()
            ),
            "behaviors": {b.behavior_id: b.diagnostics() for b in self._behaviors},
            "reactions": {r.reaction_id: r.diagnostics() for r in self._reactions},
            "reaction_execution_policies": self._reaction_execution_policy_diagnostics(),
            "muted_reactions": sorted(self._muted_reactions),
        }

    def _signal_bucket_diagnostics(self) -> dict[str, Any]:
        """Return last routed inference signal summary for diagnostics."""
        diagnostics: dict[str, Any] = {}
        for signal_type, signals in getattr(self, "_last_signal_buckets", {}).items():
            diagnostics[signal_type.__name__] = {
                "count": len(signals),
                "sources": sorted({signal.source_id for signal in signals}),
            }
        return diagnostics


def _string_list(value: Any) -> list[str]:
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    if isinstance(value, list | tuple | set):
        return [str(item).strip() for item in value if str(item).strip()]
    return []


def _add_entity_id(target: set[str], value: Any) -> None:
    entity_id = str(value or "").strip()
    if _looks_like_entity_id(entity_id):
        target.add(entity_id)


def _entity_ids_from_value(value: Any) -> list[str]:
    found: set[str] = set()
    if isinstance(value, str):
        if _looks_like_entity_id(value.strip()):
            found.add(value.strip())
    elif isinstance(value, dict):
        for item in value.values():
            found.update(_entity_ids_from_value(item))
    elif isinstance(value, list | tuple | set):
        for item in value:
            found.update(_entity_ids_from_value(item))
    return sorted(found)


def _camera_evidence_source_items(security: dict[str, Any]) -> list[dict[str, Any]]:
    sources = security.get("camera_evidence_sources", [])
    if isinstance(sources, dict):
        return [dict(source) for source in sources.values() if isinstance(source, dict)]
    if isinstance(sources, list | tuple):
        return [dict(source) for source in sources if isinstance(source, dict)]
    return []


def _looks_like_entity_id(value: str) -> bool:
    domain, sep, object_id = value.partition(".")
    if not sep or not domain or not object_id:
        return False
    if any(char.isspace() for char in value):
        return False
    return domain.replace("_", "").isalnum() and "/" not in object_id
