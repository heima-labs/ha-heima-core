"""Small immutable previous-cycle state view, independent of durable history."""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from ..contracts.fact_state import FactIdentityKey, fact_identity_key
from ..contracts.house_facts import HouseFact
from ..contracts.instants import EvidenceInstant, parse_instant


def _declared_keys(keys: tuple[FactIdentityKey, ...]) -> frozenset[FactIdentityKey]:
    if type(keys) is not tuple:
        raise TypeError("Previous-cycle declarations require an immutable tuple")
    result: set[FactIdentityKey] = set()
    for key in keys:
        if type(key) is not FactIdentityKey:
            raise TypeError("Previous-cycle declarations require state identity keys")
        if key in result:
            raise ValueError("Previous-cycle state key is declared twice")
        result.add(key)
    return frozenset(result)


@dataclass(frozen=True, slots=True)
class PreviousCycleSnapshot:
    """One frozen read view; absent keys never turn into unavailable facts."""

    declared: frozenset[FactIdentityKey]
    records: Mapping[FactIdentityKey, HouseFact]

    def read(self, key: FactIdentityKey) -> HouseFact | None:
        if key not in self.declared:
            raise KeyError("Previous-cycle key was not declared")
        return self.records.get(key)


class PreviousCycleOwner:
    """Seal only explicit final outcomes after a successful evaluation.

    The cycle runner owns the truth of successful completion and the exact
    final fact for each declared key. Durable pre-hydration requires a separate
    consumed clean marker and is not inferred from old state records here.
    """

    def __init__(self, declared: tuple[FactIdentityKey, ...]) -> None:
        self._declared = _declared_keys(declared)
        self._records: Mapping[FactIdentityKey, HouseFact] = MappingProxyType({})
        self._last_cycle_id = 0
        self._hydrated = False

    def snapshot(self) -> PreviousCycleSnapshot:
        return PreviousCycleSnapshot(self._declared, self._records)

    def install_pre_hydrated(self, snapshot: PreviousCycleSnapshot) -> None:
        """Install a startup-validated clean snapshot before the first DAG."""
        if type(snapshot) is not PreviousCycleSnapshot:
            raise TypeError("Pre-hydration requires a frozen previous-cycle snapshot")
        if self._last_cycle_id != 0 or self._hydrated:
            raise RuntimeError("Previous-cycle pre-hydration is only for bootstrap")
        if snapshot.declared != self._declared:
            raise ValueError("Pre-hydration declarations differ from active generation")
        if not snapshot.records.keys() <= self._declared:
            raise ValueError("Pre-hydration contains an undeclared key")
        for key, fact in snapshot.records.items():
            if type(fact) is not HouseFact or fact_identity_key(fact) != key:
                raise ValueError("Pre-hydration fact differs from its declared key")
        self._records = MappingProxyType(dict(snapshot.records))
        self._hydrated = True

    def activate(
        self,
        declared: tuple[FactIdentityKey, ...],
        impacted: frozenset[FactIdentityKey],
    ) -> None:
        """At a generation boundary retain only unaffected declared keys."""
        new_keys = _declared_keys(declared)
        if type(impacted) is not frozenset or any(
            type(key) is not FactIdentityKey for key in impacted
        ):
            raise TypeError("Impacted previous-cycle keys require a frozen state-key set")
        if not impacted.issubset(self._declared | new_keys):
            raise ValueError("Impacted previous-cycle key was never declared")
        self._records = MappingProxyType(
            {
                key: fact
                for key, fact in self._records.items()
                if key in new_keys and key not in impacted
            }
        )
        self._declared = new_keys

    def seal(
        self,
        cycle_id: int,
        completed_at: EvidenceInstant,
        final_facts: tuple[tuple[FactIdentityKey, HouseFact | None], ...],
    ) -> PreviousCycleSnapshot:
        """Replace the prior view only after one complete successful cycle."""
        result = self._validated_final_records(cycle_id, completed_at, final_facts)
        self._records = MappingProxyType(result)
        self._last_cycle_id = cycle_id
        return self.snapshot()

    def validate_seal(
        self,
        cycle_id: int,
        completed_at: EvidenceInstant,
        final_facts: tuple[tuple[FactIdentityKey, HouseFact | None], ...],
    ) -> None:
        """Check final state before another owner closes its cycle."""
        self._validated_final_records(cycle_id, completed_at, final_facts)

    def _validated_final_records(
        self,
        cycle_id: int,
        completed_at: EvidenceInstant,
        final_facts: tuple[tuple[FactIdentityKey, HouseFact | None], ...],
    ) -> dict[FactIdentityKey, HouseFact]:
        if type(cycle_id) is not int or cycle_id <= self._last_cycle_id:
            raise ValueError("Completed cycle id must increase")
        parse_instant(completed_at)
        if type(final_facts) is not tuple:
            raise TypeError("Final state inventory requires an immutable tuple")
        if len(final_facts) != len(self._declared):
            raise ValueError("Final state inventory must cover every declared key")
        result: dict[FactIdentityKey, HouseFact] = {}
        seen: set[FactIdentityKey] = set()
        for entry in final_facts:
            if type(entry) is not tuple or len(entry) != 2:
                raise TypeError("Final state entry requires a key and optional fact")
            key, fact = entry
            if type(key) is not FactIdentityKey or key not in self._declared or key in seen:
                raise ValueError("Final state key is missing, unknown or repeated")
            seen.add(key)
            if fact is not None:
                if type(fact) is not HouseFact or fact_identity_key(fact) != key:
                    raise ValueError("Final fact differs from its declared state key")
                if fact.when > completed_at:
                    raise ValueError("Final fact postdates its completed cycle")
                result[key] = fact
        return result
