"""HA lifecycle boundary for durable V3 startup and composition commits."""

from collections.abc import Awaitable, Callable
from dataclasses import replace
from pathlib import Path
from sqlite3 import Connection
from typing import cast

from ...contracts.cycle_commit import CycleCommitMarker
from ...contracts.generations import ComposedGenerationManifest
from ...contracts.instants import EvidenceInstant
from ...runtime.previous_cycle import PreviousCycleOwner
from ...runtime.startup_runtime import RecoveryBootstrapSnapshot, StartupRuntimeCore
from ...storage.accounting_inventory import AccountingInventory
from ...storage.historical_result import HistoricalReadResult
from ...storage.history_record_selection import prepare_history_query_index
from ...storage.read_composed_generation import (
    read_current_invalidated_dependents,
    read_last_system_manifest,
    read_latest_composed_generation,
)
from ...storage.read_diagnostics_records import read_diagnostics_records
from ...storage.read_durable_clock_floor import (
    read_durable_clock_floor,
    read_durable_cycle_id_floor,
)
from ...storage.read_durable_diagnostics import DurableDiagnosticsRead, read_durable_diagnostics
from ...storage.read_historical_result import ReadHistoricalResult
from ...storage.read_latest_state_headers import read_latest_state_headers
from ...storage.sqlite_baseline_validity import (
    prepare_baseline_validity_schema,
    read_current_baseline_identity_keys,
)
from ...storage.sqlite_clock_gaps import prepare_clock_gap_schema
from ...storage.sqlite_composed_generation import (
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
    prepare_reaction_governance_schema,
    read_consent_authority,
)
from ...storage.sqlite_recovery_checkpoint import (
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
from ...storage.storage_format import (
    V3_STORAGE_FORMAT,
    StorageFormatRefused,
    check_storage_format,
)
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
        "notification_outbox_v1",
        "cycle_commit_markers_v1",
        "fact_type_retention_counters_v1",
        "fact_store_retention_v1",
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
        "fact_type_retention_due_v1",
        "cycle_event_operations_by_cycle_v1",
        "recovery_confirmation_one_open_v1",
    }
)


def _prepare_startup_schema(connection: Connection) -> TransactionResult[None]:
    present = frozenset(
        row[0] for row in connection.execute("SELECT name FROM sqlite_schema WHERE type = 'table'")
    )
    present_indexes = frozenset(
        row[0] for row in connection.execute("SELECT name FROM sqlite_schema WHERE type = 'index'")
    )
    new_format = not present.intersection(_REQUIRED_TABLES)
    if new_format:
        connection.execute(f"PRAGMA user_version = {V3_STORAGE_FORMAT}")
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


class HAStartupRuntime(StartupRuntimeCore):
    """Bind durable startup state to the HA shutdown owner."""

    async def read_info_records(self) -> tuple[ComposedGenerationManifest | None, dict[str, int]]:
        """Read persisted Info parts through the established SQLite worker."""
        async with self._host.exclusive():
            attempt = self._host.dispatch(
                "configuration_read",
                lambda connection: TransactionResult(
                    (
                        read_last_system_manifest(connection),
                        {
                            row[0]: int(row[1])
                            for row in connection.execute(
                                "SELECT name, substr(name, instr(name, '_v') + 2) "
                                "FROM sqlite_schema WHERE type = 'table' AND name GLOB '*_v[0-9]*'"
                            )
                            if row[1].isdigit()
                        },
                    ),
                    False,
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
            if completion.error is not None:
                raise RuntimeError("V3 Info records could not be read") from completion.error
            if completion.value is None:
                raise RuntimeError("V3 Info records lost their result")
            return completion.value

    async def read_diagnostics_records(
        self, start: EvidenceInstant, end: EvidenceInstant
    ) -> dict[str, list[dict[str, object]]]:
        """Read all windowed sections in one SQLite worker request."""
        async with self._host.exclusive():
            attempt = self._host.dispatch(
                "configuration_read",
                lambda connection: TransactionResult(
                    read_diagnostics_records(connection, start, end), False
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
            if completion.error is not None:
                raise RuntimeError("V3 diagnostics records could not be read") from completion.error
            return cast(dict[str, list[dict[str, object]]], completion.value)

    async def read_durable_diagnostics(self) -> DurableDiagnosticsRead:
        """Read all durable diagnostics metadata in one SQLite worker request."""
        async with self._host.exclusive():
            attempt = self._host.dispatch(
                "configuration_read",
                lambda connection: TransactionResult(read_durable_diagnostics(connection), False),
                write_pending=False,
            )
            try:
                completion = await self._host.wait(attempt)
            except BaseException:
                completion = await self._host.wait(attempt)
                self._host.settle(attempt, completion, retained=False)
                raise
            self._host.settle(attempt, completion, retained=False)
            if completion.error is not None:
                raise RuntimeError("V3 durable diagnostics could not be read") from completion.error
            return cast(DurableDiagnosticsRead, completion.value)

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


async def start_ha_runtime(path: Path, *, busy_timeout_ms: int = 5000) -> HAStartupRuntime:
    """Prepare continuity schema and durably open the current process gap."""
    if not isinstance(path, Path):
        raise TypeError("V3 database path must be a Path")
    host = SQLiteWriterHost(
        lambda: SQLiteTransactionWriter(path, busy_timeout_ms=busy_timeout_ms),
    )
    try:
        async with host.exclusive():
            format_attempt = host.dispatch(
                "configuration_read",
                lambda connection: TransactionResult(
                    check_storage_format(connection, _REQUIRED_TABLES), False
                ),
                write_pending=False,
            )
            format_completion = await host.wait(format_attempt)
            host.settle(format_attempt, format_completion, retained=False)
            if format_completion.error is not None:
                raise RuntimeError(
                    "V3 storage format could not be read"
                ) from format_completion.error
            if isinstance(format_completion.value, StorageFormatRefused):
                raise format_completion.value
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
                        read_consent_authority(connection),
                        read_latest_state_headers(connection),
                        read_current_invalidated_dependents(connection),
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
                (consent_authority_generation_id, consent_authority_person_ids),
                latest_state_headers,
                current_invalidated,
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
                latest_state_headers,
                current_invalidated,
                consent_authority_generation_id,
            )
    except BaseException:
        active = host.active
        if active is not None:
            completion = await host.wait(active)
            host.settle(active, completion, retained=completion.error is not None)
        await host.aclose()
        raise
