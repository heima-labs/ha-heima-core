"""HA lifecycle boundary for the durable V3 process interruption opening."""

from pathlib import Path
from sqlite3 import Connection

from ...storage.history_record_selection import prepare_history_query_index
from ...storage.read_composed_generation import (
    UnvalidatedComposition,
    read_latest_composed_generation,
)
from ...storage.sqlite_baseline_validity import prepare_baseline_validity_schema
from ...storage.sqlite_clock_gaps import prepare_clock_gap_schema
from ...storage.sqlite_composed_generation import prepare_composed_generation_schema
from ...storage.sqlite_continuity_watermark import prepare_continuity_watermark_schema
from ...storage.sqlite_cycle_batch import prepare_cycle_batch_schema
from ...storage.sqlite_global_queue_closure import prepare_global_queue_closure_schema
from ...storage.sqlite_global_queue_loss import prepare_global_queue_loss_schema
from ...storage.sqlite_process_interruption import prepare_process_interruption_schema
from ...storage.sqlite_queue_loss import prepare_queue_loss_schema
from ...storage.sqlite_retention_markers import prepare_retention_marker_schema
from ...storage.sqlite_retention_time_floors import prepare_retention_time_floor_schema
from ...storage.sqlite_source_age_gaps import prepare_source_age_gap_schema
from ...storage.sqlite_transactions import SQLiteTransactionWriter
from ...storage.startup_interruption_gate import StartupInterruptionGate
from ...storage.writer_host import SQLiteWriterHost, TransactionResult

_REQUIRED_TABLES = frozenset(
    {
        "continuity_watermark_v1",
        "process_interruptions_v1",
        "process_interruption_closures_v1",
        "orderly_observation_stops_v1",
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
    }
)
_REQUIRED_INDEXES = frozenset({"cycle_facts_history_lookup_v1"})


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
    ) -> None:
        self._host = host
        self._gate = gate
        self._stored_composition = stored_composition

    @property
    def stored_composition(self) -> UnvalidatedComposition | None:
        """Persistence snapshot only; callers must stage all layers before activation."""
        return self._stored_composition

    @property
    def interruption_id(self) -> int:
        return self._gate.require_durable_opening().interruption_id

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
                read_latest_composed_generation(connection), False
            ),
            write_pending=False,
        )
        read_completion = await host.wait(read_attempt)
        host.settle(read_attempt, read_completion, retained=False)
        if read_completion.error is not None:
            raise RuntimeError(
                "V3 stored configuration could not be read"
            ) from read_completion.error
        return HAStartupRuntime(host, gate, read_completion.value)
    except BaseException:
        active = host.active
        if active is not None:
            completion = await host.wait(active)
            host.settle(active, completion, retained=completion.error is not None)
        await host.aclose()
        raise
