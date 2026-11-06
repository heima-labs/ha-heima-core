"""Emit the two reviewed casa occupancy transition episodes."""

from hashlib import sha256

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_sources import FactSource
from ..contracts.fact_state import FactIdentityKey, state_identity_key
from ..contracts.house_facts import build_house_fact
from ..contracts.instants import EvidenceInstant
from ..contracts.location import Location
from .event_cycle_ingress import EventCycleIngress
from .semantic_static_candidate import StagedSemanticStaticCandidate
from .state_acceptance import StateCycleContext


class CasaTransitionEpisodeOwner:
    """Retain one available baseline per attached casa resolver and no history scan."""

    def __init__(self, semantic: StagedSemanticStaticCandidate) -> None:
        attached = {item.state_output.fact_type for item in semantic.transition_adapters}
        self._resolvers = {
            item.definition.resolver_id: item
            for item in semantic.resolved_definitions
            if item.definition.scope == Location("casa")
            and item.definition.resolver_kind_id == "casa_occupancy"
            and "occupancy" in attached
        }
        self._last_available: dict[str, tuple[str, EvidenceInstant]] = {}
        self._gap: set[str] = set()

    def retain_unimpacted(
        self,
        previous: "CasaTransitionEpisodeOwner | None",
        impacted_layer2_keys: frozenset[FactIdentityKey],
    ) -> None:
        """Carry baselines and gaps only for unchanged resolver meaning and inputs."""
        if previous is None:
            return
        for resolver_id, resolved in self._resolvers.items():
            old = previous._resolvers.get(resolver_id)
            if old is None or old.execution_fingerprint != resolved.execution_fingerprint:
                continue
            if any(
                binding.origin == "layer2"
                and state_identity_key(binding.fact_type, binding.where) in impacted_layer2_keys
                for binding in resolved.definition.input_bindings
            ):
                continue
            if resolver_id in previous._last_available:
                self._last_available[resolver_id] = previous._last_available[resolver_id]
            if resolver_id in previous._gap:
                self._gap.add(resolver_id)

    def observe(
        self,
        resolver_id: str,
        value: str | None,
        confidence: float | None,
        *,
        cycle: StateCycleContext,
        ingress: EventCycleIngress,
    ) -> None:
        """Observe one freshly resolved state; seed after restart, emit on a change."""
        resolved = self._resolvers[resolver_id]
        previous = self._last_available.get(resolver_id)
        if confidence is None:
            if previous is not None:
                self._gap.add(resolver_id)
            return
        assert value is not None
        if previous is not None and value != previous[0]:
            old_value, last_when = previous
            event_type = (
                "occupancy.return"
                if (old_value, value) == ("absent", "present")
                else "occupancy.departure"
            )
            episode_key = sha256(
                canonical_json_bytes([resolver_id, old_value, value, last_when, cycle.when])
            ).hexdigest()
            source = FactSource(
                "semantic_resolver",
                resolver_id,
                None,
                resolved.execution_fingerprint,
                actor_type="heima",
                correlation_id=cycle.correlation_id,
            )
            fact = build_house_fact(
                fact_type=event_type,
                value={
                    "episode_type": event_type,
                    "phase": "observed",
                    "episode_key": episode_key,
                    "value": {
                        "from": old_value,
                        "to": value,
                        "continuity": (
                            "reconciled_after_gap" if resolver_id in self._gap else "contiguous"
                        ),
                        "last_available_when": last_when,
                        "observed_at": cycle.when,
                    },
                },
                where=Location("casa"),
                when=cycle.when,
                source=source,
                confidence=confidence,
            ).fact
            if not ingress.admit(fact):
                raise RuntimeError("Staged casa transition episode was not admitted")
        self._last_available[resolver_id] = (value, cycle.when)
        self._gap.discard(resolver_id)
