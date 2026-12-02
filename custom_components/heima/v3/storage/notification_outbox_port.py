"""Serialized outbox reads and terminal transition writes for Layer 6."""

from collections.abc import Mapping
from typing import Any, Literal

from ..contracts.instants import EvidenceInstant
from .sqlite_notification_outbox import (
    ReadyOutboxRecord,
    TransitionOutboxRecord,
    read_outbox_phases,
    read_ready_outbox,
)
from .writer_host import SQLiteWriterHost, TransactionResult


class NotificationOutboxPort:
    """Use the shared writer host without deciding which phase to record."""

    def __init__(self, host: SQLiteWriterHost) -> None:
        self._host = host

    async def read_phases(self, kind: str, operation_ids: tuple[str, ...]) -> Mapping[str, str]:
        async with self._host.exclusive():
            attempt = self._host.dispatch(
                "notification_read",
                lambda connection: TransactionResult(
                    read_outbox_phases(connection, kind, operation_ids), False
                ),
                write_pending=False,
                retry_failed=True,
            )
            completion = await self._host.wait(attempt)
            self._host.settle(attempt, completion, retained=False)
            if completion.error is not None:
                raise RuntimeError("Notification outbox read failed") from completion.error
            assert completion.value is not None
            return completion.value

    async def read_ready(
        self,
        notification_kind: str | None = None,
        operation_ids: tuple[str, ...] | None = None,
        include_delivered: bool = True,
    ) -> tuple[ReadyOutboxRecord, ...]:
        async with self._host.exclusive():
            attempt = self._host.dispatch(
                "notification_read",
                lambda connection: TransactionResult(
                    read_ready_outbox(
                        connection, notification_kind, operation_ids, include_delivered
                    ),
                    False,
                ),
                write_pending=False,
                retry_failed=True,
            )
            completion = await self._host.wait(attempt)
            self._host.settle(attempt, completion, retained=False)
            if completion.error is not None:
                raise RuntimeError("Notification outbox read failed") from completion.error
            assert completion.value is not None
            return completion.value

    async def transition(
        self,
        kind: str,
        operation_id: str,
        phase: Literal["delivered", "retired"],
        when: EvidenceInstant,
    ) -> bool:
        transition = TransitionOutboxRecord(kind, operation_id, phase, when)

        def write(connection: Any) -> TransactionResult[bool]:
            changed = transition(connection)
            return TransactionResult(changed, changed)

        async with self._host.exclusive():
            attempt = self._host.dispatch(
                "notification_outbox", write, write_pending=True, retry_failed=True
            )
            completion = await self._host.wait(attempt)
            self._host.settle(attempt, completion, retained=completion.error is not None)
            if completion.error is not None:
                raise RuntimeError("Notification transition failed") from completion.error
            assert completion.value is not None
            return completion.value
