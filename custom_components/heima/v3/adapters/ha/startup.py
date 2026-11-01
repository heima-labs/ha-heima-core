"""HA lifecycle boundary for durable V3 startup and composition commits."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from sqlite3 import Connection

from ...contracts.canonical_json import canonical_json_bytes
from ...contracts.cycle_commit import CycleCommitMarker
from ...contracts.generations import ComposedGenerationManifest
from ...contracts.instants import EvidenceInstant, format_instant
from ...contracts.recovery_view import RecoveryTargetSnapshot
from ...runtime.change_set_preview import ChangeSetPreview, stage_change_set_preview
from ...runtime.clock import CycleClock
from ...runtime.composed_impact import validate_composed_impact_confirmation
from ...runtime.intake_evidence import CompleteIntakeEvidence
from ...runtime.previous_cycle import PreviousCycleOwner
from ...runtime.queue_loss import GlobalQueueLoss
from ...runtime.reaction_authority import (
    ConsentAuthorityRequest,
    FrozenReactionAuthorityView,
    GovernanceCommandResult,
    ReactionAuthorityRequest,
    ReactionAuthorityState,
    ReactionIdentity,
    freeze_reaction_authority,
)
from ...runtime.recovery_confirmation import PendingRecoveryTransition
from ...storage.accounting_inventory import AccountingInventory
from ...storage.composed_generation_writer import ComposedGenerationWriter
from ...storage.historical_result import HistoricalReadResult
from ...storage.history_maintenance import HistoryMaintenanceResult, MaintainHistory
from ...storage.history_record_selection import prepare_history_query_index
from ...storage.queued_fact_codec import FactValueDecoder
from ...storage.read_composed_generation import (
    UnvalidatedComposition,
    read_latest_composed_generation,
)
from ...storage.read_durable_clock_floor import (
    read_durable_clock_floor,
    read_durable_cycle_id_floor,
)
from ...storage.read_historical_result import ReadHistoricalResult
from ...storage.sqlite_baseline_validity import (
    prepare_baseline_validity_schema,
    read_current_baseline_identity_keys,
)
from ...storage.sqlite_clean_shutdown import (
    CleanCycleMarker,
    ConsumedCleanCycle,
    restore_clean_cycle_snapshot,
)
from ...storage.sqlite_clock_gaps import prepare_clock_gap_schema
from ...storage.sqlite_composed_generation import (
    ComposedGenerationWrite,
    ConfirmedComposedGenerationWrite,
    prepare_composed_generation_schema,
)
from ...storage.sqlite_continuity_watermark import prepare_continuity_watermark_schema
from ...storage.sqlite_cycle_batch import prepare_cycle_batch_schema
from ...storage.sqlite_global_queue_closure import prepare_global_queue_closure_schema
from ...storage.sqlite_global_queue_loss import (
    prepare_global_queue_loss_schema,
    read_latest_global_epoch,
    read_open_global_epoch,
)
from ...storage.sqlite_process_interruption import prepare_process_interruption_schema
from ...storage.sqlite_queue_loss import prepare_queue_loss_schema
from ...storage.sqlite_reaction_governance import (
    WriteConsentAuthority,
    WriteReactionAuthority,
    append_initial_reactions,
    prepare_reaction_governance_schema,
    read_consent_authority,
    read_current_reaction_authorities,
)
from ...storage.sqlite_recovery_checkpoint import (
    StoredCriticalCheckpointEntries,
    prepare_recovery_checkpoint_schema,
    read_critical_checkpoint_entries,
    read_recovery_target_snapshots,
)
from ...storage.sqlite_recovery_confirmation import read_recovery_confirmation_requests
from ...storage.sqlite_retention_markers import prepare_retention_marker_schema
from ...storage.sqlite_retention_time_floors import prepare_retention_time_floor_schema
from ...storage.sqlite_source_age_gaps import prepare_source_age_gap_schema
from ...storage.sqlite_transactions import SQLiteTransactionWriter
from ...storage.startup_interruption_gate import StartupInterruptionGate
from ...storage.writer_host import SQLiteWriterHost, TransactionResult
from .clock_recurrence import ProducerAccountingState
from .orderly_stop import HAOrderlyStop

_REQUIRED_TABLES = frozenset(
    {
        "continuity_watermark_v1",
        "process_interruptions_v1",
        "process_interruption_closures_v1",
        "orderly_observation_stops_v1",
        "clean_shutdown_markers_v1",
        "clean_cycle_snapshot_v1",
        "layer_generations_v1",
        "composed_generations_v1",
        "cycle_facts_v1",
        "cycle_event_operations_v1",
        "cycle_commit_markers_v1",
        "clock_gap_boundaries_v1",
        "loss_stream_bindings_v1",
        "stream_queue_losses_v1",
        "global_queue_loss_epochs_v1",
        "global_queue_loss_closures_v1",
        "state_baseline_seeds_v1",
        "state_baseline_seed_history_v1",
        "source_age_gap_boundaries_v1",
        "source_age_gap_pruning_floor_v1",
        "fact_type_time_pruning_v1",
        "stream_early_pruning_v1",
        "recovery_checkpoint_v2",
        "recovery_checkpoint_entities_v2",
        "recovery_checkpoint_targets_v1",
        "recovery_confirmation_requests_v1",
        "reaction_roots_v1",
        "reaction_configurations_v1",
        "reaction_guard_profiles_v1",
        "reaction_authority_transitions_v1",
        "household_consent_authority_v1",
        "reaction_governance_operations_v1",
        "household_consent_dispositions_v1",
    }
)
_REQUIRED_INDEXES = frozenset(
    {
        "cycle_facts_history_lookup_v1",
        "recovery_confirmation_one_open_v1",
    }
)


@dataclass(frozen=True, slots=True)
class RecoveryBootstrapSnapshot:
    """Untrusted durable trace to validate against the staged active generation."""

    critical: StoredCriticalCheckpointEntries | None
    targets: tuple[RecoveryTargetSnapshot, ...]
    confirmations: tuple[PendingRecoveryTransition, ...]


def _prepare_startup_schema(connection: Connection) -> TransactionResult[None]:
    present = frozenset(
        row[0] for row in connection.execute("SELECT name FROM sqlite_schema WHERE type = 'table'")
    )
    present_indexes = frozenset(
        row[0] for row in connection.execute("SELECT name FROM sqlite_schema WHERE type = 'index'")
    )
    prepare_continuity_watermark_schema(connection)
    prepare_process_interruption_schema(connection)
    prepare_composed_generation_schema(connection)
    prepare_cycle_batch_schema(connection)
    prepare_history_query_index(connection)
    prepare_clock_gap_schema(connection)
    prepare_queue_loss_schema(connection)
    prepare_global_queue_loss_schema(connection)
    prepare_global_queue_closure_schema(connection)
    prepare_baseline_validity_schema(connection)
    prepare_source_age_gap_schema(connection)
    prepare_retention_time_floor_schema(connection)
    prepare_retention_marker_schema(connection)
    prepare_recovery_checkpoint_schema(connection)
    prepare_reaction_governance_schema(connection)
    return TransactionResult(
        None,
        not _REQUIRED_TABLES.issubset(present) or not _REQUIRED_INDEXES.issubset(present_indexes),
    )


class HAStartupRuntime:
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
        self._reaction_authorities: (
            tuple[tuple[ReactionIdentity, ReactionAuthorityState], ...] | None
        ) = None
        self._reaction_authorities_dirty = True
        self._reaction_authority_revision = 0
        self._cycle_clock = CycleClock(durable_clock_floor)
        self._prehydration_attempted = False
        self._closing_intake: CompleteIntakeEvidence | None = None
        self._closure_failed = False
        self._composition_writer = ComposedGenerationWriter(host)
        self._composition_lock = asyncio.Lock()
        self._active_composition: ChangeSetPreview | None = None
        self._first_start_operation: (
            tuple[str, str, str, str | None, ComposedGenerationManifest] | None
        ) = None
        self._active_listener: Callable[[ChangeSetPreview], None] | None = None
        self._authority_listeners: set[Callable[[], None]] = set()

    @property
    def writer_host(self) -> SQLiteWriterHost:
        """The sole serialized writer shared with the active cycle owner."""
        return self._host

    def listen_active_composition(self, listener: Callable[[ChangeSetPreview], None]) -> None:
        """Deliver the installed pointer to the HA cycle owner on this loop."""
        self._active_listener = listener
        if self._active_composition is not None:
            listener(self._active_composition)

    def listen_reaction_authority(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Wake active owners after a committed authority transition."""
        self._authority_listeners.add(listener)
        return lambda: self._authority_listeners.discard(listener)

    def _publish_active(self, preview: ChangeSetPreview) -> None:
        self._active_composition = preview
        self._reaction_authorities_dirty = True
        if self._active_listener is not None:
            self._active_listener(preview)

    @property
    def stored_composition(self) -> UnvalidatedComposition | None:
        """Persistence snapshot only; callers must stage all layers before activation."""
        return self._stored_composition

    @property
    def active_composition(self) -> ChangeSetPreview | None:
        """Only the fully staged and durably committed in-memory pointer."""
        return self._active_composition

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
                    preview.registry, manifest=manifest, layer5_edits=preview.layer5_edits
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
                    self._composition_writer.settle(attempt, completion)
                    if completion.error is None:
                        self._publish_active(committed)
                        self._first_start_operation = (
                            operation_id,
                            change_set_fingerprint,
                            actor_ref,
                            reviewed_fingerprint,
                            manifest,
                        )
                    raise
                self._composition_writer.settle(attempt, completion)
                if completion.error is not None:
                    raise RuntimeError("V3 composed generation commit failed") from completion.error
                self._publish_active(committed)
                self._first_start_operation = (
                    operation_id,
                    change_set_fingerprint,
                    actor_ref,
                    reviewed_fingerprint,
                    manifest,
                )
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
        self, operation: Callable[[Connection], tuple[GovernanceCommandResult, bool]]
    ) -> GovernanceCommandResult:
        async with self._host.exclusive():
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
                    self._reaction_authorities_dirty = True
                    self._reaction_authority_revision += 1
                    for listener in tuple(self._authority_listeners):
                        listener()
                return completion.value

    @property
    def reaction_authority_revision(self) -> int:
        return self._reaction_authority_revision

    async def frozen_reaction_authority(self) -> FrozenReactionAuthorityView:
        """Load committed heads on a dirty boundary, then freeze without hot-path SQL."""
        async with self._host.exclusive():
            async with self._composition_lock:
                active = self._active_composition
                if active is None:
                    raise RuntimeError("No active Reaction configuration")
                if self._reaction_authorities_dirty:
                    attempt = self._host.dispatch(
                        "reaction_authority_projection",
                        lambda connection: TransactionResult(
                            read_current_reaction_authorities(connection), False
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
                        raise RuntimeError(
                            "Reaction authority projection failed"
                        ) from completion.error
                    self._reaction_authorities = completion.value
                    self._reaction_authorities_dirty = False
                assert self._reaction_authorities is not None
                return freeze_reaction_authority(
                    self._reaction_authorities,
                    active.records[3].ref.definition_fingerprint,
                )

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
        result = await self._governance_write(operation)
        if result.outcome in ("applied", "idempotent_replay"):
            self._consent_authority_person_ids = request.person_ids
        return result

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

    def orderly_stop(
        self,
        inventory: AccountingInventory,
        previous: PreviousCycleOwner,
        *,
        quiesce_intake: Callable[[], Awaitable[None]],
        stop_clock_recurrence: Callable[[], Awaitable[None]],
        stop_recovery_checkpoint_recurrence: Callable[[], Awaitable[None]],
        drain_accepted: Callable[[], Awaitable[None]],
        read_producer_accounting: Callable[[EvidenceInstant], ProducerAccountingState],
        read_last_clean_cycle: Callable[[], tuple[CycleCommitMarker, str] | None],
    ) -> HAOrderlyStop:
        """Bind a shutdown owner to this runtime's matched gate and worker."""
        return HAOrderlyStop(
            self._gate,
            inventory,
            self._host,
            previous,
            quiesce_intake=quiesce_intake,
            stop_clock_recurrence=stop_clock_recurrence,
            stop_recovery_checkpoint_recurrence=stop_recovery_checkpoint_recurrence,
            drain_accepted=drain_accepted,
            read_producer_accounting=read_producer_accounting,
            read_last_clean_cycle=read_last_clean_cycle,
        )

    async def read_recovery_bootstrap(
        self, *, retry_failed: bool = False
    ) -> RecoveryBootstrapSnapshot:
        """Read all Recovery partitions in one worker transaction before activation."""
        async with self._host.exclusive():
            attempt = self._host.dispatch(
                "recovery_checkpoint",
                lambda connection: TransactionResult(
                    RecoveryBootstrapSnapshot(
                        read_critical_checkpoint_entries(connection),
                        read_recovery_target_snapshots(connection),
                        read_recovery_confirmation_requests(connection),
                    ),
                    False,
                ),
                write_pending=False,
                retry_failed=retry_failed,
            )
            try:
                completion = await self._host.wait(attempt)
            except BaseException:
                completion = await self._host.wait(attempt)
                self._host.settle(attempt, completion, retained=False)
                raise
            self._host.settle(attempt, completion, retained=False)
            if completion.error is not None:
                raise RuntimeError("V3 Recovery bootstrap could not be read") from completion.error
            if type(completion.value) is not RecoveryBootstrapSnapshot:
                raise RuntimeError("V3 Recovery bootstrap lost its result")
            return completion.value

    async def read_history(
        self,
        prepared: ReadHistoricalResult,
        *,
        process_metadata_trustworthy: bool,
        retry_failed: bool = False,
    ) -> HistoricalReadResult:
        """Read one staged interval off the evaluation path and fence its process gap.

        Other partial readers must come from the active producer inventory and its
        matched acknowledgements. The current process reader always comes from
        this runtime's startup gate, including a pending closure.
        """
        async with self._host.exclusive():
            staged = replace(
                prepared,
                process=self._gate.history_read(
                    prepared.request, metadata_trustworthy=process_metadata_trustworthy
                ),
            )
            attempt = self._host.dispatch(
                "historical_read",
                lambda connection: TransactionResult(staged(connection), False),
                write_pending=False,
                retry_failed=retry_failed,
            )
            try:
                completion = await self._host.wait(attempt)
            except BaseException:
                # A cancelled caller cannot abandon the one active worker operation.
                completion = await self._host.wait(attempt)
                self._host.settle(attempt, completion, retained=False)
                raise
            self._host.settle(attempt, completion, retained=False)
            if completion.error is not None:
                raise RuntimeError("V3 historical read failed") from completion.error
            if type(completion.value) is not HistoricalReadResult:
                raise RuntimeError("V3 historical read lost its result")
            return completion.value

    async def maintain_history(
        self, prepared: MaintainHistory, *, retry_failed: bool = False
    ) -> HistoryMaintenanceResult:
        """Run staged retention off the cycle path in one worker transaction."""
        async with self._host.exclusive():
            prepared.__post_init__()

            def maintain(
                connection: Connection,
            ) -> TransactionResult[HistoryMaintenanceResult]:
                result = prepared(connection)
                mutated = bool(
                    any(deleted for _, deleted in result.time.deleted_by_type)
                    or any(item.deleted for item in result.count)
                    or result.global_watermark.deleted
                    or result.historical_seeds_pruned
                    or result.early_markers_pruned
                    or result.source_age_gaps_pruned
                )
                return TransactionResult(result, mutated)

            attempt = self._host.dispatch(
                "history_maintenance",
                maintain,
                write_pending=True,
                retry_failed=retry_failed,
            )
            try:
                completion = await self._host.wait(attempt)
            except BaseException:
                completion = await self._host.wait(attempt)
                self._host.settle(attempt, completion, retained=completion.error is not None)
                raise
            self._host.settle(attempt, completion, retained=completion.error is not None)
            if completion.error is not None:
                raise RuntimeError("V3 history maintenance failed") from completion.error
            if type(completion.value) is not HistoryMaintenanceResult:
                raise RuntimeError("V3 history maintenance lost its result")
            return completion.value

    async def aclose(self) -> None:
        await self._host.aclose()


async def start_ha_runtime(path: Path, *, busy_timeout_ms: int = 5000) -> HAStartupRuntime:
    """Prepare continuity schema and durably open the current process gap."""
    if not isinstance(path, Path):
        raise TypeError("V3 database path must be a Path")
    host = SQLiteWriterHost(
        lambda: SQLiteTransactionWriter(path, busy_timeout_ms=busy_timeout_ms),
        require_exclusive=True,
    )
    try:
        async with host.exclusive():
            schema_attempt = host.dispatch(
                "process_interruption", _prepare_startup_schema, write_pending=True
            )
            schema_completion = await host.wait(schema_attempt)
            host.settle(
                schema_attempt,
                schema_completion,
                retained=schema_completion.error is not None,
            )
            if schema_completion.error is not None:
                raise RuntimeError(
                    "V3 startup schema could not be committed"
                ) from schema_completion.error

            gate = StartupInterruptionGate()
            opening_attempt = gate.dispatch(host)
            opening_completion = await host.wait(opening_attempt)
            gate.settle(host, opening_attempt, opening_completion)
            if opening_completion.error is not None:
                raise RuntimeError(
                    "V3 startup interruption could not be committed"
                ) from opening_completion.error
            read_attempt = host.dispatch(
                "configuration_read",
                lambda connection: TransactionResult(
                    (
                        read_latest_composed_generation(connection),
                        read_durable_clock_floor(connection),
                        read_durable_cycle_id_floor(connection),
                        read_open_global_epoch(connection),
                        read_latest_global_epoch(connection),
                        read_current_baseline_identity_keys(
                            connection, read_latest_global_epoch(connection)
                        ),
                        read_consent_authority(connection)[1],
                    ),
                    False,
                ),
                write_pending=False,
            )
            read_completion = await host.wait(read_attempt)
            host.settle(read_attempt, read_completion, retained=False)
            if read_completion.error is not None:
                raise RuntimeError("V3 startup state could not be read") from read_completion.error
            if read_completion.value is None:
                raise RuntimeError("V3 startup read lost its result")
            (
                stored_composition,
                durable_clock_floor,
                cycle_id_floor,
                open_epoch,
                latest_epoch,
                current_baseline_identity_keys,
                consent_authority_person_ids,
            ) = read_completion.value
            return HAStartupRuntime(
                host,
                gate,
                stored_composition,
                durable_clock_floor,
                cycle_id_floor,
                open_epoch,
                latest_epoch,
                current_baseline_identity_keys,
                consent_authority_person_ids,
            )
    except BaseException:
        active = host.active
        if active is not None:
            completion = await host.wait(active)
            host.settle(active, completion, retained=completion.error is not None)
        await host.aclose()
        raise
