"""Read one staged Actuator channel through a finite core facet contract."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Protocol

from ...contracts.canonical_json import canonical_json_bytes
from ...contracts.house_facts import HouseFact
from ...contracts.instants import EvidenceInstant
from ...runtime.actuator_observation_cycle_ingress import (
    ActuatorObservationCycleIngress,
)
from ...runtime.actuator_observation_edge import (
    CanonicalChannelObservation,
    VerifiedObservationOrigin,
)
from ...runtime.actuator_staging import StagedActuatorInventory
from ...runtime.state_acceptance import AcceptedStateTransition, AppendOrder


class HAActuatorState(Protocol):
    @property
    def state(self) -> str: ...

    @property
    def attributes(self) -> Mapping[str, object]: ...


class HAActuatorStates(Protocol):
    def get(self, entity_id: str) -> HAActuatorState | None: ...


type ExtractChannelFacets = Callable[[HAActuatorState], Mapping[str, object] | None]


def extract_light_state_v1(state: HAActuatorState) -> Mapping[str, object]:
    """The core light contract exposes one complete boolean power facet."""
    if state.state not in ("on", "off"):
        raise ValueError("Core light state is outside light_state_v1")
    return {"power": state.state == "on"}


@dataclass(frozen=True, slots=True)
class CoreObservedFacet:
    key: str
    max_canonical_json_bytes: int

    def __post_init__(self) -> None:
        if not self.key.isascii() or not self.key:
            raise ValueError("Core facet needs an ASCII key")
        if (
            len(self.key) > 64
            or self.key[0] not in "abcdefghijklmnopqrstuvwxyz"
            or any(
                char not in "abcdefghijklmnopqrstuvwxyz0123456789_" for char in self.key
            )
        ):
            raise ValueError("Core facet key is outside the closed shape")
        if (
            type(self.max_canonical_json_bytes) is not int
            or self.max_canonical_json_bytes < 1
        ):
            raise ValueError("Core facet needs a finite positive canonical byte bound")


class HAActuatorChannelReader:
    """Freeze one staged channel and core extractor for a generation.

    The extractor is installed core code, not a user callback. Origin comes
    from the caller's Layer 0 §5.1.1 classifier, never from the State alone.
    """

    def __init__(
        self,
        actuators: StagedActuatorInventory,
        actuator_id: str,
        controlled_channel: str,
        *,
        contract_id: str,
        adapter_id: str,
        facets: tuple[CoreObservedFacet, ...],
        extract: ExtractChannelFacets,
        states: HAActuatorStates,
        ingress: ActuatorObservationCycleIngress,
        classify_origin: Callable[
            [HAActuatorState, CanonicalChannelObservation], VerifiedObservationOrigin
        ],
    ) -> None:
        actuator = actuators.by_id.get(actuator_id)
        if actuator is None:
            raise ValueError("HA Actuator reader needs a registered Actuator")
        channel = next(
            (
                item
                for item in actuator.channels
                if item.controlled_channel == controlled_channel
            ),
            None,
        )
        if (
            channel is None
            or channel.observable_state_contract_id != contract_id
            or channel.actuation_adapter_id != adapter_id
        ):
            raise ValueError(
                "HA Actuator reader differs from the staged channel binding"
            )
        if not facets:
            raise ValueError("Core channel needs a finite nonempty facet set")
        for facet in facets:
            facet.__post_init__()
        keys = tuple(facet.key for facet in facets)
        if keys != tuple(sorted(set(keys))):
            raise ValueError("Core facet set needs canonical unique key order")
        if not callable(states.get):
            raise TypeError(
                "HA Actuator reader needs core extraction and in-memory states"
            )
        # A JSON string of at most n canonical bytes is at most 2n+2 bytes
        # when escaped in the enclosing ChannelStateValue. This conservative
        # admission proof includes every changed key and the longest origin.
        maximal = {
            "actuator_id": actuator_id,
            "controlled_channel": controlled_channel,
            "observable_state_contract_id": contract_id,
            "observed_facets": {
                item.key: "\\" * item.max_canonical_json_bytes for item in facets
            },
            "changed_facets": list(keys),
            "control_edge_id": "f" * 32,
            "origin": "external_integration",
        }
        if len(canonical_json_bytes(maximal)) > 8192:
            raise ValueError("Core channel projection cannot fit the 8 KiB fact limit")
        self._actuator_id = actuator_id
        self._controlled_channel = controlled_channel
        self._entity_id = actuator.entity_id
        self._bounds = {item.key: item.max_canonical_json_bytes for item in facets}
        self._extract = extract
        self._states = states
        self._ingress = ingress
        self._classify_origin = classify_origin
        self._blocked = False
        self._available = False
        self._read_done = False
        self._last_observation: CanonicalChannelObservation | None = None

    @property
    def available(self) -> bool:
        """Availability of this reader's latest explicit current-cycle result."""
        return self._available

    def read(self, when: EvidenceInstant) -> AcceptedStateTransition | None:
        """Admit one current HA report; no raw State or attributes are retained."""
        if self._blocked:
            raise RuntimeError("HA Actuator reader is blocked")
        try:
            state = self._states.get(self._entity_id)
            self._read_done = True
            self._last_observation = None
            if state is None:
                return self._ingress.unavailable(
                    self._actuator_id, self._controlled_channel
                )
            if type(state.state) is not str or not isinstance(
                state.attributes, Mapping
            ):
                raise TypeError("HA Actuator State has an invalid shape")
            if state.state in ("unknown", "unavailable"):
                return self._ingress.unavailable(
                    self._actuator_id, self._controlled_channel
                )
            values = self._extract(state)
            if values is None:
                return self._ingress.unavailable(
                    self._actuator_id, self._controlled_channel
                )
            if not isinstance(values, Mapping) or set(values) != set(self._bounds):
                raise ValueError(
                    "Core extractor did not provide the complete facet set"
                )
            canonical: list[tuple[str, str]] = []
            for key in sorted(self._bounds):
                value = values[key]
                if isinstance(value, (dict, list, tuple)):
                    raise TypeError("Core facet must be a canonical scalar")
                encoded = canonical_json_bytes(value)
                if len(encoded) > self._bounds[key]:
                    raise ValueError("Core facet exceeds its staged byte bound")
                canonical.append((key, encoded.decode("utf-8")))
            observation = CanonicalChannelObservation(
                self._actuator_id, self._controlled_channel, tuple(canonical), when
            )
            self._last_observation = observation
            result = self._ingress.observe(
                observation, self._classify_origin(state, observation)
            )
            self._available = True
            return result
        except Exception:
            self._blocked = True
            raise

    def reassert_baseline(
        self, can_admit: Callable[[HouseFact, AppendOrder], bool]
    ) -> AcceptedStateTransition | None:
        """Reuse the current-cycle canonical observation after ordinary edges."""
        if self._blocked or not self._read_done:
            raise RuntimeError("Actuator baseline needs a completed current-cycle read")
        observation = self._last_observation
        if observation is None:
            return self._ingress.unavailable(
                self._actuator_id,
                self._controlled_channel,
                reassert_baseline=True,
                can_admit=can_admit,
            )
        return self._ingress.observe(
            observation,
            VerifiedObservationOrigin("unknown", "none"),
            reassert_baseline=True,
            can_admit=can_admit,
        )
