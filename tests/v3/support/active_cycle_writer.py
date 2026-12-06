"""Preserve flush-before-return semantics for existing active-cycle tests."""

from typing import Any


async def settle_writes(owner: Any) -> None:
    await owner._wait_writer_idle()


async def run_cycle(owner: Any, **kw: Any) -> None:
    await owner.run_once(**kw)
    await settle_writes(owner)


async def drain(owner: Any) -> None:
    await owner._task
    await settle_writes(owner)
