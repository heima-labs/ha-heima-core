"""HA lifecycle boundary for the durable V3 process interruption opening."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from pathlib import Path
from sqlite3 import Connection

from ...contracts.cycle_commit import CycleCommitMarker
from ...contracts.instants import EvidenceInstant
from ...contracts.recovery_view import RecoveryTargetSnapshot
from ...runtime.clock import CycleClock
from ...runtime.intake_evidence import CompleteIntakeEvidence
from ...runtime.previous_cycle import PreviousCycleOwner
from ...runtime.recovery_confirmation import PendingRecoveryTransition
from ...storage.accounting_inventory import AccountingInventory
from ...storage.historical_result import HistoricalReadResult
from ...storage.history_maintenance import HistoryMaintenanceResult, MaintainHistory
from ...storage.history_record_selection import prepare_history_query_index
from ...storage.queued_fact_codec import FactValueDecoder
from ...storage.read_composed_generation import (
    UnvalidatedComposition,
    read_latest_composed_generation,
)
from ...storage.read_durable_clock_floor import read_durable_clock_floor
from ...storage.read_historical_result import ReadHistoricalResult
from ...storage.sqlite_baseline_validity import prepare_baseline_validity_schema
from ...storage.sqlite_clean_shutdown import (
    CleanCycleMarker,
    ConsumedCleanCycle,
    restore_clean_cycle_snapshot,
)
from ...storage.sqlite_clock_gaps import prepare_clock_gap_schema
from ...storage.sqlite_composed_generation import prepare_composed_generation_schema
from ...storage.sqlite_continuity_watermark import prepare_continuity_watermark_schema
from ...storage.sqlite_cycle_batch import prepare_cycle_batch_schema
from ...storage.sqlite_global_queue_closure import prepare_global_queue_closure_schema
from ...storage.sqlite_global_queue_loss import prepare_global_queue_loss_schema
from ...storage.sqlite_process_interruption import prepare_process_interruption_schema
from ...storage.sqlite_queue_loss import prepare_queue_loss_schema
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
    ) -> None:
        self._host = host
        self._gate = gate
        self._stored_composition = stored_composition
        self._durable_clock_floor = durable_clock_floor
        self._cycle_clock = CycleClock(durable_clock_floor)
        self._prehydration_attempted = False
        self._closing_intake: CompleteIntakeEvidence | None = None
        self._closure_failed = False

    @property
    def stored_composition(self) -> UnvalidatedComposition | None:
        """Persistence snapshot only; callers must stage all layers before activation."""
        return self._stored_composition

    @property
    def durable_clock_floor(self) -> EvidenceInstant | None:
        return self._durable_clock_floor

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
        if type(owner) is not PreviousCycleOwner:
            raise TypeError("Clean startup requires its previous-cycle owner")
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
        if type(intake) is not CompleteIntakeEvidence:
            raise TypeError("Process gap closure requires complete intake evidence")
        if self._closing_intake is not None and intake is not self._closing_intake:
            raise RuntimeError("Process gap retry changed its intake barrier")
        self._closing_intake = intake
        attempt = self._gate.dispatch_close(self._host, intake, retry_failed=self._closure_failed)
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
        if type(retry_failed) is not bool:
            raise TypeError("Recovery bootstrap retry status must be a boolean")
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
        if type(prepared) is not ReadHistoricalResult:
            raise TypeError("Historical read requires a staged read")
        if type(process_metadata_trustworthy) is not bool:
            raise TypeError("Process metadata trust must be a boolean")
        if type(retry_failed) is not bool:
            raise TypeError("Read retry status must be a boolean")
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
        if type(prepared) is not MaintainHistory:
            raise TypeError("History maintenance requires a staged operation")
        prepared.__post_init__()
        if type(retry_failed) is not bool:
            raise TypeError("Maintenance retry status must be a boolean")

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
    host = SQLiteWriterHost(lambda: SQLiteTransactionWriter(path, busy_timeout_ms=busy_timeout_ms))
    try:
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
        stored_composition, durable_clock_floor = read_completion.value
        return HAStartupRuntime(host, gate, stored_composition, durable_clock_floor)
    except BaseException:
        active = host.active
        if active is not None:
            completion = await host.wait(active)
            host.settle(active, completion, retained=completion.error is not None)
        await host.aclose()
        raise
