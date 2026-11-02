"""One dedicated SQLite worker and matched settlement on its owning event loop."""

import asyncio
import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial
from sqlite3 import Connection
from typing import cast

from ..runtime.persistence_health import DurableWriteOutcome, DurableWriteResult
from .sqlite_transactions import SQLiteTransactionWriter

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class TransactionResult[T]:
    """Trusted SQL composition reports mutation of the entire transaction.

    value must be an immutable domain result, never a cursor/connection/HA object.
    mutated includes all composed writes, not only the last operation's flag.
    Schema staging must likewise report its actual work; no-op/read results use False.
    """

    value: T
    mutated: bool


@dataclass(frozen=True, slots=True, init=False)
class WriterCompletion[T]:
    """Worker outcome, delivered only after run returns or raises; not a queue ack."""

    value: T | None
    error: BaseException | None
    outcome: DurableWriteResult | None
    _token: object

    def __init__(self) -> None:
        raise TypeError("Writer completions belong to their host")


@dataclass(frozen=True, slots=True, init=False)
class WriterAttempt[T]:
    """Original attempt handle; future stays private and is shielded from cancellation."""

    kind: str
    _token: object
    _future: asyncio.Future[WriterCompletion[T]]

    def __init__(self) -> None:
        raise TypeError("Dispatch attempts through the writer host")


def _completion[T](
    token: object, value: T | None, error: BaseException | None, outcome: DurableWriteResult | None
) -> WriterCompletion[T]:
    result = object.__new__(WriterCompletion)
    object.__setattr__(result, "value", value)
    object.__setattr__(result, "error", error)
    object.__setattr__(result, "outcome", outcome)
    object.__setattr__(result, "_token", token)
    return result


class _WriterExclusive:
    """One host-owned lease from admission through the exact worker settlement."""

    def __init__(self, host: "SQLiteWriterHost") -> None:
        self._host = host

    async def __aenter__(self) -> None:
        host = self._host
        host._assert_loop()
        await host._exclusive_lock.acquire()
        try:
            if host._active is not None:
                raise RuntimeError("Writer host already has an unsettled attempt")
            host._lease_owner = asyncio.current_task()
        except BaseException:
            host._exclusive_lock.release()
            raise

    async def __aexit__(self, _type: object, _value: object, _traceback: object) -> None:
        host = self._host
        cancelled = False
        try:
            active = host._active
            if active is not None:
                while True:
                    try:
                        completion = await host.wait(active)
                        break
                    except asyncio.CancelledError:
                        # A second cancellation cannot release admission while
                        # the shielded worker still owns the attempt.
                        cancelled = True
                        continue
                host.settle(active, completion, retained=True)
        finally:
            host._lease_owner = None
            host._exclusive_lock.release()
        if cancelled:
            raise asyncio.CancelledError


class SQLiteWriterHost:
    """Single coordinator/loop and one dedicated worker, with no admission backlog.

    open_writer runs only on the worker and supplies explicit path/timeout settings.
    Dispatch only immutable trusted SQL operations using original bounded queue refs.
    The owner must settle before dispatching another request. Settled write outcomes
    can be observed read-only; no automatic retry, queue acknowledgement, health
    transition or watermark proof is inferred by the host.
    """

    def __init__(self, open_writer: Callable[[], SQLiteTransactionWriter]) -> None:
        self._loop = asyncio.get_running_loop()
        self._open_writer = open_writer
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="heima-v3-sqlite")
        self._active: WriterAttempt[object] | None = None
        self._exclusive_lock = asyncio.Lock()
        self._lease_owner: asyncio.Task[object] | None = None
        self._outcome_listeners: set[Callable[[DurableWriteOutcome], None]] = set()
        self._close_future: asyncio.Future[None] | None = None
        # These two fields are accessed only by the dedicated worker.
        self._writer: SQLiteTransactionWriter | None = None
        self._failed = False

    def listen_outcome(
        self, listener: Callable[[DurableWriteOutcome], None]
    ) -> Callable[[], None]:
        """Publish settled mutating outcomes to off-cycle read-only consumers."""
        self._assert_loop()
        self._outcome_listeners.add(listener)
        return lambda: self._outcome_listeners.discard(listener)

    def _assert_loop(self) -> None:
        if asyncio.get_running_loop() is not self._loop:
            raise RuntimeError("Writer host belongs to another coordinator loop")

    @property
    def active(self) -> WriterAttempt[object] | None:
        self._assert_loop()
        return self._active

    def exclusive(self) -> _WriterExclusive:
        """Own dispatch through settlement across all coordinator owners.

        A cancelled owner must not strand the worker or the next owner. If its
        own cancellation path did not settle, retain the failed attempt for an
        explicit retry and release admission only after the worker completes.
        """
        self._assert_loop()
        return _WriterExclusive(self)

    def dispatch[T](
        self,
        kind: str,
        operation: Callable[[Connection], TransactionResult[T]],
        *,
        write_pending: bool,
        retry_failed: bool = False,
    ) -> WriterAttempt[T]:
        self._assert_loop()
        if self._close_future is not None:
            raise RuntimeError("Writer host is closing or closed")
        if self._active is not None:
            raise RuntimeError("Writer host already has an unsettled attempt")
        if self._lease_owner is not asyncio.current_task():
            raise RuntimeError("Writer dispatch requires the host exclusive section")
        # write_pending must be true for any operation that may mutate, including
        # uncertain-commit retries that can resolve to an exact no-op.
        # Reuse CA4-110 kind validation without inventing a new kind vocabulary.
        DurableWriteOutcome(kind, "failed", False)
        token = object()
        try:
            future = self._submit(
                partial(self._execute, token, operation, write_pending, retry_failed)
            )
        except RuntimeError as error:
            # A pending write could not even start its worker/setup. Preserve one
            # matched failure for normal coordinator settlement, not an orphan.
            future = self._loop.create_future()
            future.set_result(_completion(token, None, error, "failed" if write_pending else None))
        attempt = object.__new__(WriterAttempt)
        object.__setattr__(attempt, "kind", kind)
        object.__setattr__(attempt, "_token", token)
        object.__setattr__(attempt, "_future", future)
        self._active = cast(WriterAttempt[object], attempt)
        return attempt

    def _submit[T](self, operation: Callable[[], T]) -> asyncio.Future[T]:
        try:
            return self._loop.run_in_executor(self._executor, operation)
        except RuntimeError:
            # submit queues before starting the first thread. A startup failure
            # must not leave a hidden write for a later successful submission.
            self._close_future = self._loop.create_future()
            self._close_future.set_result(None)
            self._executor.shutdown(wait=False, cancel_futures=True)
            raise

    def _execute[T](
        self,
        token: object,
        operation: Callable[[Connection], TransactionResult[T]],
        write_pending: bool,
        retry_failed: bool,
    ) -> WriterCompletion[T]:
        if self._failed:
            if not retry_failed:
                return _completion(
                    token, None, RuntimeError("SQLite writer is closed after failure"), None
                )
            self._failed = False
        entered_transaction = False
        try:
            if self._writer is None:
                self._writer = self._open_writer()
            entered_transaction = True

            def checked(connection: Connection) -> TransactionResult[T]:
                result = operation(connection)
                if result.mutated and not write_pending:
                    raise ValueError("A read-only request cannot report a durable mutation")
                return result

            result = self._writer.run(checked)
        except BaseException as error:
            self._failed = True
            self._writer = None
            outcome: DurableWriteResult | None = None
            if write_pending:
                outcome = "uncertain" if entered_transaction else "failed"
            return _completion(token, None, error, outcome)
        return _completion(token, result.value, None, "committed" if result.mutated else None)

    def _require_attempt(self, attempt: WriterAttempt[object]) -> None:
        self._assert_loop()
        if attempt is not self._active:
            raise RuntimeError("Writer attempt is no longer current")

    async def wait[T](self, attempt: WriterAttempt[T]) -> WriterCompletion[T]:
        self._require_attempt(cast(WriterAttempt[object], attempt))
        return await asyncio.shield(attempt._future)

    def settle[T](
        self, attempt: WriterAttempt[T], completion: WriterCompletion[T], *, retained: bool
    ) -> DurableWriteOutcome | None:
        """Match exact result; caller supplies current owner retention, without await.

        Feed the returned outcome to PersistenceHealth on the same coordinator.
        Only a successful completion authorizes the owner's matching queue ack;
        None can mean a successful no-op or a refusal/read failure: inspect error.
        """
        self._require_attempt(cast(WriterAttempt[object], attempt))
        if completion._token is not attempt._token:
            raise RuntimeError("Writer completion belongs to another attempt")
        if not attempt._future.done():
            raise RuntimeError("Writer transaction has not completed")
        if attempt._future.result() is not completion:
            raise RuntimeError("Writer completion is not the original result")
        outcome = None
        if completion.outcome is not None:
            outcome = DurableWriteOutcome(attempt.kind, completion.outcome, retained)
        self._active = None
        if outcome is not None:
            for listener in tuple(self._outcome_listeners):
                try:
                    listener(outcome)
                except Exception:
                    _LOGGER.exception("Writer outcome listener failed")
        return outcome

    def _close_worker(self) -> None:
        if self._writer is not None:
            self._writer.close()
            self._writer = None

    async def aclose(self) -> None:
        """Close only after explicit settlement; cancelled waiters can await again."""
        self._assert_loop()
        if self._active is not None:
            raise RuntimeError("Settle the active writer attempt before closing")
        if self._close_future is None:
            self._close_future = self._submit(self._close_worker)
        try:
            await asyncio.shield(self._close_future)
        finally:
            if self._close_future.done():
                self._executor.shutdown(wait=False)
