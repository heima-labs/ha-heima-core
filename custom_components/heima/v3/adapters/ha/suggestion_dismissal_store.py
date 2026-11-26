"""Installation-wide storage for dismissed configuration suggestions."""

import asyncio
from collections.abc import Mapping
from typing import Protocol, cast

from ...runtime.configuration_suggestions import SuggestionKey, SuggestionSource

_SOURCES = frozenset(
    {
        "ha_area",
        "ha_label",
        "floor",
        "person_user",
        "actuator_entity",
        "discovery_entity",
        "device_sibling",
        "producer_requirement",
    }
)


class _HAStore(Protocol):
    async def async_load(self) -> object: ...
    async def async_save(self, data: object) -> None: ...


class SuggestionDismissalStore:
    """Persist dismissed keys separately from composed configuration."""

    def __init__(self, store: _HAStore) -> None:
        self._store = store
        self._keys: frozenset[SuggestionKey] | None = None
        self._lock = asyncio.Lock()

    async def keys(self) -> frozenset[SuggestionKey]:
        async with self._lock:
            await self._load()
            return cast(frozenset[SuggestionKey], self._keys)

    async def dismiss(self, key: SuggestionKey) -> None:
        async with self._lock:
            await self._load()
            keys = cast(frozenset[SuggestionKey], self._keys) | {key}
            await self._save(keys)

    async def restore(self, key: SuggestionKey) -> None:
        async with self._lock:
            await self._load()
            keys = cast(frozenset[SuggestionKey], self._keys) - {key}
            await self._save(keys)

    async def retain(self, current: frozenset[SuggestionKey]) -> frozenset[SuggestionKey]:
        """Drop keys for suggestions that no longer exist and return remaining keys."""
        async with self._lock:
            await self._load()
            keys = cast(frozenset[SuggestionKey], self._keys) & current
            if keys != self._keys:
                await self._save(keys)
            return keys

    async def _load(self) -> None:
        if self._keys is not None:
            return
        data = await self._store.async_load()
        if data is None:
            self._keys = frozenset()
            return
        if not isinstance(data, Mapping) or set(data) != {"keys"}:
            raise RuntimeError("Stored suggestion dismissals have an invalid shape")
        raw_keys = data["keys"]
        if not isinstance(raw_keys, list):
            raise RuntimeError("Stored suggestion dismissals have an invalid key list")
        keys: set[SuggestionKey] = set()
        for raw_key in raw_keys:
            if not isinstance(raw_key, Mapping) or set(raw_key) != {"source", "source_id"}:
                raise RuntimeError("Stored suggestion dismissal key has an invalid shape")
            source = raw_key["source"]
            source_id = raw_key["source_id"]
            if (
                not isinstance(source, str)
                or source not in _SOURCES
                or not isinstance(source_id, str)
                or not source_id
            ):
                raise RuntimeError("Stored suggestion dismissal key is invalid")
            keys.add(SuggestionKey(cast(SuggestionSource, source), source_id))
        self._keys = frozenset(keys)

    async def _save(self, keys: frozenset[SuggestionKey] | set[SuggestionKey]) -> None:
        data = {
            "keys": [
                {"source": key.source, "source_id": key.source_id}
                for key in sorted(keys, key=lambda item: (item.source, item.source_id))
            ]
        }
        await self._store.async_save(data)
        self._keys = frozenset(keys)
