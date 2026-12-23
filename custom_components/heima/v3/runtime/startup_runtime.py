"""Durable startup, composition and governance state shared by HA owners."""

import asyncio
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from hashlib import sha256
from sqlite3 import Connection
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.configuration_reconciliation import ConfigurationReconciliationOccurrence
from ..contracts.generations import ComposedGenerationManifest
from ..contracts.instants import EvidenceInstant, format_instant
from ..contracts.recovery_view import RecoveryTargetSnapshot
from ..storage.composed_generation_writer import ComposedGenerationWriter
from ..storage.decode_layer2_inventory import decode_layer2_inventory
from ..storage.layer2_definition_archive import read_layer2_definition_archive
from ..storage.queued_fact_codec import FactValueDecoder, LatestStateHeader
from ..storage.read_composed_generation import (
    StoredLayerDefinition,
    UnvalidatedComposition,
)
from ..storage.restage_supported_layer2_archive import (
    decode_supported_layer2_definitions,
)
from ..storage.sqlite_clean_shutdown import (
    CleanCycleMarker,
    ConsumedCleanCycle,
    restore_clean_cycle_snapshot,
)
from ..storage.sqlite_composed_generation import (
    ComposedGenerationWrite,
    ConfirmedComposedGenerationWrite,
    SystemComposedGenerationWrite,
)
from ..storage.sqlite_reaction_governance import (
    RetainedReactionRoots,
    WriteConsentAuthority,
    WriteReactionAuthority,
    append_guard_profile_successors,
    append_initial_reactions,
    append_reaction_successors,
    disable_removed_reactions,
    reaction_configuration_generation_id,
    read_current_reaction_authorities,
    read_retained_reaction_roots,
)
from ..storage.sqlite_recovery_checkpoint import (
    StoredCriticalCheckpointEntries,
    invalidate_recovery_targets_for_generation,
)
from ..storage.startup_interruption_gate import StartupInterruptionGate
from ..storage.writer_host import SQLiteWriterHost, TransactionResult
from .actuator_staging import INITIAL_CORE_CHANNEL_BINDINGS
from .change_set_preview import ChangeSetPreview, stage_change_set_preview
from .clock import CycleClock
from .composed_impact import validate_composed_impact_confirmation
from .configuration_reconciliation import build_configuration_reconciliation_occurrence
from .core_formula_bootstrap import (
    build_initial_core_unit_registry,
    stage_core_registry_candidate,
)
from .declared_context_staging import GuestStayDefaults
from .ha_inventory_snapshot import HaInventorySnapshot, ReconciliationHold
from .intake_evidence import CompleteIntakeEvidence
from .layer2_definition_json import encode_layer2_definition
from .layer5_invalidations import layer5_invalidations
from .previous_cycle import PreviousCycleOwner
from .queue_loss import GlobalQueueLoss
from .reaction_authority import (
    ConsentAuthorityRequest,
    FrozenReactionAuthorityView,
    GovernanceCommandResult,
    ReactionAuthorityRequest,
    ReactionAuthorityState,
    ReactionIdentity,
    freeze_reaction_authority,
)
from .recovery_confirmation import PendingRecoveryTransition
from .registry_candidate import RegistryDefinitions, RegistryHASnapshot
from .room_staging import stage_rooms
from .routine_decision import load_routine_plans
from .staging_error import StagingFailure, StaleChangeSetBase
from .successor_change_set import consent_authority_person_failure

_LOGGER = logging.getLogger(__name__)
AUTHORITY_RELOAD_RETRY_SECONDS = 5


class SystemCompositionWriteFailure(RuntimeError):
    """The system candidate staged, but its durable write did not commit."""


def _reaction_invalidation_hooks(
    manifest: ComposedGenerationManifest, reaction_ids: frozenset[str]
) -> tuple[Callable[[Connection], None], ...]:
    if not reaction_ids:
        return ()
    return (lambda connection: disable_removed_reactions(connection, manifest, reaction_ids),)


@dataclass(frozen=True, slots=True)
class RecoveryBootstrapSnapshot:
    """Untrusted durable trace to validate against the staged active generation."""

    critical: StoredCriticalCheckpointEntries | None
    targets: tuple[RecoveryTargetSnapshot, ...]
    confirmations: tuple[PendingRecoveryTransition, ...]


@dataclass(frozen=True, slots=True)
class PanelGovernanceSnapshot:
    active: ChangeSetPreview | None
    heads: tuple[tuple[ReactionIdentity, ReactionAuthorityState], ...]
    modes: FrozenReactionAuthorityView | None
    authority_generation_id: str | None
    authority_person_ids: tuple[str, ...]


class StartupRuntimeCore:
    """Own one serialized writer and its matched startup opening on the HA loop.

    No intake or historical read is exposed until later cycle ownership exists.
    Closing this object only releases the worker; it cannot claim an orderly
    observation stop without a proved producer drain.
    """

    def __init__(
        self,
        host: SQLiteWriterHost,
        gate: StartupInterruptionGate,
        stored_composition: UnvalidatedComposition | None,
        durable_clock_floor: EvidenceInstant | None,
        durable_cycle_id_floor: int,
        open_global_epoch: tuple[str, GlobalQueueLoss] | None,
        latest_global_epoch: tuple[str, GlobalQueueLoss] | None,
        current_baseline_identity_keys: frozenset[tuple[str, str]],
        consent_authority_person_ids: tuple[str, ...],
        latest_state_headers: tuple[LatestStateHeader, ...],
        current_invalidated: frozenset[str] | None = None,
        consent_authority_generation_id: str | None = None,
    ) -> None:
        self._host = host
        self._gate = gate
        self._stored_composition = stored_composition
        self._durable_clock_floor = durable_clock_floor
        self._durable_cycle_id_floor = durable_cycle_id_floor
        self._open_global_epoch = open_global_epoch
        self._latest_global_epoch = latest_global_epoch
        self._current_baseline_identity_keys = current_baseline_identity_keys
        self._consent_authority_person_ids = consent_authority_person_ids
        self._consent_authority_generation_id = consent_authority_generation_id
        self._latest_state_headers = latest_state_headers
        self._current_invalidated = current_invalidated or frozenset()
        self._reaction_authorities: (
            tuple[tuple[ReactionIdentity, ReactionAuthorityState], ...] | None
        ) = None
        self._reaction_authority_revision = 0
        self._reaction_authority_dirty = False
        self._authority_reload_task: asyncio.Task[None] | None = None
        self._closing = False
        self._cycle_clock = CycleClock(durable_clock_floor)
        self._prehydration_attempted = False
        self._closing_intake: CompleteIntakeEvidence | None = None
        self._closure_failed = False
        self._composition_writer = ComposedGenerationWriter(host)
        self._composition_lock = asyncio.Lock()
        self._active_composition: ChangeSetPreview | None = None
        self._restage_mismatches: tuple[tuple[str, str], ...] = ()
        self._first_start_operation: (
            tuple[str, str, str, str | None, ComposedGenerationManifest] | None
        ) = None
        self._successor_operations: dict[
            str, tuple[str, str, str | None, ComposedGenerationManifest]
        ] = {}
        self._active_listener: Callable[[ChangeSetPreview], None] | None = None
        self._reconciliation_listener: (
            Callable[[ConfigurationReconciliationOccurrence], None] | None
        ) = None
        self._authority_listeners: set[Callable[[], None]] = set()

    @property
    def process_interruption_closed(self) -> bool:
        """One process gap per process; a replacement cycle owner must not reopen it."""
        return self._gate.closed

    @property
    def writer_host(self) -> SQLiteWriterHost:
        """The sole serialized writer shared with the active cycle owner."""
        return self._host

    def listen_active_composition(self, listener: Callable[[ChangeSetPreview], None]) -> None:
        """Deliver the installed pointer to the HA cycle owner on this loop."""
        self._active_listener = listener
        if self._active_composition is not None:
            listener(self._active_composition)

    def listen_configuration_reconciliation(
        self, listener: Callable[[ConfigurationReconciliationOccurrence], None]
    ) -> None:
        self._reconciliation_listener = listener

    def _publish_reconciliation(self, occurrence: ConfigurationReconciliationOccurrence) -> None:
        if self._reconciliation_listener is not None:
            self._reconciliation_listener(occurrence)

    def listen_reaction_authority(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Wake active owners after a committed authority transition."""
        self._authority_listeners.add(listener)
        return lambda: self._authority_listeners.discard(listener)

    def _publish_active(self, preview: ChangeSetPreview) -> None:
        self._active_composition = preview
        self._current_invalidated = preview.current_invalidated
        if self._active_listener is not None:
            self._active_listener(preview)

    @property
    def stored_composition(self) -> UnvalidatedComposition | None:
        """Persistence snapshot only; callers must stage all layers before activation."""
        return self._stored_composition

    @property
    def current_invalidated(self) -> frozenset[str]:
        return self._current_invalidated

    @property
    def restage_mismatch(self) -> bool:
        return bool(self._restage_mismatches)

    @property
    def active_composition(self) -> ChangeSetPreview | None:
        """Only the fully staged and durably committed in-memory pointer."""
        return self._active_composition

    async def retained_reaction_roots(self) -> RetainedReactionRoots:
        """Read authoritative durable root identities for one staging attempt."""
        async with self._host.exclusive():
            attempt = self._host.dispatch(
                "retained_reaction_roots",
                lambda connection: TransactionResult(
                    read_retained_reaction_roots(connection), False
                ),
                write_pending=False,
            )
            try:
                completion = await self._host.wait(attempt)
            except BaseException:
                completion = await self._host.wait(attempt)
                self._host.settle(attempt, completion, retained=False)
                raise
            self._host.settle(attempt, completion, retained=False)
            if completion.error is not None or completion.value is None:
                raise RuntimeError("Retained Reaction root read failed") from completion.error
            return completion.value

    def replay_successor(
        self, operation_id: str, fingerprint: str, actor_ref: str, reviewed: str | None
    ) -> ComposedGenerationManifest | None:
        previous = self._successor_operations.get(operation_id)
        if previous is None:
            return None
        if previous[:3] != (fingerprint, actor_ref, reviewed):
            raise ValueError("Operation id was already used for another request")
        return previous[3]

    async def commit_successor(
        self,
        preview: ChangeSetPreview,
        *,
        base_composed_generation_id: str,
        actor_ref: str,
        operation_id: str,
        change_set_fingerprint: str,
        reviewed_fingerprint: str | None,
    ) -> ComposedGenerationManifest:
        """Commit a staged successor atomically against the exact active base."""
        async with self._host.exclusive():
            if not actor_ref or not operation_id:
                raise ValueError("Apply needs an authenticated actor and operation id")
            async with self._composition_lock:
                if self._restage_mismatches:
                    raise ValueError(
                        "Stored composition restage mismatch blocks configuration commit"
                    )
                replay = self.replay_successor(
                    operation_id,
                    change_set_fingerprint,
                    actor_ref,
                    reviewed_fingerprint,
                )
                if replay is not None:
                    return replay
                active = self._active_composition
                if (
                    active is None
                    or active.producers.manifest.composed_generation_id
                    != base_composed_generation_id
                    or preview.impact.base_composed_generation_id != base_composed_generation_id
                ):
                    raise ValueError("Composed generation base is no longer active")
                validate_composed_impact_confirmation(
                    base_composed_generation_id, preview.impact, reviewed_fingerprint
                )
                current_persons = {
                    person.ha_person_id: person for person in active.registry.persons.persons
                }
                proposed_persons = {
                    person.ha_person_id: person for person in preview.registry.persons.persons
                }
                for person_id in self._consent_authority_person_ids:
                    previous = current_persons.get(person_id)
                    if previous is None:
                        continue
                    failure = consent_authority_person_failure(
                        previous, proposed_persons.get(person_id)
                    )
                    if failure is not None:
                        raise failure.bind("layer2", "person", person_id)
                manifest = ComposedGenerationManifest(
                    "composed-" + sha256(canonical_json_bytes(operation_id)).hexdigest(),
                    base_composed_generation_id,
                    tuple(record.ref for record in preview.records),
                    preview.impact.fingerprint,
                    preview.producers.manifest.invalidated_dependents,
                    actor_ref,
                    format_instant(datetime.now(UTC)),
                )
                committed = stage_change_set_preview(
                    preview.registry,
                    manifest=manifest,
                    stored_layer5=cast(StoredLayerDefinition, active.records[3]),
                    active=active,
                    layer5_edits=preview.layer5_edits,
                    layer6_edits=preview.layer6_edits,
                    notify_services=preview.notify_services,
                    labels=preview.labels,
                    retained_roots=preview.retained_roots,
                )
                added_ids = frozenset(
                    (cast(str, edit["object_kind"]), cast(str, edit["object_id"]))
                    for edit in preview.layer5_edits
                    if edit.get("operation") == "add"
                )
                readded_ids = frozenset(
                    [("reaction", item) for item in preview.readded_reaction_ids]
                    + [("guard_profile", item) for item in preview.readded_guard_profile_ids]
                )
                replaced_reactions = preview.replaced_reaction_ids | preview.readded_reaction_ids
                successor_profiles = (
                    preview.replaced_guard_profile_ids | preview.readded_guard_profile_ids
                )
                removed_reactions = preview.removed_reaction_ids
                newly_invalidated = layer5_invalidations(
                    preview.current_invalidated - active.current_invalidated
                ).reactions
                operation = ConfirmedComposedGenerationWrite(
                    ComposedGenerationWrite(
                        manifest,
                        committed.records,
                        (
                            lambda connection: invalidate_recovery_targets_for_generation(
                                connection,
                                dict(committed.registry.recovery.active_channels),
                            ),
                        )
                        + (
                            (
                                lambda connection: append_initial_reactions(
                                    connection,
                                    manifest,
                                    committed.records[3],
                                    added_ids=added_ids,
                                    readded_ids=readded_ids,
                                ),
                            )
                            if added_ids
                            else ()
                        )
                        + (
                            (
                                lambda connection: append_reaction_successors(
                                    connection,
                                    manifest,
                                    committed.records[3],
                                    replaced_reactions,
                                ),
                            )
                            if replaced_reactions
                            else ()
                        )
                        + (
                            (
                                lambda connection: append_guard_profile_successors(
                                    connection,
                                    manifest,
                                    committed.records[3],
                                    successor_profiles,
                                ),
                            )
                            if successor_profiles
                            else ()
                        )
                        + _reaction_invalidation_hooks(
                            manifest, removed_reactions | newly_invalidated
                        ),
                    ),
                    committed.impact,
                    reviewed_fingerprint,
                )
                attempt = self._composition_writer.dispatch(operation)
                try:
                    completion = await self._host.wait(attempt)
                except BaseException:
                    completion = await self._host.wait(attempt)
                    self._composition_writer.settle(attempt, completion, retained=False)
                    if completion.error is not None:
                        self._composition_writer.abandon_failed()
                    if completion.error is None:
                        reload_error = await self._reload_after_commit()
                        self._publish_active(committed)
                        self._successor_operations[operation_id] = (
                            change_set_fingerprint,
                            actor_ref,
                            reviewed_fingerprint,
                            manifest,
                        )
                        if reload_error is not None:
                            raise reload_error
                    raise
                self._composition_writer.settle(attempt, completion, retained=False)
                if completion.error is not None:
                    self._composition_writer.abandon_failed()
                    raise RuntimeError(
                        "V3 successor composed generation commit failed"
                    ) from completion.error
                reload_error = await self._reload_after_commit()
                self._publish_active(committed)
                self._successor_operations[operation_id] = (
                    change_set_fingerprint,
                    actor_ref,
                    reviewed_fingerprint,
                    manifest,
                )
                if reload_error is not None:
                    raise reload_error
                return manifest

    async def commit_system_reconciliation(
        self,
        inventory: HaInventorySnapshot,
        ha_snapshot: RegistryHASnapshot,
        *,
        base_composed_generation_id: str | None,
        operation_id: str,
    ) -> ComposedGenerationManifest | None:
        """Stage and commit one inventory reconciliation at the active boundary."""
        async with self._host.exclusive():  # noqa: SIM117 - keep writer and state leases separate
            async with self._composition_lock:
                if self._restage_mismatches:
                    raise ValueError(
                        "Stored composition restage mismatch blocks configuration commit"
                    )
                active = self._active_composition
                active_id = (
                    active.producers.manifest.composed_generation_id if active is not None else None
                )
                if (
                    active_id != base_composed_generation_id
                    or active is None
                    and self._stored_composition is not None
                ):
                    raise StaleChangeSetBase()
                if not operation_id:
                    raise ValueError("System reconciliation needs an operation id")
                if active is None:
                    definitions = RegistryDefinitions(
                        (),
                        (),
                        (),
                        (),
                        (),
                        (),
                        (),
                        (),
                        (),
                        GuestStayDefaults(()),
                        inventory_snapshot=inventory,
                    )
                else:
                    archive = read_layer2_definition_archive(
                        cast(StoredLayerDefinition, active.records[0])
                    )
                    definitions = replace(
                        decode_supported_layer2_definitions(
                            archive,
                            ha_snapshot,
                            unit_registry=build_initial_core_unit_registry(),
                        ),
                        inventory_snapshot=inventory,
                    )
                active_rooms = {} if active is None else active.registry.rooms.by_id
                unheld = stage_rooms(
                    definitions.rooms,
                    inventory=inventory,
                    answers=definitions.derivation_answers,
                    exclusions=definitions.derivation_exclusions,
                )
                derived_rooms = unheld.by_id
                holds = {hold.object_id: hold for hold in definitions.reconciliation_holds}
                for room_id, hold in tuple(holds.items()):
                    derived = derived_rooms.get(room_id)
                    definition = (
                        None if derived is None else encode_layer2_definition("room", derived)
                    )
                    if definition == hold.held_definition:
                        del holds[room_id]
                changed_ids = []
                for room_id in sorted(set(active_rooms) | set(derived_rooms)):
                    if room_id in holds:
                        continue
                    if active_rooms.get(room_id) != derived_rooms.get(room_id):
                        changed_ids.append(room_id)
                changed = tuple(sorted(changed_ids))

                def stage_with_holds(candidate_holds):
                    candidate_definitions = replace(
                        definitions,
                        reconciliation_holds=tuple(
                            candidate_holds[key] for key in sorted(candidate_holds)
                        ),
                    )
                    candidate_registry = stage_core_registry_candidate(
                        "layer2-" + sha256(canonical_json_bytes(operation_id)).hexdigest(),
                        candidate_definitions,
                        ha_snapshot,
                        core_channel_bindings=INITIAL_CORE_CHANNEL_BINDINGS,
                        core_unit_registry=build_initial_core_unit_registry(),
                    )
                    candidate_preview = stage_change_set_preview(
                        candidate_registry,
                        labels=active.labels if active is not None else {},
                        active=active,
                        stored_layer5=(
                            cast(StoredLayerDefinition, active.records[3])
                            if active is not None
                            else None
                        ),
                        base_composed_generation_id=base_composed_generation_id,
                        current_invalidated=self._current_invalidated,
                    )
                    return candidate_registry, candidate_preview

                while True:
                    try:
                        registry, preview = stage_with_holds(holds)
                        break
                    except StagingFailure as failure:
                        identity = (
                            failure.owner_layer,
                            failure.object_kind,
                            failure.object_id,
                            failure.field_path,
                            failure.code,
                        )
                        attributed = None
                        for room_id in changed:
                            if room_id in holds:
                                continue
                            previous = active_rooms.get(room_id)
                            trial_hold = ReconciliationHold(
                                "room",
                                room_id,
                                None
                                if previous is None
                                else encode_layer2_definition("room", previous),
                                "staging_error",
                                (),
                            )
                            try:
                                stage_with_holds({**holds, room_id: trial_hold})
                            except StagingFailure as trial_failure:
                                if (
                                    trial_failure.owner_layer,
                                    trial_failure.object_kind,
                                    trial_failure.object_id,
                                    trial_failure.field_path,
                                    trial_failure.code,
                                ) == identity:
                                    continue
                            attributed = trial_hold
                            break
                        if attributed is None:
                            raise
                        holds[attributed.object_id] = attributed
                active_holds = (
                    ()
                    if active is None
                    else decode_layer2_inventory(
                        read_layer2_definition_archive(
                            cast(StoredLayerDefinition, active.records[0])
                        )
                    ).holds
                )
                if registry.rooms.by_id == active_rooms:
                    if tuple(holds[key] for key in sorted(holds)) == active_holds:
                        return None
                manifest = ComposedGenerationManifest(
                    "composed-" + sha256(canonical_json_bytes(operation_id)).hexdigest(),
                    base_composed_generation_id,
                    tuple(record.ref for record in preview.records),
                    preview.impact.fingerprint,
                    preview.producers.manifest.invalidated_dependents,
                    "system",
                    format_instant(datetime.now(UTC)),
                )
                committed = stage_change_set_preview(
                    registry,
                    labels=preview.labels,
                    active=active,
                    manifest=manifest,
                    stored_layer5=(
                        cast(StoredLayerDefinition, active.records[3])
                        if active is not None
                        else None
                    ),
                    current_invalidated=self._current_invalidated,
                )
                occurrence = build_configuration_reconciliation_occurrence(
                    active_rooms,
                    registry.rooms.by_id,
                    active_holds,
                    tuple(holds[key] for key in sorted(holds)),
                    manifest,
                )
                operation = SystemComposedGenerationWrite(
                    ComposedGenerationWrite(
                        manifest,
                        committed.records,
                        (
                            lambda connection: invalidate_recovery_targets_for_generation(
                                connection,
                                dict(committed.registry.recovery.active_channels),
                            ),
                        )
                        + _reaction_invalidation_hooks(
                            manifest,
                            layer5_invalidations(
                                committed.current_invalidated - active.current_invalidated
                            ).reactions
                            if active is not None
                            else frozenset(),
                        ),
                    ),
                    committed.impact,
                )
                attempt = self._composition_writer.dispatch(operation)
                try:
                    completion = await self._host.wait(attempt)
                except BaseException:
                    completion = await self._host.wait(attempt)
                    self._composition_writer.settle(attempt, completion, retained=True)
                    if completion.error is not None:
                        self._composition_writer.abandon_failed()
                    if completion.error is None:
                        reload_error = await self._reload_after_commit()
                        self._publish_active(committed)
                        self._publish_reconciliation(occurrence)
                        if reload_error is not None:
                            raise reload_error
                    raise
                self._composition_writer.settle(attempt, completion, retained=True)
                if completion.error is not None:
                    self._composition_writer.abandon_failed()
                    raise SystemCompositionWriteFailure(
                        "V3 system composition commit failed"
                    ) from completion.error
                reload_error = await self._reload_after_commit()
                self._publish_active(committed)
                self._publish_reconciliation(occurrence)
                if reload_error is not None:
                    raise reload_error
                return manifest

    def install_restaged_composition(self, preview: ChangeSetPreview) -> None:
        """Publish one verified stored image before websocket commands open."""
        stored = self._stored_composition
        if (
            stored is None
            or self._active_composition is not None
            or preview.producers.manifest != stored.manifest
        ):
            raise ValueError("Restaged composition does not match startup manifest")
        self._publish_active(preview)

    def publish_bootstrap_in_memory(
        self, preview: ChangeSetPreview, mismatches: tuple[tuple[str, str], ...]
    ) -> None:
        """Activate the rebuilt image without making a defective plan durable."""
        if self._active_composition is not None or not mismatches:
            raise ValueError("Mismatch bootstrap needs an inactive composition and exclusions")
        self._restage_mismatches = mismatches
        self._publish_active(preview)

    async def commit_bootstrap_upgrade(self, preview: ChangeSetPreview) -> None:
        """Durably install one unreviewed code upgrade from the stored base."""
        async with self._host.exclusive():  # noqa: SIM117 - keep writer and state leases separate
            async with self._composition_lock:
                stored = self._stored_composition
                if stored is None or self._active_composition is not None:
                    raise ValueError("Bootstrap upgrade needs an inactive stored composition")
                manifest = preview.producers.manifest
                if (
                    manifest.previous_composed_generation_id
                    != stored.manifest.composed_generation_id
                ):
                    raise ValueError("Bootstrap upgrade base differs from stored composition")
                invalidated_reactions = layer5_invalidations(
                    manifest.invalidated_dependents
                ).reactions
                operation = SystemComposedGenerationWrite(
                    ComposedGenerationWrite(
                        manifest,
                        preview.records,
                        (
                            lambda connection: invalidate_recovery_targets_for_generation(
                                connection,
                                dict(preview.registry.recovery.active_channels),
                            ),
                        )
                        + (
                            (
                                lambda connection: disable_removed_reactions(
                                    connection, manifest, invalidated_reactions
                                ),
                            )
                            if invalidated_reactions
                            else ()
                        ),
                    ),
                    preview.impact,
                )
                for retry in (False, True):
                    attempt = self._composition_writer.dispatch(operation, retry_failed=retry)
                    try:
                        completion = await self._host.wait(attempt)
                    except BaseException:
                        completion = await self._host.wait(attempt)
                        self._composition_writer.settle(attempt, completion)
                        if completion.error is not None:
                            reload_error = await self._reload_after_commit()
                            self._publish_active(preview)
                            if reload_error is not None:
                                raise reload_error
                        raise
                    self._composition_writer.settle(attempt, completion)
                    if completion.error is None:
                        reload_error = await self._reload_after_commit()
                        self._publish_active(preview)
                        if reload_error is not None:
                            raise reload_error
                        return
                    reload_error = await self._reload_after_commit()
                    self._publish_active(preview)
                    if reload_error is not None:
                        raise reload_error
                raise RuntimeError(
                    "V3 bootstrap composed generation commit failed"
                ) from completion.error

    def replay_first_start(
        self,
        operation_id: str,
        change_set_fingerprint: str,
        actor_ref: str,
        reviewed_fingerprint: str | None,
    ) -> ComposedGenerationManifest | None:
        """Return an exact in-process retry before reading changed HA snapshots."""
        previous = self._first_start_operation
        if previous is None:
            return None
        if previous[0] != operation_id:
            return None
        if previous[:4] != (
            operation_id,
            change_set_fingerprint,
            actor_ref,
            reviewed_fingerprint,
        ):
            raise ValueError("Operation id was already used for another request")
        return previous[4]

    async def commit_first_start(
        self,
        preview: ChangeSetPreview,
        *,
        actor_ref: str,
        operation_id: str,
        change_set_fingerprint: str,
        reviewed_fingerprint: str | None,
    ) -> ComposedGenerationManifest:
        """Commit once through the serialized writer, then install at the idle boundary.

        I1 has no running evaluation cycle yet. The event-loop turn after the
        durable completion is its quiescent configuration boundary.
        """
        async with self._host.exclusive():
            if not actor_ref or not operation_id:
                raise ValueError("Apply needs an authenticated actor and operation id")
            async with self._composition_lock:
                previous = self._first_start_operation
                if previous is not None and previous[:4] == (
                    operation_id,
                    change_set_fingerprint,
                    actor_ref,
                    reviewed_fingerprint,
                ):
                    return previous[4]
                if previous is not None and previous[0] == operation_id:
                    raise ValueError("Operation id was already used for another request")
                if self._stored_composition is not None or self._active_composition is not None:
                    raise ValueError("First-start change set base is no longer active")
                validate_composed_impact_confirmation(None, preview.impact, reviewed_fingerprint)
                manifest = ComposedGenerationManifest(
                    "composed-" + sha256(canonical_json_bytes(operation_id)).hexdigest(),
                    None,
                    tuple(record.ref for record in preview.records),
                    preview.impact.fingerprint,
                    (),
                    actor_ref,
                    format_instant(datetime.now(UTC)),
                )
                committed = stage_change_set_preview(
                    preview.registry,
                    manifest=manifest,
                    layer5_edits=preview.layer5_edits,
                    layer6_edits=preview.layer6_edits,
                    notify_services=preview.notify_services,
                    labels=preview.labels,
                )
                operation = ConfirmedComposedGenerationWrite(
                    ComposedGenerationWrite(
                        manifest,
                        committed.records,
                        (
                            lambda connection: append_initial_reactions(
                                connection, manifest, committed.records[3]
                            ),
                        ),
                    ),
                    committed.impact,
                    reviewed_fingerprint,
                )
                attempt = self._composition_writer.dispatch(operation)
                try:
                    completion = await self._host.wait(attempt)
                except BaseException:
                    completion = await self._host.wait(attempt)
                    self._composition_writer.settle(attempt, completion, retained=False)
                    if completion.error is not None:
                        self._composition_writer.abandon_failed()
                    if completion.error is None:
                        reload_error = await self._reload_after_commit()
                        self._publish_active(committed)
                        self._first_start_operation = (
                            operation_id,
                            change_set_fingerprint,
                            actor_ref,
                            reviewed_fingerprint,
                            manifest,
                        )
                        if reload_error is not None:
                            raise reload_error
                    raise
                self._composition_writer.settle(attempt, completion, retained=False)
                if completion.error is not None:
                    self._composition_writer.abandon_failed()
                    raise RuntimeError("V3 composed generation commit failed") from completion.error
                reload_error = await self._reload_after_commit()
                self._publish_active(committed)
                self._first_start_operation = (
                    operation_id,
                    change_set_fingerprint,
                    actor_ref,
                    reviewed_fingerprint,
                    manifest,
                )
                if reload_error is not None:
                    raise reload_error
                return manifest

    def _resident_links(self) -> tuple[tuple[str, str], ...]:
        active = self._active_composition
        if active is None:
            return ()
        return tuple(
            sorted(
                (person.ha_person_id, person.ha_user_id)
                for person in active.registry.persons.persons
                if person.household_role == "resident" and person.ha_user_id is not None
            )
        )

    async def _governance_write(
        self,
        operation: Callable[[Connection], tuple[GovernanceCommandResult, bool]],
        *,
        consent_authority_person_ids: tuple[str, ...] | None = None,
    ) -> GovernanceCommandResult:
        async with self._host.exclusive():  # noqa: SIM117 - keep writer and state leases separate
            async with self._composition_lock:
                attempt = self._host.dispatch(
                    "reaction_governance",
                    lambda connection: TransactionResult(*operation(connection)),
                    write_pending=True,
                    retry_failed=True,
                )
                try:
                    completion = await self._host.wait(attempt)
                except BaseException:
                    completion = await self._host.wait(attempt)
                    self._host.settle(attempt, completion, retained=False)
                    raise
                self._host.settle(attempt, completion, retained=False)
                if completion.error is not None or completion.value is None:
                    raise RuntimeError(
                        "Reaction governance transaction failed"
                    ) from completion.error
                if completion.value.outcome == "applied":
                    reload_error = await self._reload_after_commit()
                    self._reaction_authority_revision += 1
                    for listener in tuple(self._authority_listeners):
                        listener()
                if consent_authority_person_ids is not None and completion.value.outcome in (
                    "applied",
                    "idempotent_replay",
                ):
                    self._consent_authority_person_ids = consent_authority_person_ids
                    self._consent_authority_generation_id = completion.value.resulting_ref
                if completion.value.outcome == "applied" and reload_error is not None:
                    raise reload_error
                return completion.value

    @property
    def reaction_authority_revision(self) -> int:
        return self._reaction_authority_revision

    async def _reload_reaction_authorities_locked(self) -> None:
        attempt = self._host.dispatch(
            "reaction_authority_projection",
            lambda connection: TransactionResult(
                read_current_reaction_authorities(connection), False
            ),
            write_pending=False,
            retry_failed=True,
        )
        try:
            completion = await self._host.wait(attempt)
        except BaseException:
            completion = await self._host.wait(attempt)
            self._host.settle(attempt, completion, retained=False)
            raise
        self._host.settle(attempt, completion, retained=False)
        if completion.error is not None or completion.value is None:
            raise RuntimeError("Reaction authority projection failed") from completion.error
        self._reaction_authorities = completion.value

    async def reload_reaction_authorities(self) -> None:
        async with self._host.exclusive(), self._composition_lock:
            await self._reload_reaction_authorities_locked()

    async def _reload_after_commit(self) -> BaseException | None:
        try:
            await self._reload_reaction_authorities_locked()
        except BaseException as error:
            if not self._reaction_authority_dirty:
                _LOGGER.exception("Reaction authority projection unavailable after commit")
            self._reaction_authority_dirty = True
            if not self._closing and (
                self._authority_reload_task is None or self._authority_reload_task.done()
            ):
                self._authority_reload_task = asyncio.create_task(self._retry_authority_reload())
            return error if not isinstance(error, Exception) else None
        else:
            self._reaction_authority_dirty = False
            return None

    async def _retry_authority_reload(self) -> None:
        while self._reaction_authority_dirty and not self._closing:
            await asyncio.sleep(AUTHORITY_RELOAD_RETRY_SECONDS)
            if self._closing:
                return
            try:
                async with self._host.exclusive(), self._composition_lock:
                    if self._closing or not self._reaction_authority_dirty:
                        return
                    await self._reload_reaction_authorities_locked()
                    self._reaction_authority_dirty = False
                    self._reaction_authority_revision += 1
                    for listener in tuple(self._authority_listeners):
                        listener()
            except Exception:
                _LOGGER.error("Reaction authority projection reload remains pending")
                continue

    def _panel_governance_locked(self) -> PanelGovernanceSnapshot:
        active = self._active_composition
        if active is None:
            return PanelGovernanceSnapshot(
                None,
                (),
                None,
                self._consent_authority_generation_id,
                self._consent_authority_person_ids,
            )
        if self._reaction_authority_dirty:
            archive = json.loads(active.records[3].definition_bytes)
            disabled = tuple(
                (
                    ReactionIdentity(
                        definition["reaction_id"],
                        reaction_configuration_generation_id(definition),
                        True,
                    ),
                    ReactionAuthorityState(None, False, False, None),
                )
                for definition in archive["definitions"]
            )
            return PanelGovernanceSnapshot(
                active,
                (),
                freeze_reaction_authority(disabled, active.records[3].ref.definition_fingerprint),
                self._consent_authority_generation_id,
                self._consent_authority_person_ids,
            )
        assert self._reaction_authorities is not None
        active_ids = {plan.reaction_id for plan in load_routine_plans(active.records[3])}
        heads = tuple(
            entry for entry in self._reaction_authorities if entry[0].reaction_id in active_ids
        )
        modes = freeze_reaction_authority(
            heads,
            active.records[3].ref.definition_fingerprint,
            layer5_invalidations(active.current_invalidated).reactions,
        )
        return PanelGovernanceSnapshot(
            active,
            heads,
            modes,
            self._consent_authority_generation_id,
            self._consent_authority_person_ids,
        )

    async def panel_governance_snapshot(self) -> PanelGovernanceSnapshot:
        """Freeze the catalog and governance heads under the same composition lease."""
        async with self._host.exclusive(), self._composition_lock:
            return self._panel_governance_locked()

    async def frozen_reaction_authority(self) -> FrozenReactionAuthorityView:
        """Freeze the already loaded committed heads without writer I/O."""
        snapshot = self._panel_governance_locked()
        if snapshot.modes is None:
            raise RuntimeError("No active Reaction configuration")
        return snapshot.modes

    async def command_reaction_authority(
        self, request: ReactionAuthorityRequest, *, is_admin: bool
    ) -> GovernanceCommandResult:
        if self._active_composition is None:
            raise ValueError("Committed configuration has not been restaged")
        operation = WriteReactionAuthority(
            request, is_admin, self._resident_links(), format_instant(datetime.now(UTC))
        )
        return await self._governance_write(operation)

    async def command_consent_authority(
        self, request: ConsentAuthorityRequest, *, is_admin: bool
    ) -> GovernanceCommandResult:
        if self._active_composition is None:
            raise ValueError("Committed configuration has not been restaged")
        links = self._resident_links()
        operation = WriteConsentAuthority(
            request,
            is_admin,
            frozenset(person_id for person_id, _ in links),
            links,
            format_instant(datetime.now(UTC)),
        )
        return await self._governance_write(
            operation, consent_authority_person_ids=request.person_ids
        )

    async def consent_authority_person_ids(self) -> tuple[str, ...]:
        """Serve the committed current projection without SQLite on a panel query."""
        return self._consent_authority_person_ids

    @property
    def durable_clock_floor(self) -> EvidenceInstant | None:
        return self._durable_clock_floor

    @property
    def durable_cycle_id_floor(self) -> int:
        return self._durable_cycle_id_floor

    @property
    def open_global_epoch(self) -> tuple[str, GlobalQueueLoss] | None:
        return self._open_global_epoch

    @property
    def latest_global_epoch(self) -> tuple[str, GlobalQueueLoss] | None:
        return self._latest_global_epoch

    @property
    def current_baseline_identity_keys(self) -> frozenset[tuple[str, str]]:
        return self._current_baseline_identity_keys

    @property
    def latest_state_headers(self) -> tuple[LatestStateHeader, ...]:
        return self._latest_state_headers

    @property
    def cycle_clock(self) -> CycleClock:
        """Share one floor-seeded clock across cycle and periodic comparisons."""
        return self._cycle_clock

    @property
    def interruption_id(self) -> int:
        return self._gate.require_durable_opening().interruption_id

    @property
    def consumed_clean_cycle(self) -> CleanCycleMarker | None:
        """Untrusted restart candidate; matching staging and hydration follow."""
        return self._gate.require_durable_opening().consumed_clean_cycle

    def prehydrate_previous_cycle(
        self,
        owner: PreviousCycleOwner,
        *,
        active_generation_id: str,
        value_decoder: FactValueDecoder,
    ) -> bool:
        """Restore once after the caller validates and activates its generation."""
        if self._prehydration_attempted:
            raise RuntimeError("Clean startup pre-hydration was already attempted")
        opening = self._gate.require_durable_opening()
        self._prehydration_attempted = True
        marker = opening.consumed_clean_cycle
        if marker is None:
            return False
        snapshot = restore_clean_cycle_snapshot(
            ConsumedCleanCycle(marker, opening.consumed_snapshot_rows),
            active_generation_id=active_generation_id,
            declared=owner.snapshot().declared,
            value_decoder=value_decoder,
        )
        if snapshot is None:
            return False
        owner.install_pre_hydrated(snapshot)
        return True

    async def close_interruption(self, intake: CompleteIntakeEvidence) -> None:
        """Close only from one fresh complete intake and its matched SQL receipt."""
        async with self._host.exclusive():
            if self._closing_intake is not None and intake is not self._closing_intake:
                raise RuntimeError("Process gap retry changed its intake barrier")
            self._closing_intake = intake
            attempt = self._gate.dispatch_close(
                self._host, intake, retry_failed=self._closure_failed
            )
            try:
                completion = await self._host.wait(attempt)
            except BaseException:
                completion = await self._host.wait(attempt)
                self._gate.settle_close(self._host, attempt, completion)
                self._closure_failed = completion.error is not None
                raise
            self._gate.settle_close(self._host, attempt, completion)
            if completion.error is not None:
                self._closure_failed = True
                raise RuntimeError("Process interruption closure failed") from completion.error
            self._closure_failed = False

    async def aclose(self) -> None:
        self._closing = True
        if self._authority_reload_task is not None:
            self._authority_reload_task.cancel()
            await asyncio.gather(self._authority_reload_task, return_exceptions=True)
        await self._host.aclose()
